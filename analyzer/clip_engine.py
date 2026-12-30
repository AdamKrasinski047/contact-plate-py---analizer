"""Rozpoznawanie elementów oparte o osadzenia CLIP (zdjęcie → wektor) + wytrenowaną głowicę.

Jak to działa:
1. Zdjęcie (kadr z kamery) → CLIP ViT → znormalizowany wektor 512 liczb opisujący "o co chodzi na obrazku".
2. Wektor trafia do trzech niezależnych źródeł wiedzy, których wyniki łączymy:
   a) głowica LogisticRegression wytrenowana na tysiącach zdjęć z internetu + zdjęciach zestawu,
   b) "zero-shot": podobieństwo do opisów tekstowych ("a photo of a SG90 micro servo"),
   c) pamięć kNN Twoich własnych zdjęć z kamery (przycisk "Naucz" w aplikacji) – ma najwyższy priorytet.
Gdy brak `torch`/`transformers` lub modelu, aplikacja korzysta ze starego klasyfikatora OpenCV.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

import numpy as np

MODELS_DIR = Path(__file__).resolve().parent / "models"
HEAD_PATH = MODELS_DIR / "clip_head.npz"
CUSTOM_CLIP_PATH = MODELS_DIR / "custom_clip.npz"
CLIP_MODEL_NAME = os.environ.get("CLIP_MODEL", "openai/clip-vit-base-patch32")

# Rezystory różnią się tylko paskami koloru – model uczy się jednej klasy i dzieli ją na wartości.
CLASS_GROUPS: dict[str, list[str]] = {"resistor_220r": ["resistor_220r", "resistor_1k", "resistor_10k"]}

# Opisy do zero-shot (angielski – CLIP najlepiej zna angielski).
TEXT_PROMPTS: dict[str, str] = {
    "arduino_uno_r3": "an Arduino Uno R3 microcontroller board",
    "esp32_devkit_v1": "an ESP32 DevKit development board with a metal WiFi module",
    "breadboard_830": "a white solderless breadboard with many holes",
    "led_red": "a red 5mm LED diode",
    "led_yellow": "a yellow 5mm LED diode",
    "led_green": "a green 5mm LED diode",
    "rgb_led": "an RGB LED with four legs",
    "seg7_1digit": "a single digit seven segment LED display",
    "seg7_4digit": "a four digit seven segment LED display",
    "led_matrix_8x8": "an 8x8 LED dot matrix display",
    "lcd_1602": "a 16x2 character LCD1602 display module with blue backlight",
    "dht11_module": "a DHT11 blue temperature and humidity sensor",
    "lm35dz": "an LM35 temperature sensor in a black TO-92 package",
    "flame_sensor": "a flame sensor module with a black infrared photodiode",
    "photoresistor_5528": "a photoresistor LDR light sensor with a wavy track",
    "tilt_vibration_sw": "a tilt vibration ball switch sensor",
    "ir_receiver": "an infrared IR receiver VS1838B in a black package",
    "sound_sensor_ky037": "a sound sensor microphone module with a blue potentiometer",
    "water_sensor": "a water level sensor board with exposed traces",
    "rfid_rc522": "an RC522 RFID reader module with a white card and a blue keyfob",
    "tact_switch": "a small black tactile push button switch",
    "button_cap": "a colored round cap for a tactile button",
    "potentiometer_10k": "a rotary potentiometer with a knob",
    "joystick_ky023": "an analog thumb joystick module",
    "keypad_4x4": "a 4x4 membrane matrix keypad with 16 buttons",
    "ir_remote_21": "a small infrared remote control with 21 buttons",
    "buzzer_active": "a black cylindrical active buzzer",
    "buzzer_passive": "a black cylindrical passive piezo buzzer",
    "servo_sg90": "a blue SG90 micro servo motor with three wires",
    "stepper_28byj48": "a 28BYJ-48 stepper motor, a silver cylinder with a blue cable",
    "driver_uln2003": "a ULN2003 stepper motor driver board with four LEDs",
    "relay_5v": "a blue 1 channel relay module",
    "ic_74hc595": "a 74HC595 shift register DIP-16 integrated circuit chip",
    "rtc_ds1302": "a DS1302 real time clock module with a coin cell battery",
    "resistor_220r": "a through-hole resistor with colored bands",
    "resistor_1k": "a through-hole resistor with colored bands",
    "resistor_10k": "a through-hole resistor with colored bands",
    "jumper_wires_mm": "colorful male to male jumper wires",
    "jumper_wires_mf": "colorful male to female dupont jumper wires",
    "battery_9v_clip": "a 9V battery clip with a DC barrel plug",
    "usb_cable_ab": "a USB A to B printer cable",
    "pin_header_male": "a strip of male pin headers",
    "resistor_card": "a plastic organizer box with electronic components",
}


class ClipEngine:
    """Leniwie ładowany silnik CLIP; bezpieczny wątkowo."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model = None
        self._processor = None
        self._torch = None
        self.available: bool | None = None  # None = jeszcze nie sprawdzono
        self.error = ""
        self.head: dict[str, Any] | None = None
        self.custom_X: np.ndarray = np.zeros((0, 512), dtype=np.float32)
        self.custom_y: list[str] = []
        self._text_emb: np.ndarray | None = None
        self._load_head()

    # --- ładowanie ---
    def _load_head(self) -> None:
        if HEAD_PATH.exists():
            z = np.load(HEAD_PATH, allow_pickle=True)
            self.head = {
                "classes": [str(c) for c in z["classes"]],
                "W": z["W"].astype(np.float32),
                "b": z["b"].astype(np.float32),
                "text": z["text"].astype(np.float32),
                "model_name": str(z["model_name"]),
            }
            self._text_emb = self.head["text"]
        if CUSTOM_CLIP_PATH.exists():
            z = np.load(CUSTOM_CLIP_PATH, allow_pickle=True)
            self.custom_X = z["X"].astype(np.float32)
            self.custom_y = [str(v) for v in z["y"]]

    def _ensure_model(self) -> bool:
        if self.available is not None:
            return self.available
        with self._lock:
            if self.available is not None:
                return self.available
            if self.head is None:
                self.available, self.error = False, "brak clip_head.npz (uruchom scripts/train_clip.py)"
                return False
            try:
                import torch
                from transformers import CLIPModel, CLIPProcessor

                torch.set_num_threads(max(1, (os.cpu_count() or 2)))
                name = self.head["model_name"]
                self._model = CLIPModel.from_pretrained(name).eval()
                self._processor = CLIPProcessor.from_pretrained(name)
                self._torch = torch
                self.available = True
            except Exception as exc:  # brak torch / brak sieci przy pierwszym pobraniu modelu
                self.available, self.error = False, f"{type(exc).__name__}: {exc}"[:200]
        return bool(self.available)

    # --- osadzenia ---
    def embed_bgr(self, frames: list[np.ndarray]) -> np.ndarray:
        import cv2
        from PIL import Image

        imgs = [Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)) for f in frames]
        return self.embed_pil(imgs)

    def embed_pil(self, imgs: list) -> np.ndarray:
        torch = self._torch
        inputs = self._processor(images=imgs, return_tensors="pt")
        with torch.no_grad():
            feats = self._model.get_image_features(**inputs)
            if not isinstance(feats, torch.Tensor):  # nowsze wersje transformers
                feats = feats.pooler_output if hasattr(feats, "pooler_output") else feats[0]
        feats = feats / feats.norm(dim=-1, keepdim=True)
        return feats.cpu().numpy().astype(np.float32)

    # --- klasyfikacja ---
    def classify(self, bgr: np.ndarray, top_k: int = 3) -> list[tuple[str, float]] | None:
        if not self._ensure_model():
            return None
        emb = self.embed_bgr([bgr])[0]
        head = self.head
        classes: list[str] = head["classes"]

        logits = emb @ head["W"].T + head["b"]
        p_head = _softmax(logits)

        p_zero = _softmax(100.0 * (head["text"] @ emb))  # skala logitów CLIP

        probs = 0.75 * p_head + 0.25 * p_zero

        if len(self.custom_y):
            sims = self.custom_X @ emb
            for cls in set(self.custom_y):
                idx = [i for i, y in enumerate(self.custom_y) if y == cls]
                best = float(sims[idx].max())
                if best > 0.80 and cls in classes:
                    probs[classes.index(cls)] += (best - 0.80) * 5.0  # do +1.0 przy idealnym dopasowaniu
            probs = probs / probs.sum()

        scores: dict[str, float] = {}
        for cid, p in zip(classes, probs):
            members = CLASS_GROUPS.get(cid)
            if members:
                for m in members:
                    scores[m] = float(p) / len(members)
            else:
                scores[cid] = float(p)
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
        return [(cid, round(min(0.99, v), 3)) for cid, v in ranked]

    def teach(self, bgr: np.ndarray, component_id: str) -> int | None:
        """Zapisuje Twoje zdjęcie z kamery (z lekkimi wariantami) jako wzorzec dla klasy."""
        if not self._ensure_model():
            return None
        import cv2

        variants = [bgr, cv2.flip(bgr, 1), cv2.convertScaleAbs(bgr, alpha=1.1, beta=10), cv2.convertScaleAbs(bgr, alpha=0.9, beta=-10)]
        embs = self.embed_bgr(variants)
        self.custom_X = np.concatenate([self.custom_X, embs], axis=0)
        self.custom_y += [component_id] * len(variants)
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        np.savez(CUSTOM_CLIP_PATH, X=self.custom_X, y=np.array(self.custom_y, dtype=object))
        return sum(1 for y in self.custom_y if y == component_id)


def _softmax(x: np.ndarray) -> np.ndarray:
    x = x - x.max()
    e = np.exp(x)
    return e / e.sum()


_ENGINE: ClipEngine | None = None


def get_clip_engine() -> ClipEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = ClipEngine()
    return _ENGINE
