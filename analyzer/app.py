"""FastAPI application serving the Breadboard & Arduino/ESP32 AI Vision Analyzer."""

from __future__ import annotations

import asyncio
import base64
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from analyzer.ai_providers import (
    RUNTIME_CONFIG,
    analyze_live_board,
    generate_circuit_guidance,
    identify_shown_component,
    resolve_active_backend,
)
from analyzer.catalog import CATALOG_BY_ID, get_component, list_components
from analyzer.serial_bridge import SERIAL_BRIDGE
from analyzer.vision_local import VISION_ENGINE, decode_data_url_or_b64

ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "static"
FIRMWARE_PATH = ROOT_DIR / "firmware" / "breadboard_probe" / "breadboard_probe.ino"

app = FastAPI(
    title="Analizer Płytki Stykowej AI (Arduino Uno & ESP32)",
    version="1.0.0",
    description="System wizyjny 1080p60 + AI rozpoznający elementy zestawu RFID UNO / ESP32 i prowadzący po płytce 830.",
)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ImageRequest(BaseModel):
    image_b64: str | None = None
    sample_url: str | None = None
    question_pl: str = ""


class TeachRequest(BaseModel):
    image_b64: str
    component_id: str


class PlanChatRequest(BaseModel):
    message: str
    selected_component_id: str | None = None
    mcu: str = "arduino_uno_r3"
    image_b64: str | None = None


class ProviderUpdateRequest(BaseModel):
    mode: str | None = None
    ollama_url: str | None = None
    ollama_model: str | None = None
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_model: str | None = None


class SerialConnectRequest(BaseModel):
    port: str = "SIM_UNO"
    baudrate: int = 115200


def _resolve_image_bytes(image_b64: str | None, sample_url: str | None) -> bytes:
    if image_b64:
        raw_b64 = image_b64.split(",", 1)[1] if ("," in image_b64 and image_b64.startswith("data:")) else image_b64
        return base64.b64decode(raw_b64)
    if sample_url:
        rel = sample_url.lstrip("/")
        if rel.startswith("static/"):
            candidate = (ROOT_DIR / rel).resolve()
            if str(candidate).startswith(str(STATIC_DIR.resolve())) and candidate.is_file():
                return candidate.read_bytes()
    raise HTTPException(status_code=400, detail="Brak klatki obrazu z kamery lub wybranej sceny testowej.")


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health_check() -> dict[str, Any]:
    backend, ollama_models = await resolve_active_backend(RUNTIME_CONFIG)
    return {
        "status": "ok",
        "active_backend": backend,
        "catalog_count": len(CATALOG_BY_ID),
        "ollama_models": ollama_models,
    }


@app.get("/api/bootstrap")
async def api_bootstrap() -> dict[str, Any]:
    cat = await api_list_catalog()
    samples = await api_list_samples()
    prov = await api_providers_status()
    ser = await api_serial_ports()
    plan_res = await generate_circuit_guidance(
        user_message="Sterowanie jasnością zielonej diody LED potencjometrem 10k",
        selected_component_id="potentiometer_10k",
        mcu="arduino_uno_r3",
        image_bytes=None,
        cfg=RUNTIME_CONFIG,
    )
    default_sample = "/static/assets/samples/scene_potentiometer_uno.jpg"
    board_res = await api_vision_analyze_board(ImageRequest(sample_url=default_sample))
    return {
        "catalog": cat["components"],
        "samples": samples,
        "providers": prov,
        "serial": ser,
        "initial_plan": plan_res.get("plan"),
        "initial_detections": board_res.get("detections", []),
    }


_DATA_URL_CACHE: dict[str, str] = {}


def _asset_to_data_url(rel_static_url: str, max_dim: int = 200) -> str:
    if rel_static_url in _DATA_URL_CACHE:
        return _DATA_URL_CACHE[rel_static_url]
    rel = rel_static_url.lstrip("/")
    path = (ROOT_DIR / rel).resolve()
    if not path.is_file():
        return rel_static_url
    import cv2

    bgr = cv2.imread(str(path))
    if bgr is None:
        return rel_static_url
    h, w = bgr.shape[:2]
    if max(h, w) > max_dim:
        sc = max_dim / float(max(h, w))
        bgr = cv2.resize(bgr, (int(w * sc), int(h * sc)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
    if not ok:
        return rel_static_url
    durl = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")
    _DATA_URL_CACHE[rel_static_url] = durl
    return durl


@app.get("/api/catalog")
async def api_list_catalog(category: str | None = None) -> dict[str, Any]:
    items = list_components(category)
    for item in items:
        item["thumb_data_url"] = _asset_to_data_url(item["image_url"], max_dim=180)
    return {"components": items}


@app.get("/api/catalog/{component_id}")
async def api_get_component(component_id: str) -> dict[str, Any]:
    spec = get_component(component_id)
    if spec is None:
        raise HTTPException(status_code=404, detail=f"Nie znaleziono elementu: {component_id}")
    d = spec.to_dict()
    d["thumb_data_url"] = _asset_to_data_url(d["image_url"], max_dim=220)
    return {"component": d}


@app.get("/api/samples")
async def api_list_samples() -> dict[str, Any]:
    desk_scenes = [
        {
            "id": "potentiometer_uno",
            "title_pl": "Stanowisko: Uno + Płytka 830 + Potencjometr 10k + LED",
            "mode": "board",
            "url": "/static/assets/samples/scene_potentiometer_uno.jpg",
        },
        {
            "id": "breadboard_830",
            "title_pl": "Stanowisko: Płytka stykowa 830 pól + Uno",
            "mode": "board",
            "url": "/static/assets/samples/scene_breadboard_830.jpg",
        },
        {
            "id": "uno_smd",
            "title_pl": "Stanowisko: Arduino Uno R3 SMD (CH340G)",
            "mode": "board",
            "url": "/static/assets/samples/scene_uno_smd.jpg",
        },
    ]
    handheld_demos = [
        {"component_id": "dht11_module", "title_pl": "Pokaż: Czujnik DHT11", "url": "/static/assets/components/dht11_module.png"},
        {"component_id": "rfid_rc522", "title_pl": "Pokaż: Czytnik RFID RC522", "url": "/static/assets/components/rfid_rc522.png"},
        {"component_id": "servo_sg90", "title_pl": "Pokaż: Serwo SG90", "url": "/static/assets/components/servo_sg90.png"},
        {"component_id": "esp32_devkit_v1", "title_pl": "Pokaż: Płytka ESP32", "url": "/static/assets/components/esp32_devkit_v1.png"},
        {"component_id": "potentiometer_10k", "title_pl": "Pokaż: Potencjometr 10k", "url": "/static/assets/components/potentiometer_10k.png"},
        {"component_id": "lcd_1602", "title_pl": "Pokaż: Ekran LCD 1602", "url": "/static/assets/components/lcd_1602.png"},
    ]
    for s in desk_scenes:
        s["preview_data_url"] = _asset_to_data_url(s["url"], max_dim=640)
    for h in handheld_demos:
        h["preview_data_url"] = _asset_to_data_url(h["url"], max_dim=240)
    return {
        "desk_scenes": desk_scenes,
        "handheld_demos": handheld_demos,
    }


@app.get("/api/providers/status")
async def api_providers_status() -> dict[str, Any]:
    active, ollama_models = await resolve_active_backend(RUNTIME_CONFIG)
    return {
        "configured_mode": RUNTIME_CONFIG.mode,
        "active_backend": active,
        "ollama_url": RUNTIME_CONFIG.ollama_url,
        "ollama_model": RUNTIME_CONFIG.ollama_model,
        "ollama_available_models": ollama_models,
        "gemini_configured": bool(RUNTIME_CONFIG.gemini_api_key),
        "gemini_model": RUNTIME_CONFIG.gemini_model,
        "openai_configured": bool(RUNTIME_CONFIG.openai_api_key),
        "openai_base_url": RUNTIME_CONFIG.openai_base_url,
        "openai_model": RUNTIME_CONFIG.openai_model,
        "custom_ml_samples": len(VISION_ENGINE.custom_y),
    }


@app.post("/api/providers/config")
async def api_update_providers(req: ProviderUpdateRequest) -> dict[str, Any]:
    if req.mode is not None:
        RUNTIME_CONFIG.mode = req.mode
    if req.ollama_url is not None:
        RUNTIME_CONFIG.ollama_url = req.ollama_url.strip()
    if req.ollama_model is not None:
        RUNTIME_CONFIG.ollama_model = req.ollama_model.strip()
    if req.gemini_api_key is not None:
        RUNTIME_CONFIG.gemini_api_key = req.gemini_api_key.strip()
    if req.gemini_model is not None:
        RUNTIME_CONFIG.gemini_model = req.gemini_model.strip()
    if req.openai_api_key is not None:
        RUNTIME_CONFIG.openai_api_key = req.openai_api_key.strip()
    if req.openai_base_url is not None:
        RUNTIME_CONFIG.openai_base_url = req.openai_base_url.strip()
    if req.openai_model is not None:
        RUNTIME_CONFIG.openai_model = req.openai_model.strip()
    return await api_providers_status()


@app.get("/api/vision/identify")
async def api_vision_identify_get(sample_url: str) -> dict[str, Any]:
    return await api_vision_identify(ImageRequest(sample_url=sample_url))


@app.post("/api/vision/identify")
async def api_vision_identify(req: ImageRequest) -> dict[str, Any]:
    img_bytes = _resolve_image_bytes(req.image_b64, req.sample_url)
    res = await identify_shown_component(img_bytes, RUNTIME_CONFIG)
    if "component" in res and "image_url" in res["component"]:
        res["component"]["thumb_data_url"] = _asset_to_data_url(res["component"]["image_url"], max_dim=220)
    return res


@app.get("/api/vision/analyze-board")
async def api_vision_analyze_board_get(sample_url: str, question_pl: str = "") -> dict[str, Any]:
    return await api_vision_analyze_board(ImageRequest(sample_url=sample_url, question_pl=question_pl))


@app.post("/api/vision/analyze-board")
async def api_vision_analyze_board(req: ImageRequest) -> dict[str, Any]:
    img_bytes = _resolve_image_bytes(req.image_b64, req.sample_url)
    telemetry = SERIAL_BRIDGE.get_snapshot()
    return await analyze_live_board(
        image_bytes=img_bytes,
        question_pl=req.question_pl,
        telemetry=telemetry,
        cfg=RUNTIME_CONFIG,
    )


@app.post("/api/vision/teach")
async def api_vision_teach(req: TeachRequest) -> dict[str, Any]:
    try:
        bgr = decode_data_url_or_b64(req.image_b64)
        res = VISION_ENGINE.teach_from_frame(bgr, req.component_id)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/chat/plan")
async def api_chat_plan_get(
    message: str,
    selected_component_id: str | None = None,
    mcu: str = "arduino_uno_r3",
) -> dict[str, Any]:
    return await generate_circuit_guidance(
        user_message=message,
        selected_component_id=selected_component_id,
        mcu=mcu,
        image_bytes=None,
        cfg=RUNTIME_CONFIG,
    )


@app.post("/api/chat/plan")
async def api_chat_plan(req: PlanChatRequest) -> dict[str, Any]:
    img_bytes = None
    if req.image_b64:
        img_bytes = _resolve_image_bytes(req.image_b64, None)
    return await generate_circuit_guidance(
        user_message=req.message,
        selected_component_id=req.selected_component_id,
        mcu=req.mcu,
        image_bytes=img_bytes,
        cfg=RUNTIME_CONFIG,
    )


@app.get("/api/serial/ports")
async def api_serial_ports() -> dict[str, Any]:
    return {
        "ports": SERIAL_BRIDGE.list_available_ports(),
        "simulators": [
            {"device": "SIM_UNO", "description": "Symulator na żywo: Arduino Uno R3 (5V, A0..A5)"},
            {"device": "SIM_ESP32", "description": "Symulator na żywo: ESP32 DevKit V1 (3.3V, GPIO32..35)"},
        ],
        "status": SERIAL_BRIDGE.get_snapshot(),
    }


@app.get("/api/serial/connect")
async def api_serial_connect_get(port: str = "SIM_UNO", baudrate: int = 115200) -> dict[str, Any]:
    return await api_serial_connect(SerialConnectRequest(port=port, baudrate=baudrate))


@app.post("/api/serial/connect")
async def api_serial_connect(req: SerialConnectRequest) -> dict[str, Any]:
    try:
        return SERIAL_BRIDGE.connect(req.port, req.baudrate)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Nie udało się otworzyć portu {req.port}: {exc}") from exc


@app.get("/api/serial/disconnect")
@app.post("/api/serial/disconnect")
async def api_serial_disconnect() -> dict[str, Any]:
    return SERIAL_BRIDGE.disconnect()


@app.get("/api/serial/telemetry")
async def api_serial_telemetry(
    connect_port: str | None = None,
    disconnect: bool = False,
) -> dict[str, Any]:
    if disconnect:
        return SERIAL_BRIDGE.disconnect()
    if connect_port:
        try:
            return SERIAL_BRIDGE.connect(connect_port)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Nie udało się otworzyć portu {connect_port}: {exc}") from exc
    return SERIAL_BRIDGE.get_snapshot()


@app.get("/api/firmware/probe")
async def api_firmware_probe() -> PlainTextResponse:
    return PlainTextResponse(
        FIRMWARE_PATH.read_text(encoding="utf-8"),
        headers={"Content-Disposition": 'attachment; filename="breadboard_probe.ino"'},
    )


@app.websocket("/ws/telemetry")
async def ws_telemetry(ws: WebSocket) -> None:
    await ws.accept()
    try:
        while True:
            await ws.send_json(SERIAL_BRIDGE.get_snapshot())
            await asyncio.sleep(0.25)
    except WebSocketDisconnect:
        return
