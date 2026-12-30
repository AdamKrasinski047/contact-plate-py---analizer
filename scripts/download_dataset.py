#!/usr/bin/env python3
"""Pobiera zdjęcia elementów z internetu (Wikimedia Commons + Openverse) do `data/web_images/<id>/`.

Oba źródła to legalne, darmowe API bez klucza; zdjęcia mają otwarte licencje (CC / domena publiczna).
Autorzy i licencje zapisywane są w `data/web_images/manifest.jsonl`.

Użycie:
    python scripts/download_dataset.py                 # wszystkie klasy, do 120 zdjęć na klasę
    python scripts/download_dataset.py --per-class 200 --only led_red,servo_sg90
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import io
import json
import re
import sys
import time
from pathlib import Path

import httpx
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analyzer.catalog import COMPONENTS  # noqa: E402

OUT = ROOT / "data" / "web_images"
UA = {"User-Agent": "BreadboardAnalyzerDatasetBot/1.0 (https://github.com/AdamKrasinski047/contact-plate-py---analizer; educational) httpx"}

# Zapytania angielskie – im bardziej "produktowe", tym czystsze zdjęcia.
QUERIES: dict[str, list[str]] = {
    "arduino_uno_r3": ["Arduino Uno R3", "Arduino Uno board", "Arduino Uno clone SMD", "Arduino UNO ATmega328P board"],
    "esp32_devkit_v1": ["ESP32 DevKit", "ESP32 development board", "ESP32 WROOM-32 board", "ESP-WROOM-32 module"],
    "breadboard_830": ["solderless breadboard", "breadboard 830 tie points", "breadboard electronics prototype", "protoboard breadboard"],
    "led_red": ["red LED 5mm", "red light emitting diode", "LED red through-hole"],
    "led_yellow": ["yellow LED 5mm", "yellow light emitting diode", "LED yellow through-hole"],
    "led_green": ["green LED 5mm", "green light emitting diode", "LED green through-hole"],
    "rgb_led": ["RGB LED", "RGB LED module Arduino", "tri-color LED common cathode"],
    "seg7_1digit": ["seven segment display single digit", "7-segment LED display 1 digit"],
    "seg7_4digit": ["4 digit seven segment display", "4-digit 7-segment LED display Arduino"],
    "led_matrix_8x8": ["8x8 LED matrix", "dot matrix LED display 8x8", "MAX7219 LED matrix"],
    "lcd_1602": ["LCD1602", "16x2 character LCD display", "HD44780 LCD 16x2", "LCD 1602 Arduino"],
    "dht11_module": ["DHT11 sensor", "DHT11 temperature humidity sensor", "DHT22 DHT11 module"],
    "lm35dz": ["LM35 temperature sensor", "LM35 TO-92", "LM35DZ"],
    "flame_sensor": ["flame sensor module Arduino", "IR flame sensor", "infrared flame detector module"],
    "photoresistor_5528": ["photoresistor", "light dependent resistor LDR", "LDR GL5528", "photocell CdS"],
    "tilt_vibration_sw": ["tilt switch ball", "vibration sensor switch SW-520D", "tilt sensor module Arduino"],
    "ir_receiver": ["IR receiver VS1838B", "TSOP infrared receiver", "infrared receiver 38kHz", "IR receiver module Arduino"],
    "sound_sensor_ky037": ["sound sensor module Arduino", "KY-037 microphone module", "LM393 sound detection module"],
    "water_sensor": ["water level sensor Arduino", "rain water sensor module", "water level detection sensor board"],
    "rfid_rc522": ["RC522 RFID", "MFRC522 RFID reader module", "RFID RC522 Arduino", "RFID card keyfob Mifare"],
    "tact_switch": ["tactile switch", "tact switch 6x6mm", "push button switch PCB", "momentary push button 4 pin"],
    "button_cap": ["tactile switch cap", "tact switch button cap colored", "push button cap 6mm"],
    "potentiometer_10k": ["potentiometer 10k", "rotary potentiometer", "trimmer potentiometer", "potentiometer Arduino"],
    "joystick_ky023": ["analog joystick module Arduino", "KY-023 joystick", "thumb joystick breakout"],
    "keypad_4x4": ["4x4 matrix keypad", "membrane keypad 4x4 Arduino", "keypad 16 keys membrane"],
    "ir_remote_21": ["infrared remote control mini", "Arduino IR remote 21 keys", "mini remote control 21 button"],
    "buzzer_active": ["active buzzer", "piezo buzzer 5V Arduino", "buzzer module with oscillator"],
    "buzzer_passive": ["passive buzzer", "piezo buzzer", "piezo speaker element"],
    "servo_sg90": ["SG90 servo", "micro servo 9g", "servo motor SG90 Arduino", "hobby servo"],
    "stepper_28byj48": ["28BYJ-48 stepper motor", "28BYJ-48", "stepper motor 5V gear"],
    "driver_uln2003": ["ULN2003 driver board", "ULN2003 stepper driver", "ULN2003 stepper motor driver module"],
    "relay_5v": ["relay module 5V Arduino", "1 channel relay module", "SRD-05VDC relay module"],
    "ic_74hc595": ["74HC595", "SN74HC595N shift register", "74HC595 DIP-16 IC"],
    "rtc_ds1302": ["DS1302 RTC module", "real time clock module DS1302", "DS1307 RTC module Arduino"],
    "resistor_220r": ["resistor through-hole", "carbon film resistor color bands", "axial resistor 1/4W", "resistor 220 ohm"],
    "resistor_1k": [],  # współdzielą zdjęcia z resistor_220r (patrz niżej)
    "resistor_10k": [],
    "jumper_wires_mm": ["jumper wires male to male", "Dupont jumper wires", "breadboard jumper wires colorful", "jumper wire Arduino"],
    "jumper_wires_mf": ["jumper wires male female", "Dupont cable female", "Dupont wires ribbon"],
    "battery_9v_clip": ["9V battery snap connector DC jack", "9V battery clip barrel plug", "9V battery connector"],
    "usb_cable_ab": ["USB A to B cable printer", "USB type B cable Arduino", "USB-B cable"],
    "pin_header_male": ["pin header 2.54mm", "male pin header strip", "breakaway header pins"],
    "resistor_card": ["resistor assortment kit", "electronic components organizer box", "resistor color code chart"],
}


# Dodatkowe, krótkie zapytania – długie frazy często zwracają 0 wyników.
EXTRA = {
    "servo_sg90": ["servo", "servo motor", "RC servo", "servomotor"],
    "arduino_uno_r3": ["Arduino", "Arduino board"],
    "esp32_devkit_v1": ["ESP32", "ESP8266 NodeMCU"],
    "breadboard_830": ["breadboard", "protoboard"],
    "led_red": ["red LED", "LED"], "led_yellow": ["yellow LED", "LED lamp yellow"], "led_green": ["green LED", "LED diode"],
    "rgb_led": ["RGB LED", "LED RGB"], "seg7_1digit": ["seven segment display", "7-segment display"],
    "seg7_4digit": ["seven segment display", "7 segment 4 digit"], "led_matrix_8x8": ["LED matrix", "dot matrix display"],
    "lcd_1602": ["LCD display Arduino", "character LCD", "HD44780"], "dht11_module": ["DHT11", "DHT22"],
    "lm35dz": ["LM35", "temperature sensor TO-92", "TO-92 transistor"], "flame_sensor": ["flame sensor"],
    "photoresistor_5528": ["LDR", "photocell", "light sensor resistor"], "tilt_vibration_sw": ["tilt switch", "vibration sensor"],
    "ir_receiver": ["TSOP1738", "infrared receiver"], "sound_sensor_ky037": ["sound sensor", "microphone module"],
    "water_sensor": ["water sensor", "water level sensor"], "rfid_rc522": ["RFID reader", "RFID tag keyfob", "MFRC522"],
    "tact_switch": ["push button", "tactile switch", "pushbutton electronic"], "button_cap": ["button cap"],
    "potentiometer_10k": ["potentiometer", "trimpot", "variable resistor"], "joystick_ky023": ["joystick module", "thumb joystick"],
    "keypad_4x4": ["keypad", "matrix keypad"], "ir_remote_21": ["IR remote control", "remote control infrared"],
    "buzzer_active": ["buzzer", "piezo buzzer"], "buzzer_passive": ["buzzer", "piezo"],
    "stepper_28byj48": ["stepper motor", "28BYJ-48"], "driver_uln2003": ["ULN2003", "stepper driver"],
    "relay_5v": ["relay module", "relay board"], "ic_74hc595": ["shift register IC", "DIP IC chip", "74HC595"],
    "rtc_ds1302": ["RTC module", "DS3231"], "resistor_220r": ["resistor", "resistors", "resistor 1k ohm"],
    "jumper_wires_mm": ["jumper wires", "Dupont wires"], "jumper_wires_mf": ["Dupont jumper", "jumper cable female"],
    "battery_9v_clip": ["9V battery connector", "battery snap"], "usb_cable_ab": ["USB cable", "USB B plug"],
    "pin_header_male": ["pin header", "header pins"], "resistor_card": ["electronic components", "electronics parts box"],
}
for _k, _v in EXTRA.items():
    QUERIES[_k] = QUERIES.get(_k, []) + [q for q in _v if q not in QUERIES.get(_k, [])]

BAD_NAME = re.compile(r"(diagram|schematic|circuit|logo|icon|symbol|\.svg|\.pdf|\.gif|\.tif|screenshot|chart|plot|graph|map)", re.I)


def _commons_pages_to_items(data: dict) -> list[dict]:
    out: list[dict] = []
    for page in (data.get("query", {}).get("pages", {}) or {}).values():
        ii = (page.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in ("image/jpeg", "image/png") or BAD_NAME.search(page.get("title", "")):
            continue
        meta = ii.get("extmetadata", {})
        out.append({
            "url": ii.get("thumburl") or ii.get("url"), "source": "commons", "page": ii.get("descriptionurl"),
            "license": meta.get("LicenseShortName", {}).get("value", ""),
            "author": re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", ""))[:80],
            "title": page.get("title", ""),
        })
    return out


def commons_category_files(client: httpx.Client, query: str, limit: int) -> list[dict]:
    """Znajduje kategorie Commons pasujące do zapytania i zwraca pliki z ich zawartości."""
    out: list[dict] = []
    try:
        r = client.get("https://commons.wikimedia.org/w/api.php", params={
            "action": "query", "format": "json", "list": "search", "srsearch": query,
            "srnamespace": 14, "srlimit": 3}, timeout=30)
        cats = [x["title"] for x in r.json().get("query", {}).get("search", [])]
    except Exception:
        return out
    for cat in cats:
        cont: dict = {}
        while len(out) < limit:
            params = {
                "action": "query", "format": "json", "generator": "categorymembers", "gcmtitle": cat,
                "gcmtype": "file", "gcmlimit": 50, "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
                "iiurlwidth": 512, **cont,
            }
            try:
                data = client.get("https://commons.wikimedia.org/w/api.php", params=params, timeout=30).json()
            except Exception:
                break
            out.extend(_commons_pages_to_items(data))
            if "continue" not in data:
                break
            cont = data["continue"]
        time.sleep(0.3)
    return out[:limit]


def commons_search(client: httpx.Client, query: str, limit: int) -> list[dict]:
    out: list[dict] = []
    cont: dict = {}
    while len(out) < limit:
        params = {
            "action": "query", "format": "json", "generator": "search", "gsrsearch": query,
            "gsrnamespace": 6, "gsrlimit": 50, "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
            "iiurlwidth": 512, **cont,
        }
        try:
            data = client.get("https://commons.wikimedia.org/w/api.php", params=params, timeout=30).json()
        except Exception:
            break
        out.extend(_commons_pages_to_items(data))
        if "continue" not in data or cont.get("gsroffset", 0) >= 150:
            break
        cont = data["continue"]
    return out[:limit]


def openverse_search(client: httpx.Client, query: str, limit: int) -> list[dict]:
    out: list[dict] = []
    for page in range(1, 9):
        if len(out) >= limit:
            break
        try:
            r = client.get(
                "https://api.openverse.org/v1/images/",
                params={"q": query, "page_size": 20, "page": page, "mature": "false", "category": "photograph"},
                timeout=30,
            )
            if r.status_code != 200:
                break
            results = r.json().get("results", [])
        except Exception:
            break
        if not results:
            break
        for it in results:
            if BAD_NAME.search(it.get("title") or "") or it.get("filetype") not in (None, "jpg", "jpeg", "png"):
                continue
            out.append({
                "url": it.get("thumbnail") or it.get("url"), "source": "openverse", "page": it.get("foreign_landing_url"),
                "license": f"{it.get('license', '')} {it.get('license_version', '')}".strip(),
                "author": (it.get("creator") or "")[:80], "title": it.get("title") or "",
            })
        time.sleep(0.4)
    return out[:limit]


def fetch_image(client: httpx.Client, item: dict) -> tuple[dict, bytes] | None:
    for attempt in range(2):
        try:
            r = client.get(item["url"], timeout=30, follow_redirects=True)
            if r.status_code == 429:
                time.sleep(3 + 3 * attempt)
                continue
            if r.status_code != 200 or len(r.content) < 4000:
                return None
            im = Image.open(io.BytesIO(r.content))
            if min(im.size) < 180:
                return None
            return item, r.content
        except Exception:
            return None
    return None


def ahash(data: bytes) -> int:
    im = Image.open(io.BytesIO(data)).convert("L").resize((8, 8))
    a = np.asarray(im, dtype=np.float32)
    bits = (a > a.mean()).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=120)
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    only = {s.strip() for s in args.only.split(",") if s.strip()}

    OUT.mkdir(parents=True, exist_ok=True)
    manifest = open(OUT / "manifest.jsonl", "a", encoding="utf-8")
    with httpx.Client(headers=UA) as client:
        for comp in COMPONENTS:
            cid = comp.id
            if only and cid not in only:
                continue
            queries = QUERIES.get(cid) or []
            if not queries:
                continue
            folder = OUT / cid
            folder.mkdir(exist_ok=True)
            have = {p.stem for p in folder.glob("*.jpg")}
            hashes: list[int] = []
            for p in folder.glob("*.jpg"):
                try:
                    hashes.append(ahash(p.read_bytes()))
                except Exception:
                    pass
            if len(have) >= args.per_class:
                print(f"[{cid}] już {len(have)} zdjęć – pomijam")
                continue

            cands: list[dict] = []
            seen_urls: set[str] = set()
            for q in queries:
                for src in (commons_search, commons_category_files, openverse_search):
                    for it in src(client, q, args.per_class):
                        if it["url"] and it["url"] not in seen_urls:
                            seen_urls.add(it["url"])
                            cands.append(it)
            added = 0
            with cf.ThreadPoolExecutor(max_workers=6) as ex:
                futs = [ex.submit(fetch_image, client, c) for c in cands]
                for f in cf.as_completed(futs):
                    res = f.result()
                    if not res or len(have) + added >= args.per_class * 1.5:
                        continue
                    item, data = res
                    try:
                        h = ahash(data)
                    except Exception:
                        continue
                    if any(bin(h ^ o).count("1") <= 4 for o in hashes):
                        continue
                    hashes.append(h)
                    name = hashlib.sha1(data).hexdigest()[:12]
                    Image.open(io.BytesIO(data)).convert("RGB").save(folder / f"{name}.jpg", quality=92)
                    manifest.write(json.dumps({"class": cid, "file": f"{cid}/{name}.jpg", **item}, ensure_ascii=False) + "\n")
                    added += 1
            manifest.flush()
            print(f"[{cid}] kandydatów {len(cands)}, dodano {added}, razem {len(have) + added}")
    manifest.close()


if __name__ == "__main__":
    main()
