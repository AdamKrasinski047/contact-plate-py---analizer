"""Tests verifying every component in the user's RFID UNO Kit + ESP32 is cataloged and has an asset."""

from pathlib import Path

from analyzer.catalog import CATALOG_BY_ID, COMPONENTS, detect_target_mcu, find_components_in_text

ROOT = Path(__file__).resolve().parent.parent


def test_all_user_kit_items_and_esp32_present() -> None:
    required_queries = [
        "Uno R3",
        "ESP32",
        "płytka stykowa",
        "dioda czerwona",
        "dioda żółta",
        "dioda zielona",
        "czujnik płomieni",
        "fotorezystor",
        "czujnik drgań",
        "odbiornik IR",
        "LM35DZ",
        "tact-switch",
        "nakładka",
        "buzzer pasywny",
        "buzzer z generatorem",
        "74HC595",
        "4-cyfrowy",
        "1-cyfrowy",
        "matryca LED",
        "DHT11",
        "czujnik dźwięku",
        "dioda RGB",
        "rezystor 220",
        "rezystor 1k",
        "rezystor 10k",
        "przewody męsko-męskie",
        "przewody męsko-żeńskie",
        "gniazdo 9V",
        "28BYJ-48",
        "ULN2003",
        "SG90",
        "przekaźnik",
        "DS1302",
        "klawiatura 4x4",
        "pilot 21 klawiszy",
        "joystick",
        "potencjometr 10k",
        "czytnik RFID",
        "czujnik poziomu wody",
        "LCD1602",
        "goldpiny",
        "kabel USB",
        "organizer",
    ]
    for q in required_queries:
        matches = find_components_in_text(q)
        assert matches, f"Brak dopasowania w katalogu dla elementu z listy zestawu: {q}"


def test_every_component_has_extracted_thumbnail_and_pins() -> None:
    comp_dir = ROOT / "static" / "assets" / "components"
    assert len(COMPONENTS) == len(CATALOG_BY_ID)
    for comp in COMPONENTS:
        assert comp.pins, f"Element {comp.id} nie ma zdefiniowanych wyprowadzeń"
        img_file = comp_dir / f"{comp.id}.png"
        assert img_file.is_file(), f"Brak wygenerowanego zdjęcia elementu: {img_file}"


def test_detect_target_mcu() -> None:
    assert detect_target_mcu("Podłącz DHT11 do ESP 32") == "esp32_devkit_v1"
    assert detect_target_mcu("Podłącz serwo do Arduino Uno") == "arduino_uno_r3"
