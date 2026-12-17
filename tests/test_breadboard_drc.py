"""Tests for 830-point breadboard Union-Find netlist extraction and Electrical DRC checks."""

from analyzer.breadboard import (
    ComponentPlacement,
    PinPlacement,
    WireStep,
    WiringPlan,
    validate_wiring_plan,
)


def test_detects_5v_to_gnd_short_circuit() -> None:
    plan = WiringPlan(
        title_pl="Test zwarcia",
        mcu="arduino_uno_r3",
        summary_pl="",
        spoken_intro_pl="",
        wires=[
            WireStep(1, "UNO:5V", "a10", "red", ""),
            WireStep(2, "UNO:GND", "e10", "black", ""),
        ],
    )
    validated = validate_wiring_plan(plan)
    assert not validated.drc_passed
    assert any(i.code == "SHORT_5V_GND" for i in validated.drc_issues)


def test_detects_same_row_component_pin_self_short() -> None:
    plan = WiringPlan(
        title_pl="Dioda w jednym rzędzie",
        mcu="arduino_uno_r3",
        summary_pl="",
        spoken_intro_pl="",
        placements=[
            ComponentPlacement(
                "led_red",
                "Dioda czerwona",
                [PinPlacement("Anoda", "b15"), PinPlacement("Katoda", "d15")],
            )
        ],
    )
    validated = validate_wiring_plan(plan)
    assert not validated.drc_passed
    assert any(i.code == "PIN_SELF_SHORT" for i in validated.drc_issues)


def test_detects_led_without_resistor() -> None:
    plan = WiringPlan(
        title_pl="Dioda bez rezystora",
        mcu="arduino_uno_r3",
        summary_pl="",
        spoken_intro_pl="",
        placements=[
            ComponentPlacement(
                "led_green",
                "Dioda zielona",
                [PinPlacement("Anoda", "e12"), PinPlacement("Katoda", "e13")],
            )
        ],
        wires=[
            WireStep(1, "UNO:D9", "a12", "green", ""),
            WireStep(2, "UNO:GND", "a13", "black", ""),
        ],
    )
    validated = validate_wiring_plan(plan)
    assert not validated.drc_passed
    assert any(i.code == "LED_MISSING_RESISTOR" for i in validated.drc_issues)


def test_detects_rc522_5v_overvoltage_and_esp32_5v_gpio() -> None:
    plan_rc = WiringPlan(
        title_pl="RC522 na 5V",
        mcu="arduino_uno_r3",
        summary_pl="",
        spoken_intro_pl="",
        placements=[
            ComponentPlacement("rfid_rc522", "RFID", [PinPlacement("3.3V", "e20"), PinPlacement("GND", "e21")])
        ],
        wires=[
            WireStep(1, "UNO:5V", "a20", "red", ""),
            WireStep(2, "UNO:GND", "a21", "black", ""),
        ],
    )
    v_rc = validate_wiring_plan(plan_rc)
    assert not v_rc.drc_passed
    assert any(i.code == "RC522_OVERVOLTAGE_5V" for i in v_rc.drc_issues)

    plan_esp = WiringPlan(
        title_pl="ESP32 5V na GPIO",
        mcu="esp32_devkit_v1",
        summary_pl="",
        spoken_intro_pl="",
        wires=[WireStep(1, "ESP32:VIN", "ESP32:GPIO4", "red", "")],
    )
    v_esp = validate_wiring_plan(plan_esp)
    assert not v_esp.drc_passed
    assert any(i.code == "ESP32_GPIO_5V" for i in v_esp.drc_issues)
