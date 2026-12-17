"""Extract real component photos from the RFID UNO Kit sheet & pretrain local ML classifier.

1. Perspective-warps the 8x5 RFID UNO Kit poster into an orthogonal grid and crops
   each component thumbnail into `static/assets/components/<id>.png`.
2. Renders clean vector-style hardware thumbnails for `esp32_devkit_v1` and `flame_sensor`
   (which are outside the 8x5 UNO poster).
3. Copies the user's real desk/breadboard/Arduino photographs into `static/assets/samples/`.
4. Generates augmented training samples (rotation, scale, illumination, desk backgrounds)
   and trains `analyzer/models/kit_classifier.pkl` (RandomForest + L2 prototypes).
"""

from __future__ import annotations

import pickle
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from sklearn.ensemble import RandomForestClassifier

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from analyzer.catalog import COMPONENTS  # noqa: E402
from analyzer.vision_local import CLASSIFIER_PATH, MODELS_DIR, extract_visual_features  # noqa: E402

COMP_ASSETS_DIR = ROOT / "static" / "assets" / "components"
SAMPLES_DIR = ROOT / "static" / "assets" / "samples"


def _draw_esp32_card() -> np.ndarray:
    img = np.full((240, 240, 3), 242, dtype=np.uint8)
    # Matte black ESP32 PCB
    cv2.rectangle(img, (58, 22), (182, 218), (34, 34, 38), -1)
    cv2.rectangle(img, (58, 22), (182, 218), (65, 65, 72), 2)
    # Gold pin pads along left and right edges
    for r in range(15):
        y = 42 + r * 11
        cv2.circle(img, (65, y), 3, (70, 190, 235), -1)
        cv2.circle(img, (175, y), 3, (70, 190, 235), -1)
    # PCB antenna meander at top
    cv2.rectangle(img, (76, 26), (164, 52), (24, 24, 26), -1)
    for x in range(82, 158, 12):
        cv2.line(img, (x, 30), (x, 46), (80, 185, 225), 2)
    # Silver ESP-WROOM-32 RF shield can
    cv2.rectangle(img, (76, 54), (164, 126), (196, 200, 204), -1)
    cv2.rectangle(img, (76, 54), (164, 126), (140, 145, 150), 2)
    cv2.putText(img, "ESP32", (91, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (60, 65, 70), 2, cv2.LINE_AA)
    # Micro-USB / USB-C port at bottom + EN/BOOT buttons
    cv2.rectangle(img, (102, 198), (138, 222), (185, 190, 195), -1)
    cv2.rectangle(img, (74, 194), (88, 208), (210, 210, 215), -1)
    cv2.rectangle(img, (152, 194), (166, 208), (210, 210, 215), -1)
    return img


def _draw_flame_sensor_card() -> np.ndarray:
    img = np.full((240, 240, 3), 242, dtype=np.uint8)
    # Long metal leads
    cv2.line(img, (112, 115), (86, 205), (155, 160, 165), 3, cv2.LINE_AA)
    cv2.line(img, (128, 115), (108, 195), (155, 160, 165), 3, cv2.LINE_AA)
    # Dark IR 5mm photodiode epoxy dome (deep purple-black)
    cv2.circle(img, (132, 82), 24, (36, 18, 38), -1, cv2.LINE_AA)
    cv2.ellipse(img, (126, 98), (24, 14), -25, 0, 360, (32, 15, 34), -1, cv2.LINE_AA)
    # Specular glossy highlight
    cv2.circle(img, (124, 73), 6, (125, 95, 130), -1, cv2.LINE_AA)
    return img


def extract_poster_crops(poster_path: Path) -> None:
    COMP_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    img = cv2.imread(str(poster_path))
    if img is None:
        raise FileNotFoundError(f"Brak pliku plakatu zestawu: {poster_path}")

    # Perspective warp white 8x5 inner table to exact 1000 x 1600 (each cell = 200 x 200)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    white_u8 = (((hsv[:, :, 1] < 75) & (hsv[:, :, 2] > 130)).astype(np.uint8)) * 255
    cnts, _ = cv2.findContours(white_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cnts, key=cv2.contourArea)
    pts = c.reshape(-1, 2).astype(np.float32)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).reshape(-1)
    src = np.array(
        [pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]],
        dtype=np.float32,
    )
    dst = np.array([[0, 0], [1000, 0], [1000, 1600], [0, 1600]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(img, M, (1000, 1600))

    cell_w, cell_h = 200, 200
    for comp in COMPONENTS:
        out_file = COMP_ASSETS_DIR / f"{comp.id}.png"
        if comp.poster_cell is not None:
            r, col = comp.poster_cell
            y0 = r * cell_h + 10
            # Trim bottom 24% of cell so printed English caption doesn't pollute visual features
            y1 = r * cell_h + int(cell_h * 0.74)
            x0 = col * cell_w + 12
            x1 = (col + 1) * cell_w - 12
            if comp.id == "stepper_28byj48":
                # Upper/right motor portion of shared cell (1,1)
                crop = warped[y0:y1, x0:x1]
            elif comp.id == "driver_uln2003":
                # Driver PCB focus in shared cell (1,1)
                crop = warped[y0 + 18 : y1, x0 : x0 + int((x1 - x0) * 0.68)]
            else:
                crop = warped[y0:y1, x0:x1]

            # Pad cleanly onto 240x240 neutral card
            ch, cw = crop.shape[:2]
            scale = min(216.0 / cw, 216.0 / ch)
            nw, nh = int(cw * scale), int(ch * scale)
            resized = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_CUBIC)
            border_med = np.median(
                np.concatenate([resized[0, :, :], resized[-1, :, :], resized[:, 0, :], resized[:, -1, :]], axis=0),
                axis=0,
            ).astype(np.uint8)
            canvas = np.full((240, 240, 3), border_med, dtype=np.uint8)
            oy = (240 - nh) // 2
            ox = (240 - nw) // 2
            canvas[oy : oy + nh, ox : ox + nw] = resized
            cv2.imwrite(str(out_file), canvas)
        elif comp.id == "esp32_devkit_v1":
            cv2.imwrite(str(out_file), _draw_esp32_card())
        elif comp.id == "flame_sensor":
            cv2.imwrite(str(out_file), _draw_flame_sensor_card())


def augment_image(img: np.ndarray, rng: np.random.Generator) -> list[np.ndarray]:
    """Create realistic lighting, rotation, zoom, and background variations for ML training."""
    variants = [img]
    h, w = img.shape[:2]
    for angle in (-22, -10, 10, 22, 90, 180):
        rot_m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, float(rng.uniform(0.86, 1.12)))
        border = tuple(int(v) for v in img[2, 2])
        warped = cv2.warpAffine(img, rot_m, (w, h), borderValue=border)
        variants.append(warped)

    # Lighting, warm wood-desk tint, cool webcam tint, slight blur
    for alpha, beta in ((1.18, 14), (0.82, -16), (1.05, -8), (0.92, 18)):
        lit = cv2.convertScaleAbs(img, alpha=alpha, beta=beta)
        variants.append(lit)
        variants.append(cv2.flip(lit, 1))

    # Warm wooden desk tint + dark mat background synthesis on foreground pixels
    corners = img[:10, :10].reshape(-1, 3)
    bg = np.median(corners, axis=0)
    fg_mask = np.linalg.norm(img.astype(np.float32) - bg, axis=2) > 24.0
    for synth_bg in ((110, 155, 195), (48, 48, 52), (235, 238, 240)):
        comp_img = np.full_like(img, synth_bg)
        comp_img[fg_mask] = img[fg_mask]
        variants.append(comp_img)
        rot_m = cv2.getRotationMatrix2D((w / 2, h / 2), float(rng.uniform(-18, 18)), float(rng.uniform(0.88, 1.08)))
        variants.append(cv2.warpAffine(comp_img, rot_m, (w, h), borderValue=synth_bg))

    return variants


def train_initial_classifier() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    X_rows: list[np.ndarray] = []
    y_rows: list[str] = []
    prototypes: dict[str, np.ndarray] = {}

    for comp in COMPONENTS:
        img_path = COMP_ASSETS_DIR / f"{comp.id}.png"
        bgr = cv2.imread(str(img_path))
        if bgr is None:
            continue
        comp_feats: list[np.ndarray] = []
        for var in augment_image(bgr, rng):
            feat = extract_visual_features(var)
            X_rows.append(feat)
            y_rows.append(comp.id)
            comp_feats.append(feat)
        proto = np.mean(np.stack(comp_feats, axis=0), axis=0)
        prototypes[comp.id] = (proto / (np.linalg.norm(proto) + 1e-8)).astype(np.float32)

    X = np.stack(X_rows, axis=0)
    y = np.array(y_rows)
    clf = RandomForestClassifier(
        n_estimators=220,
        max_depth=22,
        random_state=42,
        n_jobs=-1,
    )
    clf.fit(X, y)

    payload = {
        "clf": clf,
        "classes": list(clf.classes_),
        "prototypes": prototypes,
    }
    with open(CLASSIFIER_PATH, "wb") as f:
        pickle.dump(payload, f)
    print(f"Wytrenowano lokalny model ML: {len(clf.classes_)} klas, {len(X)} próbek -> {CLASSIFIER_PATH}")


def copy_sample_scenes(upload_dir: Path) -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    mapping = {
        "GEM_PHOTO_3DDB7776-AF1D-4F0F-B263-865B01AA81DA_L0_001_recent_photo_500495B0-C640-4F6B-89A0-6AF8C54AA151.jpg": "scene_potentiometer_uno.jpg",
        "da9f4b1a-a3f3-4d73-ab6d-20b6f7c0a955.jfif": "scene_breadboard_830.jpg",
        "9d68a6d7-5ee7-48fe-9dd0-96420776b667.jfif": "scene_uno_smd.jpg",
        "b74ee493-0678-4348-b1c5-ce36ebee5b89.jpg": "kit_poster_rfid_uno.jpg",
    }
    for src_name, dst_name in mapping.items():
        src_p = upload_dir / src_name
        if src_p.exists():
            shutil.copy2(src_p, SAMPLES_DIR / dst_name)


if __name__ == "__main__":
    upload_folder = Path("/home/antigravity/upload/f21064c3-f940-4809-a6c0-fd02aaffbcec")
    poster = upload_folder / "b74ee493-0678-4348-b1c5-ce36ebee5b89.jpg"
    extract_poster_crops(poster)
    copy_sample_scenes(upload_folder)
    train_initial_classifier()
