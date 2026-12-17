"""End-to-end FastAPI endpoint tests."""

from fastapi.testclient import TestClient

from analyzer.app import app

client = TestClient(app)


def test_health_and_catalog_endpoints() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["catalog_count"] >= 35

    cat = client.get("/api/catalog")
    assert cat.status_code == 200
    assert len(cat.json()["components"]) >= 35


def test_vision_identify_and_board_analysis_endpoints() -> None:
    r_id = client.post(
        "/api/vision/identify",
        json={"sample_url": "/static/assets/components/dht11_module.png"},
    )
    assert r_id.status_code == 200
    body_id = r_id.json()
    assert body_id["component_id"] == "dht11_module"
    assert "O, spoko" in body_id["spoken_pl"]

    r_board = client.post(
        "/api/vision/analyze-board",
        json={"sample_url": "/static/assets/samples/scene_potentiometer_uno.jpg"},
    )
    assert r_board.status_code == 200
    dets = {d["component_id"] for d in r_board.json()["detections"]}
    assert "breadboard_830" in dets
    assert "arduino_uno_r3" in dets


def test_chat_plan_and_serial_simulator_endpoints() -> None:
    r_plan = client.post(
        "/api/chat/plan",
        json={
            "message": "Podłącz czytnik RFID i serwo SG90 do ESP32",
            "selected_component_id": "rfid_rc522",
            "mcu": "esp32_devkit_v1",
        },
    )
    assert r_plan.status_code == 200
    plan = r_plan.json()["plan"]
    assert plan["drc_passed"] is True
    assert plan["mcu"] == "esp32_devkit_v1"

    r_ser = client.post("/api/serial/connect", json={"port": "SIM_UNO"})
    assert r_ser.status_code == 200
    assert r_ser.json()["connected"] is True
    assert "A0" in r_ser.json()["analog_volts"]
    client.post("/api/serial/disconnect")
