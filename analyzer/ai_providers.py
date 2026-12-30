"""Multimodal AI Provider Hub: Local CV+ML, Ollama Vision (Qwen3-VL/Gemma3/LLaVA), Gemini Vision & OpenAI.

Implements:
- `identify_shown_component`: Recognizes a component held up to the 1080p camera ('Pokaż do kamery')
  and responds with conversational Polish audio/text + full technical card.
- `analyze_live_board`: Analyzes the whole breadboard + Arduino Uno / ESP32 + wires + LEDs from camera
  (fused with optional USB Serial voltage telemetry).
- `generate_circuit_guidance`: Turns the user's goal ('co chcesz z nim zrobić') into a step-by-step,
  DRC-validated 830-breadboard wiring plan + ready-to-flash `.ino` code.
"""

from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any

import cv2
import httpx

from analyzer.breadboard import (
    ComponentPlacement,
    PinPlacement,
    WireStep,
    WiringPlan,
    validate_wiring_plan,
)
from analyzer.catalog import (
    CATALOG_BY_ID,
    catalog_prompt_digest,
    detect_target_mcu,
    find_components_in_text,
)
from analyzer.planner_local import build_wiring_plan
from analyzer.vision_local import VISION_ENGINE, decode_image_bytes


@dataclass
class ProviderConfig:
    mode: str = "auto"  # "auto" | "local_ml" | "ollama" | "gemini" | "openai"
    ollama_url: str = field(default_factory=lambda: os.getenv("OLLAMA_URL", "http://127.0.0.1:11434"))
    ollama_model: str = field(default_factory=lambda: os.getenv("OLLAMA_VISION_MODEL", "qwen3-vl:4b"))
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_base_url: str = field(default_factory=lambda: os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"))
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o"))


RUNTIME_CONFIG = ProviderConfig()

_VISION_TAG_HINTS = ("vl", "vision", "gemma3", "gemma4", "llava", "minicpm", "moondream", "pixtral", "qwen3.8")


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(cleaned[start : end + 1])
    return json.loads(cleaned)


def _encode_jpeg_b64(bgr_or_bytes: bytes, max_dim: int = 1024) -> str:
    bgr = decode_image_bytes(bgr_or_bytes)
    h, w = bgr.shape[:2]
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        bgr = cv2.resize(bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        raise ValueError("Błąd kompresji klatki JPEG.")
    return base64.b64encode(buf.tobytes()).decode("ascii")


async def probe_ollama_models(ollama_url: str | None = None) -> list[str]:
    url = (ollama_url or RUNTIME_CONFIG.ollama_url).rstrip("/") + "/api/tags"
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                models = [m.get("name", "") for m in resp.json().get("models", []) if m.get("name")]
                return models
    except Exception:
        pass
    return []


async def resolve_active_backend(cfg: ProviderConfig | None = None) -> tuple[str, list[str]]:
    cfg = cfg or RUNTIME_CONFIG
    ollama_models = await probe_ollama_models(cfg.ollama_url)
    vision_ollama = [m for m in ollama_models if any(h in m.lower() for h in _VISION_TAG_HINTS)]

    if cfg.mode in ("local_ml", "gemini", "openai", "ollama"):
        if cfg.mode == "gemini" and not cfg.gemini_api_key:
            return "local_ml", ollama_models
        if cfg.mode == "openai" and not cfg.openai_api_key and "api.openai.com" in cfg.openai_base_url:
            return "local_ml", ollama_models
        if cfg.mode == "ollama" and not ollama_models:
            return "local_ml", ollama_models
        return cfg.mode, ollama_models

    # "auto" priority: Gemini -> OpenAI -> Ollama VLM -> Local OpenCV + ML
    if cfg.gemini_api_key:
        return "gemini", ollama_models
    if cfg.openai_api_key:
        return "openai", ollama_models
    if vision_ollama:
        if cfg.ollama_model not in ollama_models:
            cfg.ollama_model = vision_ollama[0]
        return "ollama", ollama_models
    return "local_ml", ollama_models


async def _call_vlm_json(
    backend: str,
    system_prompt: str,
    user_prompt: str,
    image_b64: str | None,
    cfg: ProviderConfig,
) -> dict[str, Any]:
    """Send image + structured JSON prompt to Gemini, Ollama, or OpenAI-compatible VLM."""
    if backend == "gemini":
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{cfg.gemini_model}:generateContent"
        )
        parts: list[dict[str, Any]] = []
        if image_b64:
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": image_b64}})
        parts.append({"text": f"{system_prompt}\n\n{user_prompt}"})
        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        async with httpx.AsyncClient(timeout=28.0) as client:
            resp = await client.post(url, headers={"x-goog-api-key": cfg.gemini_api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return _extract_json_object(text)

    if backend == "ollama":
        url = cfg.ollama_url.rstrip("/") + "/api/chat"
        msg: dict[str, Any] = {"role": "user", "content": user_prompt}
        if image_b64:
            msg["images"] = [image_b64]
        payload = {
            "model": cfg.ollama_model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_prompt},
                msg,
            ],
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            text = resp.json()["message"]["content"]
            return _extract_json_object(text)

    if backend == "openai":
        url = cfg.openai_base_url.rstrip("/") + "/chat/completions"
        content_items: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
        if image_b64:
            content_items.append(
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}}
            )
        headers = {"Content-Type": "application/json"}
        if cfg.openai_api_key:
            headers["Authorization"] = f"Bearer {cfg.openai_api_key}"
        payload = {
            "model": cfg.openai_model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content_items},
            ],
        }
        async with httpx.AsyncClient(timeout=32.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
            return _extract_json_object(text)

    raise ValueError(f"Nieznany backend VLM: {backend}")


async def identify_shown_component(
    image_bytes: bytes,
    cfg: ProviderConfig | None = None,
) -> dict[str, Any]:
    """Mode 1: 'Pokaż element do kamery' — identify held component and greet user in Polish."""
    cfg = cfg or RUNTIME_CONFIG
    bgr = decode_image_bytes(image_bytes)
    VISION_ENGINE._load_models()
    local_ranked, local_box = VISION_ENGINE.classify_component(bgr, top_k=3)

    backend, _ = await resolve_active_backend(cfg)
    chosen_id = local_ranked[0][0]
    confidence = local_ranked[0][1]
    box_2d = local_box
    ai_speech = ""

    if backend in ("gemini", "ollama", "openai"):
        try:
            b64 = _encode_jpeg_b64(image_bytes)
            sys_prompt = (
                "Jesteś polskim asystentem elektroniki i Arduino/ESP32 patrzącym przez kamerę 1080p. "
                "Użytkownik trzyma lub pokazuje do kamery element z zestawu startowego RFID UNO / ESP32.\n"
                f"{catalog_prompt_digest()}\n\n"
                "Zwróć WYŁĄCZNIE obiekt JSON o polach:\n"
                '{"component_id": "<dokładne id z listy>", "confidence": 0.95, '
                '"box_2d": [y0, x0, y1, x1], '
                '"spoken_pl": "O, spoko! Tak, to jest <nazwa> — wyświetlam Ci pełne informacje o tym elemencie. Napisz mi co chcesz z nim zrobić, a powiem Ci krok po kroku jak podłączyć go na płytce stykowej!"} '
                "(współrzędne box_2d w skali 0..1000)."
            )
            res = await _call_vlm_json(
                backend,
                sys_prompt,
                "Rozpoznaj pokazywany do kamery element elektroniczny z zestawu.",
                b64,
                cfg,
            )
            cand_id = str(res.get("component_id", "")).strip()
            if cand_id in CATALOG_BY_ID:
                chosen_id = cand_id
                confidence = float(res.get("confidence", 0.94))
                raw_box = res.get("box_2d")
                if isinstance(raw_box, list) and len(raw_box) == 4:
                    box_2d = [int(max(0, min(1000, v))) for v in raw_box]
                ai_speech = str(res.get("spoken_pl", "")).strip()
        except Exception:
            backend = "local_ml"

    spec = CATALOG_BY_ID[chosen_id]
    if not ai_speech:
        ai_speech = (
            f"O, spoko — tak, widzę go! To jest {spec.name_pl}. "
            f"Wyświetlam Ci szczegółowe informacje o jego wyprowadzeniach i zasilaniu ({spec.voltage}). "
            "Napisz lub powiedz, co chcesz z nim zrobić i czy łączymy go z Arduino Uno czy z ESP32, "
            "a pokażę Ci krok po kroku gdzie wpiąć każdy kabelek na płytce stykowej!"
        )

    if backend == "local_ml" and confidence < 0.45 and len(local_ranked) > 1:
        alt_spec = CATALOG_BY_ID[local_ranked[1][0]]
        ai_speech = (
            f"Hmm, nie jestem pewien. Najbardziej wygląda to na {spec.name_pl}, "
            f"ale może to być też {alt_spec.name_pl}. Pokaż element z bliska, na jednolitym tle, "
            "albo kliknij właściwy element i dodaj zdjęcie do nauki."
        )

    alternatives = [
        {
            "component_id": cid,
            "name_pl": CATALOG_BY_ID[cid].name_pl,
            "confidence": conf,
        }
        for cid, conf in local_ranked
        if cid != chosen_id
    ][:2]

    return {
        "backend_used": backend,
        "local_engine": VISION_ENGINE.last_engine,
        "component_id": chosen_id,
        "confidence": confidence,
        "box_2d": box_2d,
        "component": spec.to_dict(),
        "spoken_pl": ai_speech,
        "alternatives": alternatives,
        "suggested_prompts_pl": [
            f"Jak podłączyć ten element ({spec.name_pl}) do Arduino Uno na płytce stykowej?",
            f"Jak podłączyć {spec.name_pl} do ESP32 (logika 3.3V)?",
            *(list(spec.project_ideas_pl)[:2]),
        ],
    }


async def analyze_live_board(
    image_bytes: bytes,
    question_pl: str = "",
    telemetry: dict[str, Any] | None = None,
    cfg: ProviderConfig | None = None,
) -> dict[str, Any]:
    """Mode 2: Analyze the entire breadboard + Arduino Uno / ESP32 + wires + components."""
    cfg = cfg or RUNTIME_CONFIG
    bgr = decode_image_bytes(image_bytes)
    VISION_ENGINE._load_models()
    local_scene = VISION_ENGINE.analyze_desk_scene(bgr)
    detections = local_scene["detections"]

    backend, _ = await resolve_active_backend(cfg)
    ai_commentary = ""
    detected_mcu = "arduino_uno_r3"
    for d in detections:
        if d["component_id"] in ("arduino_uno_r3", "esp32_devkit_v1"):
            detected_mcu = d["component_id"]

    telemetry_note = ""
    if telemetry and telemetry.get("connected"):
        volts = telemetry.get("analog_volts", {})
        v_str = ", ".join(f"{k}={v:.2f}V" for k, v in volts.items())
        telemetry_note = f"Pomiary na żywo z USB Serial ({telemetry.get('port', 'USB')}): {v_str}."

    if backend in ("gemini", "ollama", "openai"):
        try:
            b64 = _encode_jpeg_b64(image_bytes)
            sys_prompt = (
                "Jesteś ekspertem analizującym na żywo płytkę stykową 830 pól oraz podłączone Arduino Uno R3 lub ESP32.\n"
                f"{catalog_prompt_digest()}\n"
                "Rozpoznaj wszystkie widoczne na zdjęciu płytki, moduły, diody LED, rezystory, potencjometry i przewody. "
                "Zwróć uwagę na ewentualne błędy montażowe (np. brak rezystora przy diodzie, zwarcie w jednym rzędzie, brak masy GND).\n"
                "Zwróć WYŁĄCZNIE JSON:\n"
                '{"detections": [{"component_id": "<id z listy>", "label_pl": "<nazwa>", "confidence": 0.92, '
                '"box_2d": [y0, x0, y1, x1], "details_pl": "<co robi w układzie>"}], '
                '"spoken_pl": "<zwięzła wypowiedź głosowa po polsku co dzieje się na płytce>", '
                '"analysis_markdown_pl": "<dokładny raport po polsku z poradami>"}'
            )
            user_msg = question_pl or "Przeanalizuj co jest podłączone na płytce stykowej i czy układ jest zmontowany poprawnie."
            if telemetry_note:
                user_msg += f"\nDodatkowe dane elektryczne z mikrokontrolera: {telemetry_note}"

            res = await _call_vlm_json(backend, sys_prompt, user_msg, b64, cfg)
            vlm_dets = res.get("detections", [])
            if isinstance(vlm_dets, list) and vlm_dets:
                cleaned_dets = []
                for item in vlm_dets:
                    cid = str(item.get("component_id", "jumper_wires_mm"))
                    if cid not in CATALOG_BY_ID:
                        found = find_components_in_text(str(item.get("label_pl", "")))
                        cid = found[0].id if found else "jumper_wires_mm"
                    raw_box = item.get("box_2d", [100, 100, 900, 900])
                    box = [int(max(0, min(1000, v))) for v in raw_box] if isinstance(raw_box, list) and len(raw_box) == 4 else [100, 100, 900, 900]
                    cleaned_dets.append(
                        {
                            "component_id": cid,
                            "label_pl": str(item.get("label_pl") or CATALOG_BY_ID[cid].name_pl),
                            "confidence": float(item.get("confidence", 0.9)),
                            "box_2d": box,
                            "details_pl": str(item.get("details_pl", "")),
                        }
                    )
                detections = cleaned_dets
            ai_commentary = str(res.get("analysis_markdown_pl") or res.get("spoken_pl") or "").strip()
            spoken = str(res.get("spoken_pl") or ai_commentary).strip()
            if ai_commentary:
                return {
                    "backend_used": backend,
                    "detected_mcu": detected_mcu,
                    "detections": detections,
                    "spoken_pl": spoken,
                    "analysis_pl": ai_commentary,
                }
        except Exception:
            backend = "local_ml"

    # Build intelligent Polish engineering summary from local CV detections + telemetry
    det_ids = {d["component_id"] for d in detections}
    names_found = [d["label_pl"] for d in detections]
    spoken_lines = [f"Przeanalizowałem kadr z kamery! Widzę na stanowisku: {', '.join(names_found[:4])}."]
    advice_lines = ["### Wynik analizy obrazu stanowiska\n", local_scene["summary_pl"]]

    if "breadboard_830" in det_ids and "arduino_uno_r3" in det_ids:
        advice_lines.append(
            "\n**Stan połączenia bazowego:** Wykryto jednocześnie **Arduino Uno R3** oraz **płytkę stykową 830 pól**."
        )
    if "potentiometer_10k" in det_ids:
        spoken_lines.append(
            "Na płytce stykowej jest wpięty potencjometr 10 kilo-omów — upewnij się, że jego trzy nóżki są w trzech osobnych kolumnach, a środkowa idzie do pinu analogowego A0."
        )
        advice_lines.append(
            "- **Potencjometr 10kΩ:** Skrajne wyprowadzenia powinny być zasilane z `5V` i `GND`, a środkowy suwak podłączony do `A0`."
        )
    if det_ids & {"led_green", "led_red", "led_yellow"}:
        spoken_lines.append(
            "Widzę też diodę LED — pamiętaj, żeby szeregowo z jej dłuższą nóżką zawsze był wpięty rezystor 220 omów!"
        )
        advice_lines.append(
            "- **Wykryta dioda LED:** Sprawdź, czy nie jest wpięta bezpośrednio do zasilania bez rezystora `220Ω` oraz czy obie nóżki nie znajdują się w tej samej piątce otworów `a–e`."
        )
    if telemetry_note:
        advice_lines.append(f"\n**Telemetria elektryczna Arduino na żywo:** {telemetry_note}")
        spoken_lines.append(telemetry_note)

    if question_pl:
        plan = build_wiring_plan(question_pl, mcu=detected_mcu)
        advice_lines.append(f"\n**Odpowiedź na Twoje pytanie:** Przygotowałem też gotowy schemat: *{plan.title_pl}*.")

    return {
        "backend_used": backend,
        "detected_mcu": detected_mcu,
        "detections": detections,
        "spoken_pl": " ".join(spoken_lines),
        "analysis_pl": "\n".join(advice_lines),
    }


def _parse_vlm_plan(data: dict[str, Any], fallback_plan: WiringPlan) -> WiringPlan:
    """Parse VLM JSON wiring plan and validate it with our Union-Find DRC engine."""
    try:
        wires_raw = data.get("wires") or []
        placements_raw = data.get("placements") or []
        if not wires_raw or not placements_raw:
            return fallback_plan

        placements = [
            ComponentPlacement(
                component_id=str(c.get("component_id", "led_green")),
                label=str(c.get("label", "Element")),
                value=str(c.get("value", "")),
                pins=[PinPlacement(str(p.get("pin", "1")), str(p.get("at", "e10"))) for p in c.get("pins", [])],
            )
            for c in placements_raw
        ]
        wires = [
            WireStep(
                step=int(w.get("step", idx + 1)),
                from_point=str(w.get("from_point", "UNO:GND")),
                to_point=str(w.get("to_point", "BP-2")),
                color=str(w.get("color", "yellow")),
                instruction_pl=str(w.get("instruction_pl", "")),
                net_role=str(w.get("net_role", "signal")),
            )
            for idx, w in enumerate(wires_raw)
        ]
        candidate = WiringPlan(
            title_pl=str(data.get("title_pl") or fallback_plan.title_pl),
            mcu=str(data.get("mcu") or fallback_plan.mcu),
            summary_pl=str(data.get("summary_pl") or fallback_plan.summary_pl),
            spoken_intro_pl=str(data.get("spoken_intro_pl") or fallback_plan.spoken_intro_pl),
            placements=placements,
            wires=wires,
            arduino_code=str(data.get("arduino_code") or fallback_plan.arduino_code),
            notes_pl=[str(n) for n in (data.get("notes_pl") or fallback_plan.notes_pl)],
        )
        validated = validate_wiring_plan(candidate)
        # If the LLM hallucinated a short circuit or self-shorted pins, automatically fall back to DRC-clean blueprint!
        if not validated.drc_passed:
            fallback_plan.spoken_intro_pl = candidate.spoken_intro_pl or fallback_plan.spoken_intro_pl
            return fallback_plan
        return validated
    except Exception:
        return fallback_plan


async def generate_circuit_guidance(
    user_message: str,
    selected_component_id: str | None = None,
    mcu: str = "arduino_uno_r3",
    image_bytes: bytes | None = None,
    cfg: ProviderConfig | None = None,
) -> dict[str, Any]:
    """Mode 3: 'Napisz co chcesz z nim zrobić -> AI mówi i rysuje jak go podłączyć na płytce stykowej'."""
    cfg = cfg or RUNTIME_CONFIG
    target_mcu = detect_target_mcu(user_message, mcu)
    baseline_plan = build_wiring_plan(
        user_goal=user_message,
        primary_component_id=selected_component_id,
        mcu=target_mcu,
    )

    backend, _ = await resolve_active_backend(cfg)
    final_plan = baseline_plan

    if backend in ("gemini", "ollama", "openai"):
        try:
            b64 = _encode_jpeg_b64(image_bytes) if image_bytes else None
            sys_prompt = (
                "Jesteś polskim nauczycielem elektroniki prowadzącym użytkownika krok po kroku po płytce stykowej 830 pól.\n"
                "Zasady płytki 830:\n"
                "- Otwory `aN..eN` (N=1..63) są ze sobą zwarte w jedną piątkę; `fN..jN` to druga piątka za środkowym rowkiem.\n"
                "- Dolna szyna zasilania to `BP+1..BP+63` (czerwona +) oraz `BP-1..BP-63` (niebieska -).\n"
                "- Piny Arduino Uno zapisuj jako `UNO:5V`, `UNO:3.3V`, `UNO:GND`, `UNO:D2`..`UNO:D13`, `UNO:A0`..`UNO:A5`.\n"
                "- Piny ESP32 zapisuj jako `ESP32:3V3`, `ESP32:VIN`, `ESP32:GND`, `ESP32:GPIO4`, `ESP32:GPIO34` itd.\n"
                "- NIGDY nie wpinaj dwóch nóżek jednego elementu w tę samą piątkę (np. b12 i e12 to zwarcie!).\n"
                "- Zawsze dawaj rezystor `resistor_220r` szeregowo z diodami LED, a czytnik `rfid_rc522` zasilaj wyłącznie z `3.3V`.\n"
                f"Wzorcowy zwalidowany plan referencyjny JSON (możesz go dostosować do prośby użytkownika): {json.dumps(baseline_plan.to_dict(), ensure_ascii=False)}\n"
                "Zwróć WYŁĄCZNIE poprawny JSON w tym samym schemacie WiringPlan."
            )
            ctx_comp = f" (wybrany przed kamerą element: `{selected_component_id}`)" if selected_component_id else ""
            res = await _call_vlm_json(
                backend,
                sys_prompt,
                f"Płytka sterująca: `{target_mcu}`{ctx_comp}. Cel użytkownika: {user_message}",
                b64,
                cfg,
            )
            final_plan = _parse_vlm_plan(res, baseline_plan)
        except Exception:
            backend = "local_ml"

    steps_md = "\n".join(
        f"{w.step}. **[{w.color.upper()}]** `{w.from_point}` → `{w.to_point}` — {w.instruction_pl}"
        for w in final_plan.wires
    )
    reply_md = (
        f"### {final_plan.title_pl}\n\n"
        f"{final_plan.summary_pl}\n\n"
        f"#### Kroki podłączenia na płytce stykowej 830:\n{steps_md}"
    )
    if final_plan.notes_pl:
        reply_md += "\n\n#### Ważne wskazówki:\n" + "\n".join(f"- {n}" for n in final_plan.notes_pl)

    return {
        "backend_used": backend,
        "reply_markdown_pl": reply_md,
        "spoken_pl": final_plan.spoken_intro_pl,
        "plan": final_plan.to_dict(),
    }
