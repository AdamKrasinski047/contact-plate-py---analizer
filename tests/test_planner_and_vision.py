"""Tests verifying local circuit planner (Uno & ESP32) and OpenCV/ML vision on real sample images."""

from pathlib import Path

import cv2

from analyzer.catalog import COMPONENTS
from analyzer.planner_local import build_wiring_plan
from analyzer.vision_local import LocalKitVisionEngine

ROOT = Path(__file__).resolve().parent.parent


def test_every_component_generates_drc_clean_plan_for_uno_and_esp32() -> None:
    for mcu in ("arduino_uno_r3", "esp32_devkit_v1"):
        for comp in COMPONENTS:
            plan = build_wiring_plan(
                user_goal=f"Podłącz {comp.name_pl}",
                primary_component_id=comp.id,
                mcu=mcu,
            )
            assert plan.drc_passed, f"Plan dla {comp.id} na {mcu} nie przeszedł DRC: {plan.drc_issues}"
            assert plan.wires, f"Brak przewodów w planie dla {comp.id}"
            assert "void setup()" in plan.arduino_code


def test_combo_recipes_drc_clean() -> None:
    combos = [
        ("Chcę sterować zieloną diodą za pomocą potencjometru 10k", "arduino_uno_r3"),
        ("Zamek RFID RC522 otwierający serwo SG90", "esp32_devkit_v1"),
        ("Stacja pogodowa DHT11 z wyświetlaczem LCD1602", "arduino_uno_r3"),
    ]
    for prompt, mcu in combos:
        plan = build_wiring_plan(prompt, mcu=mcu)
        assert plan.drc_passed, f"Combo '{prompt}' ({mcu}) ma błędy DRC: {plan.drc_issues}"


def test_vision_engine_detects_real_user_desk_scene() -> None:
    eng = LocalKitVisionEngine()
    scene_path = ROOT / "static" / "assets" / "samples" / "scene_potentiometer_uno.jpg"
    img = cv2.imread(str(scene_path))
    assert img is not None
    res = eng.analyze_desk_scene(img)
    detected_ids = {d["component_id"] for d in res["detections"]}
    assert "breadboard_830" in detected_ids
    assert "arduino_uno_r3" in detected_ids
    assert "potentiometer_10k" in detected_ids
    assert "led_green" in detected_ids
    assert "jumper_wires_mm" in detected_ids


def test_ml_classifier_recognizes_kit_components() -> None:
    eng = LocalKitVisionEngine()
    for cid in ("dht11_module", "rfid_rc522", "servo_sg90", "esp32_devkit_v1", "lcd_1602"):
        im = cv2.imread(str(ROOT / "static" / "assets" / "components" / f"{cid}.png"))
        assert im is not None
        ranked, box = eng.classify_component(im, top_k=1)
        assert ranked[0][0] == cid
        assert len(box) == 4
