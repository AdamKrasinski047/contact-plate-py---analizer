"""Local Computer Vision (OpenCV) & Few-Shot Machine Learning Component Recognizer.

Provides two zero-API-key real-time capabilities optimized for 1080p webcams:
1. `inspect_component_frame`: Classifies a component held up to the camera ('Pokaż do kamery')
   using a foreground-isolated feature descriptor (HSV + spatial Lab pyramid + Sobel HOG +
   hole/circle geometry) and a scikit-learn RandomForest + Nearest-Prototype ensemble
   pretrained on the RFID UNO Kit reference imagery, with 1-click live camera retraining.
2. `analyze_scene_frame`: Detects the 830-point breadboard, Arduino Uno R3, ESP32 DevKit V1,
   jumper wires (with wire color breakdown), LEDs, potentiometers, and kit modules on the desk,
   returning normalized `[y0, x0, y1, x1]` (0..1000) bounding boxes.
"""

from __future__ import annotations

import base64
import pickle
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from analyzer.catalog import CATALOG_BY_ID, COMPONENTS
from analyzer.clip_engine import get_clip_engine

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
CLASSIFIER_PATH = MODELS_DIR / "kit_classifier.pkl"
CUSTOM_SAMPLES_PATH = MODELS_DIR / "custom_samples.npz"


@dataclass
class DetectionBox:
    component_id: str
    label_pl: str
    confidence: float
    box_2d: list[int]  # [y0, x0, y1, x1] normalized 0..1000
    details_pl: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def decode_image_bytes(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Nie udało się zdekodować obrazu z kamery/pliku.")
    return img


def decode_data_url_or_b64(image_b64: str) -> np.ndarray:
    if "," in image_b64 and image_b64.strip().startswith("data:"):
        image_b64 = image_b64.split(",", 1)[1]
    raw = base64.b64decode(image_b64)
    return decode_image_bytes(raw)


def _norm_box(x: int, y: int, w: int, h: int, img_w: int, img_h: int) -> list[int]:
    y0 = int(np.clip(round(y * 1000 / max(1, img_h)), 0, 1000))
    x0 = int(np.clip(round(x * 1000 / max(1, img_w)), 0, 1000))
    y1 = int(np.clip(round((y + h) * 1000 / max(1, img_h)), 0, 1000))
    x1 = int(np.clip(round((x + w) * 1000 / max(1, img_w)), 0, 1000))
    return [y0, x0, y1, x1]


def isolate_foreground_roi(bgr: np.ndarray) -> tuple[np.ndarray, list[int]]:
    """Isolate the foreground component held in front of camera or on a plain card."""
    h, w = bgr.shape[:2]
    # Focus on central 78% inspection zone if image is wide 16:9 webcam frame
    if w > h * 1.25:
        margin_x = int((w - h * 0.95) / 2)
        margin_y = int(h * 0.08)
        crop = bgr[margin_y : h - margin_y, margin_x : w - margin_x]
        ox, oy = margin_x, margin_y
    else:
        crop = bgr
        ox, oy = 0, 0

    ch, cw = crop.shape[:2]
    # Estimate border background color from 6px perimeter
    border_pixels = np.concatenate(
        [
            crop[:6, :, :].reshape(-1, 3),
            crop[-6:, :, :].reshape(-1, 3),
            crop[:, :6, :].reshape(-1, 3),
            crop[:, -6:, :].reshape(-1, 3),
        ],
        axis=0,
    )
    bg_median = np.median(border_pixels, axis=0)
    diff = np.linalg.norm(crop.astype(np.float32) - bg_median.astype(np.float32), axis=2)
    fg_mask = (diff > 26.0).astype(np.uint8) * 255
    fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))

    ys, xs = np.where(fg_mask > 0)
    if len(xs) > (ch * cw * 0.015):
        x0, x1 = int(np.percentile(xs, 2)), int(np.percentile(xs, 98))
        y0, y1 = int(np.percentile(ys, 2)), int(np.percentile(ys, 98))
        pad = 8
        x0 = max(0, x0 - pad)
        y0 = max(0, y0 - pad)
        x1 = min(cw, x1 + pad)
        y1 = min(ch, y1 + pad)
        if (x1 - x0) >= 16 and (y1 - y0) >= 16:
            roi = crop[y0:y1, x0:x1]
            box = _norm_box(ox + x0, oy + y0, x1 - x0, y1 - y0, w, h)
            return roi, box

    box = _norm_box(ox + int(cw * 0.15), oy + int(ch * 0.15), int(cw * 0.7), int(ch * 0.7), w, h)
    return crop, box


def extract_visual_features(bgr: np.ndarray) -> np.ndarray:
    """Compute a 164-dim scale-invariant visual descriptor for component classification."""
    roi, _ = isolate_foreground_roi(bgr)
    rh, rw = roi.shape[:2]
    aspect = float(rw) / float(max(1, rh))

    resized = cv2.resize(roi, (128, 128), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(resized, cv2.COLOR_BGR2LAB)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

    # Foreground mask against corners of resized patch
    corners = np.concatenate(
        [
            resized[:8, :8].reshape(-1, 3),
            resized[:8, -8:].reshape(-1, 3),
            resized[-8:, :8].reshape(-1, 3),
            resized[-8:, -8:].reshape(-1, 3),
        ],
        axis=0,
    )
    bg = np.median(corners, axis=0)
    fg = (np.linalg.norm(resized.astype(np.float32) - bg, axis=2) > 22.0).astype(np.uint8) * 255
    if np.count_nonzero(fg) < 120:
        fg = np.ones((128, 128), dtype=np.uint8) * 255

    # 1. Masked HSV color histogram (12 H x 4 S + 8 V = 56 dims)
    hist_hs = cv2.calcHist([hsv], [0, 1], fg, [12, 4], [0, 180, 0, 256]).flatten()
    hist_hs = hist_hs / (np.sum(hist_hs) + 1e-6)
    hist_v = cv2.calcHist([hsv], [2], fg, [8], [0, 256]).flatten()
    hist_v = hist_v / (np.sum(hist_v) + 1e-6)

    # 2. 4x4 spatial pyramid mean Lab + Saturation (4x4x4 = 64 dims)
    spatial = []
    for gy in range(4):
        for gx in range(4):
            patch_lab = lab[gy * 32 : (gy + 1) * 32, gx * 32 : (gx + 1) * 32]
            patch_s = hsv[gy * 32 : (gy + 1) * 32, gx * 32 : (gx + 1) * 32, 1]
            spatial.extend(np.mean(patch_lab, axis=(0, 1)) / 255.0)
            spatial.append(float(np.mean(patch_s)) / 255.0)

    # 3. Gradient orientation histogram (4x2 cells x 4 angle bins = 32 dims)
    gx_sobel = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy_sobel = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag, ang = cv2.cartToPolar(gx_sobel, gy_sobel, angleInDegrees=True)
    ang = ang % 180.0
    hog_feats = []
    for cy in range(2):
        for cx in range(4):
            m_cell = mag[cy * 64 : (cy + 1) * 64, cx * 32 : (cx + 1) * 32]
            a_cell = ang[cy * 64 : (cy + 1) * 64, cx * 32 : (cx + 1) * 32]
            bins, _ = np.histogram(a_cell, bins=4, range=(0, 180), weights=m_cell)
            hog_feats.extend(bins / (np.sum(bins) + 1e-5))

    # 4. Structural & color ratio cues (12 dims)
    edges = cv2.Canny(gray, 60, 160)
    edge_density = float(np.count_nonzero(edges)) / (128.0 * 128.0)

    # Dark pin-hole count (key cue for breadboard / 8x8 matrix)
    blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, np.ones((5, 5), np.uint8))
    _, dark_dots = cv2.threshold(blackhat, 38, 255, cv2.THRESH_BINARY)
    num_labels, _ = cv2.connectedComponents(dark_dots)
    dot_score = min(1.0, num_labels / 120.0)

    h_ch, s_ch, v_ch = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    fg_bool = fg > 0
    fg_total = float(max(1, np.count_nonzero(fg_bool)))

    blue_ratio = np.count_nonzero(fg_bool & (h_ch >= 92) & (h_ch <= 130) & (s_ch > 65)) / fg_total
    red_ratio = np.count_nonzero(fg_bool & ((h_ch <= 10) | (h_ch >= 168)) & (s_ch > 75)) / fg_total
    green_ratio = np.count_nonzero(fg_bool & (h_ch >= 36) & (h_ch <= 88) & (s_ch > 60)) / fg_total
    yellow_ratio = np.count_nonzero(fg_bool & (h_ch >= 16) & (h_ch <= 35) & (s_ch > 70)) / fg_total
    cyan_ratio = np.count_nonzero(fg_bool & (h_ch >= 85) & (h_ch <= 106) & (s_ch > 80) & (v_ch > 90)) / fg_total
    dark_ratio = np.count_nonzero(fg_bool & (v_ch < 65)) / fg_total
    silver_ratio = np.count_nonzero(fg_bool & (s_ch < 45) & (v_ch > 130)) / fg_total
    fill_ratio = fg_total / (128.0 * 128.0)

    struct = np.array(
        [
            np.clip(aspect / 3.0, 0.0, 1.0),
            np.clip(1.0 / max(0.33, aspect) / 3.0, 0.0, 1.0),
            edge_density,
            dot_score,
            blue_ratio,
            red_ratio,
            green_ratio,
            yellow_ratio,
            cyan_ratio,
            dark_ratio,
            silver_ratio,
            fill_ratio,
        ],
        dtype=np.float32,
    )

    feat = np.concatenate(
        [
            hist_hs.astype(np.float32),
            hist_v.astype(np.float32),
            np.array(spatial, dtype=np.float32),
            np.array(hog_feats, dtype=np.float32),
            struct,
        ]
    )
    norm = np.linalg.norm(feat) + 1e-8
    return (feat / norm).astype(np.float32)


class LocalKitVisionEngine:
    """Hybrid OpenCV + scikit-learn RandomForest + Live Few-Shot Prototype Engine."""

    def __init__(self) -> None:
        self.clf = None
        self.classes: list[str] = []
        self.prototypes: dict[str, np.ndarray] = {}
        self.custom_X: list[np.ndarray] = []
        self.custom_y: list[str] = []
        self.last_engine = "opencv_rf"
        self._load_models()

    def _load_models(self) -> None:
        if CLASSIFIER_PATH.exists():
            try:
                with open(CLASSIFIER_PATH, "rb") as f:
                    payload = pickle.load(f)
                self.clf = payload.get("clf")
                self.classes = list(payload.get("classes", []))
                self.prototypes = dict(payload.get("prototypes", {}))
            except Exception:
                self.clf = None

        if CUSTOM_SAMPLES_PATH.exists():
            try:
                npz = np.load(CUSTOM_SAMPLES_PATH, allow_pickle=True)
                self.custom_X = [row.astype(np.float32) for row in npz["X"]]
                self.custom_y = [str(lbl) for lbl in npz["y"]]
            except Exception:
                self.custom_X, self.custom_y = [], []

    def teach_from_frame(self, bgr: np.ndarray, component_id: str) -> dict[str, Any]:
        """Add live camera sample(s) to the local Few-Shot ML memory and persist to disk."""
        if component_id not in CATALOG_BY_ID:
            raise ValueError(f"Nieznany identyfikator elementu: {component_id}")

        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        clip_count = get_clip_engine().teach(bgr, component_id)
        # Add original + slight horizontal flip & brightness jitter for instant robustness
        variants = [
            bgr,
            cv2.flip(bgr, 1),
            cv2.convertScaleAbs(bgr, alpha=1.1, beta=10),
            cv2.convertScaleAbs(bgr, alpha=0.9, beta=-10),
        ]
        for v in variants:
            self.custom_X.append(extract_visual_features(v))
            self.custom_y.append(component_id)

        np.savez(
            CUSTOM_SAMPLES_PATH,
            X=np.stack(self.custom_X, axis=0),
            y=np.array(self.custom_y, dtype=object),
        )
        counts: dict[str, int] = {}
        for lbl in self.custom_y:
            counts[lbl] = counts.get(lbl, 0) + 1
        return {
            "saved_component_id": component_id,
            "total_custom_samples": len(self.custom_y),
            "samples_for_component": counts[component_id],
            "clip_samples_for_component": clip_count,
        }

    def classify_component(self, bgr: np.ndarray, top_k: int = 3) -> tuple[list[tuple[str, float]], list[int]]:
        """Classify a single component held in front of the camera."""
        _, box = isolate_foreground_roi(bgr)

        # Preferowany tor: osadzenia CLIP + głowica wytrenowana na zdjęciach z internetu (patrz clip_engine.py).
        clip_ranked = get_clip_engine().classify(bgr, top_k=top_k)
        if clip_ranked:
            self.last_engine = "clip"
            return clip_ranked, box
        self.last_engine = "opencv_rf"

        feat = extract_visual_features(bgr)
        scores: dict[str, float] = {c.id: 0.01 for c in COMPONENTS}

        # 1. Pretrained RandomForest probabilities
        if self.clf is not None and self.classes:
            probs = self.clf.predict_proba(feat.reshape(1, -1))[0]
            for cid, p in zip(self.classes, probs):
                scores[cid] = scores.get(cid, 0.0) + float(p) * 0.65

        # 2. Pretrained prototype cosine similarity
        for cid, proto in self.prototypes.items():
            sim = float(np.dot(feat, proto))
            scores[cid] = scores.get(cid, 0.0) + max(0.0, sim) * 0.35

        # 3. User's live camera Few-Shot samples (highest priority!)
        if self.custom_X:
            mat = np.stack(self.custom_X, axis=0)
            sims = mat @ feat
            best_idx = int(np.argmax(sims))
            for idx, sim in enumerate(sims):
                if sim > 0.78:
                    lbl = self.custom_y[idx]
                    scores[lbl] = scores.get(lbl, 0.0) + float(sim) * (1.35 if idx == best_idx else 0.35)

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
        # Normalize top scores into clean confidence [0..0.99]
        total_top = sum(v for _, v in ranked) + 1e-6
        normalized = [(cid, round(min(0.99, max(0.18, val / total_top)), 3)) for cid, val in ranked]
        return normalized, box

    def analyze_desk_scene(self, bgr: np.ndarray) -> dict[str, Any]:
        """Detect breadboard, Arduino Uno / ESP32, wires, LEDs, and mounted modules in a full frame."""
        h, w = bgr.shape[:2]
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        detections: list[DetectionBox] = []

        # 1. Detect 830 Breadboard (neutral low-saturation plastic body with dense periodic dark pin-holes)
        white_mask = ((hsv[:, :, 1] < 48) & (hsv[:, :, 2] > 115)).astype(np.uint8) * 255
        white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
        white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
        cnts, _ = cv2.findContours(white_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        breadboard_rect: tuple[int, int, int, int] | None = None
        best_bb_holes = 0
        for c in cnts:
            area = cv2.contourArea(c)
            if area < (h * w * 0.025):
                continue
            x, y, cw, ch = cv2.boundingRect(c)
            patch_gray = gray[y : y + ch, x : x + cw]
            bh = cv2.morphologyEx(patch_gray, cv2.MORPH_BLACKHAT, np.ones((7, 7), np.uint8))
            _, holes = cv2.threshold(bh, 30, 255, cv2.THRESH_BINARY)
            n_holes, _, stats, _ = cv2.connectedComponentsWithStats(holes)
            valid_holes = 0
            for i in range(1, n_holes):
                a = stats[i, cv2.CC_STAT_AREA]
                if 2 <= a <= max(80, int(h * w * 0.00022)):
                    valid_holes += 1
            if valid_holes >= 30 and valid_holes > best_bb_holes:
                best_bb_holes = valid_holes
                breadboard_rect = (x, y, cw, ch)

        if breadboard_rect is not None:
            bx, by, bw, bh_px = breadboard_rect
            detections.append(
                DetectionBox(
                    component_id="breadboard_830",
                    label_pl=CATALOG_BY_ID["breadboard_830"].name_pl,
                    confidence=round(min(0.98, 0.75 + best_bb_holes / 1000.0), 2),
                    box_2d=_norm_box(bx, by, bw, bh_px, w, h),
                    details_pl=f"Wykryto siatkę otworów stykowych (~{best_bb_holes} widocznych punktów).",
                )
            )

        # 2. Detect Arduino Uno R3 (saturated teal-blue solder mask PCB; MORPH_OPEN separates thin blue wires)
        uno_mask = (
            (hsv[:, :, 0] >= 94)
            & (hsv[:, :, 0] <= 125)
            & (hsv[:, :, 1] >= 120)
            & (hsv[:, :, 2] >= 42)
        ).astype(np.uint8) * 255
        uno_mask = cv2.morphologyEx(uno_mask, cv2.MORPH_CLOSE, np.ones((13, 13), np.uint8))
        uno_mask = cv2.morphologyEx(uno_mask, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        uno_cnts, _ = cv2.findContours(uno_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        uno_rect: tuple[int, int, int, int] | None = None
        if uno_cnts:
            c_uno = max(uno_cnts, key=cv2.contourArea)
            if cv2.contourArea(c_uno) > (h * w * 0.02):
                ux, uy, uw, uh = cv2.boundingRect(c_uno)
                pad_u = int(min(uw, uh) * 0.08)
                ux = max(0, ux - pad_u)
                uy = max(0, uy - pad_u)
                uw = min(w - ux, uw + 2 * pad_u)
                uh = min(h - uy, uh + 2 * pad_u)
                uno_rect = (ux, uy, uw, uh)

                uno_hsv = hsv[uy : uy + uh, ux : ux + uw]
                glowing = np.count_nonzero((uno_hsv[:, :, 2] > 235) & (uno_hsv[:, :, 1] > 80))
                pwr_txt = "Zasilanie USB aktywne (świecą kontrolki LED na płytce)." if glowing > 10 else "Widoczna płytka Arduino Uno R3."
                detections.append(
                    DetectionBox(
                        component_id="arduino_uno_r3",
                        label_pl=CATALOG_BY_ID["arduino_uno_r3"].name_pl,
                        confidence=0.96,
                        box_2d=_norm_box(ux, uy, uw, uh, w, h),
                        details_pl=pwr_txt,
                    )
                )

        # 3. Detect ESP32 DevKit V1 (dark matte PCB containing bright silver RF shield rectangle)
        if uno_rect is None:
            dark_pcb = ((hsv[:, :, 2] < 62) & (hsv[:, :, 1] < 85)).astype(np.uint8) * 255
            dark_pcb = cv2.morphologyEx(dark_pcb, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
            d_cnts, _ = cv2.findContours(dark_pcb, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for dc in d_cnts:
                area = cv2.contourArea(dc)
                if not (h * w * 0.025 < area < h * w * 0.45):
                    continue
                dx, dy, dw, dh = cv2.boundingRect(dc)
                asp = max(dw, dh) / max(1.0, min(dw, dh))
                if 1.35 <= asp <= 3.2:
                    sub_hsv = hsv[dy : dy + dh, dx : dx + dw]
                    silver = np.count_nonzero((sub_hsv[:, :, 1] < 40) & (sub_hsv[:, :, 2] > 145))
                    if 0.08 <= (silver / max(1.0, float(dw * dh))) <= 0.48:
                        detections.append(
                            DetectionBox(
                                component_id="esp32_devkit_v1",
                                label_pl=CATALOG_BY_ID["esp32_devkit_v1"].name_pl,
                                confidence=0.86,
                                box_2d=_norm_box(dx, dy, dw, dh, w, h),
                                details_pl="Wykryto ciemny moduł PCB z ekranem RF (logika 3.3V!).",
                            )
                        )
                        break

        # 4. Detect Components mounted on/adjacent to the breadboard (Potentiometer 10k, LEDs)
        if breadboard_rect is not None:
            bx, by, bw, bh_px = breadboard_rect
            pad_b = int(min(bw, bh_px) * 0.28)
            sx0 = max(0, bx - pad_b)
            sy0 = max(0, by - pad_b)
            sx1 = min(w, bx + bw + pad_b)
            sy1 = min(h, by + bh_px + pad_b)
            sub_gray = cv2.GaussianBlur(gray[sy0:sy1, sx0:sx1], (5, 5), 1.1)
            sub_hsv = hsv[sy0:sy1, sx0:sx1]

            # 4a. Rotary Potentiometer 10k (circular metallic body on breadboard)
            min_r = max(8, int(min(bw, bh_px) * 0.07))
            max_r = max(min_r + 10, int(min(bw, bh_px) * 0.25))
            circles = cv2.HoughCircles(
                sub_gray,
                cv2.HOUGH_GRADIENT,
                dp=1.2,
                minDist=min_r * 2,
                param1=80,
                param2=21,
                minRadius=min_r,
                maxRadius=max_r,
            )
            if circles is not None:
                for cx_f, cy_f, r_f in circles[0][:4]:
                    cx, cy, rad = int(cx_f), int(cy_f), int(r_f)
                    gx_c, gy_c = sx0 + cx, sy0 + cy
                    # Must overlap breadboard bounds
                    if not (bx - rad <= gx_c <= bx + bw + rad and by - rad <= gy_c <= by + bh_px + rad):
                        continue
                    if uno_rect and (uno_rect[0] <= gx_c <= uno_rect[0] + uno_rect[2]) and (uno_rect[1] <= gy_c <= uno_rect[1] + uno_rect[3]):
                        continue
                    c_patch = sub_hsv[max(0, cy - rad) : cy + rad, max(0, cx - rad) : cx + rad]
                    if c_patch.size == 0:
                        continue
                    # Metallic potentiometer top is darker/greier than white breadboard plastic (mean V < 155, low S)
                    if float(np.mean(c_patch[:, :, 1])) < 70 and 30 < float(np.mean(c_patch[:, :, 2])) < 165:
                        detections.append(
                            DetectionBox(
                                component_id="potentiometer_10k",
                                label_pl=CATALOG_BY_ID["potentiometer_10k"].name_pl,
                                confidence=0.91,
                                box_2d=_norm_box(gx_c - rad, gy_c - rad, rad * 2, int(rad * 2.4), w, h),
                                details_pl="Wykryto okrągły potencjometr obrotowy 10kΩ wpięty w płytkę stykową.",
                            )
                        )
                        break

            # 4b. Colored 5mm LEDs (Green / Red / Yellow domes on or right next to breadboard)
            led_specs = [
                ("led_green", (36, 88, 60, 75)),
                ("led_red", (0, 8, 120, 90)),
                ("led_yellow", (18, 34, 115, 110)),
            ]
            for led_id, (h_lo, h_hi, s_min, v_min) in led_specs:
                l_mask = (
                    (sub_hsv[:, :, 0] >= h_lo)
                    & (sub_hsv[:, :, 0] <= h_hi)
                    & (sub_hsv[:, :, 1] >= s_min)
                    & (sub_hsv[:, :, 2] >= v_min)
                ).astype(np.uint8) * 255
                l_cnts, _ = cv2.findContours(l_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                for lc in l_cnts:
                    la = cv2.contourArea(lc)
                    if not (14 <= la <= (bw * bh_px * 0.02)):
                        continue
                    lx, ly, lw_px, lh_px = cv2.boundingRect(lc)
                    asp_l = max(lw_px, lh_px) / max(1.0, min(lw_px, lh_px))
                    perim = max(1.0, cv2.arcLength(lc, True))
                    circ = 4.0 * np.pi * la / (perim * perim)
                    if asp_l <= 2.3 and circ >= 0.33:
                        gx_l, gy_l = sx0 + lx, sy0 + ly
                        if not (bx - 16 <= gx_l <= bx + bw + 16 and by - 42 <= gy_l <= by + bh_px + 16):
                            continue
                        if uno_rect and (uno_rect[0] <= gx_l <= uno_rect[0] + uno_rect[2]) and (uno_rect[1] <= gy_l <= uno_rect[1] + uno_rect[3]):
                            continue
                        detections.append(
                            DetectionBox(
                                component_id=led_id,
                                label_pl=CATALOG_BY_ID[led_id].name_pl,
                                confidence=0.87,
                                box_2d=_norm_box(gx_l - 4, gy_l - 4, lw_px + 8, lh_px + 18, w, h),
                                details_pl="Wykryto kopułkę diody LED 5mm przy płytce stykowej (wymaga rezystora 220Ω).",
                            )
                        )
                        break

        # 5. Detect Jumper Wires & classify wire colors (1 best contour per color)
        wire_colors_found: list[str] = []
        color_ranges = [
            ("żółty", (17, 36, 95, 95)),
            ("niebieski", (96, 132, 85, 65)),
            ("czerwony", (0, 9, 115, 85)),
            ("zielony", (40, 85, 85, 70)),
        ]
        for cname, (h0, h1, s0, v0) in color_ranges:
            cmask = (
                (hsv[:, :, 0] >= h0)
                & (hsv[:, :, 0] <= h1)
                & (hsv[:, :, 1] >= s0)
                & (hsv[:, :, 2] >= v0)
            ).astype(np.uint8) * 255
            if uno_rect is not None and cname == "niebieski":
                ux, uy, uw, uh = uno_rect
                cmask[uy : uy + uh, ux : ux + uw] = 0
            w_cnts, _ = cv2.findContours(cmask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            best_wire_rect: tuple[int, int, int, int] | None = None
            best_wire_span = 0
            for wc in w_cnts:
                wa = cv2.contourArea(wc)
                if wa < 80:
                    continue
                perim = cv2.arcLength(wc, True)
                thinness = (perim * perim) / max(1.0, wa)
                if thinness > 50.0:
                    wx, wy, ww, wh = cv2.boundingRect(wc)
                    span = ww + wh
                    if span > 45 and span > best_wire_span:
                        best_wire_span = span
                        best_wire_rect = (wx, wy, ww, wh)
            if best_wire_rect is not None:
                wire_colors_found.append(cname)
                wx, wy, ww, wh = best_wire_rect
                detections.append(
                    DetectionBox(
                        component_id="jumper_wires_mm",
                        label_pl=f"Przewód połączeniowy ({cname})",
                        confidence=0.86,
                        box_2d=_norm_box(wx, wy, ww, wh, w, h),
                        details_pl=f"Przewód M-M ({cname}) łączący sekcje układu.",
                    )
                )

        # Fallback: if image is a close-up of a single component (no breadboard & no Uno), run classifier!
        if not detections:
            ranked, box = self.classify_component(bgr, top_k=1)
            top_id, top_conf = ranked[0]
            detections.append(
                DetectionBox(
                    component_id=top_id,
                    label_pl=CATALOG_BY_ID[top_id].name_pl,
                    confidence=top_conf,
                    box_2d=box,
                    details_pl="Rozpoznano pojedynczy element w kadrze (lokalny model ML).",
                )
            )

        summary_parts = [f"- **{d.label_pl}** ({int(d.confidence * 100)}%): {d.details_pl}" for d in detections]
        if wire_colors_found:
            summary_parts.append(f"- Wykryte kolory przewodów: **{', '.join(wire_colors_found)}**.")

        return {
            "detections": [d.to_dict() for d in detections],
            "wire_colors": wire_colors_found,
            "summary_pl": "\n".join(summary_parts),
        }


VISION_ENGINE = LocalKitVisionEngine()
