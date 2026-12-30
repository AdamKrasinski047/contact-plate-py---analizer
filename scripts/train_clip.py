#!/usr/bin/env python3
"""Trenuje głowicę CLIP na zdjęciach z `data/web_images/` + miniaturach zestawu (z augmentacją).

Kroki: osadzenia CLIP → czyszczenie błędnych etykiet (cross-val) → podział train/test → LogisticRegression
→ raport dokładności (porównanie ze starym klasyfikatorem OpenCV) → zapis `analyzer/models/clip_head.npz`.
"""

from __future__ import annotations

import argparse
import pickle
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict, train_test_split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analyzer import clip_engine as ce  # noqa: E402
from analyzer.catalog import COMPONENTS  # noqa: E402

WEB = ROOT / "data" / "web_images"
THUMBS = ROOT / "static" / "assets" / "components"
CACHE = ROOT / "data" / "embeddings_cache.npz"
IDS = [c.id for c in COMPONENTS]
# Rezystory uczymy jako jedną klasę
TRAIN_LABEL = {"resistor_1k": "resistor_220r", "resistor_10k": "resistor_220r"}


def augment(im: Image.Image, rng: random.Random) -> Image.Image:
    """Symulacja warunków kamery: kadr, obrót, światło, rozmycie, tło."""
    im = im.convert("RGB")
    w, h = im.size
    s = rng.uniform(0.7, 1.0)
    cw, ch = int(w * s), int(h * s)
    x0, y0 = rng.randint(0, w - cw), rng.randint(0, h - ch)
    im = im.crop((x0, y0, x0 + cw, y0 + ch))
    if rng.random() < 0.5:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    im = im.rotate(rng.uniform(-25, 25), expand=True, fillcolor=tuple(rng.randint(60, 230) for _ in range(3)))
    im = ImageEnhance.Brightness(im).enhance(rng.uniform(0.6, 1.4))
    im = ImageEnhance.Contrast(im).enhance(rng.uniform(0.7, 1.3))
    im = ImageEnhance.Color(im).enhance(rng.uniform(0.7, 1.2))
    if rng.random() < 0.4:
        im = im.filter(ImageFilter.GaussianBlur(rng.uniform(0.5, 2.0)))
    return im


def embed_all(engine: ce.ClipEngine, paths: list[Path], augs: int, rng: random.Random, batch: int = 32):
    out, owners = [], []
    imgs, own = [], []

    def flush():
        nonlocal imgs, own
        if imgs:
            out.append(engine.embed_pil(imgs))
            owners.extend(own)
            imgs, own = [], []

    for i, (p, label) in enumerate(paths):
        try:
            im = Image.open(p).convert("RGB")
            im.thumbnail((640, 640))
        except Exception:
            continue
        imgs.append(im); own.append((label, str(p)))
        for _ in range(augs):
            imgs.append(augment(im, rng)); own.append((label, str(p) + "#aug"))
        if len(imgs) >= batch:
            flush()
        if i % 200 == 0:
            print(f"  osadzono {i}/{len(paths)}", flush=True)
    flush()
    return np.concatenate(out, axis=0), owners


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--thumb-augs", type=int, default=24, help="liczba augmentacji miniatury zestawu")
    ap.add_argument("--web-augs", type=int, default=1)
    ap.add_argument("--no-clean", action="store_true")
    args = ap.parse_args()
    rng = random.Random(7)

    ce.HEAD_PATH.parent.mkdir(parents=True, exist_ok=True)
    engine = ce.ClipEngine()
    engine.head = {"model_name": ce.CLIP_MODEL_NAME}  # żeby _ensure_model załadował model
    import torch
    from transformers import CLIPModel, CLIPProcessor

    engine._model = CLIPModel.from_pretrained(ce.CLIP_MODEL_NAME).eval()
    engine._processor = CLIPProcessor.from_pretrained(ce.CLIP_MODEL_NAME)
    engine._torch, engine.available = torch, True
    torch.set_num_threads(4)

    # --- dane ---
    web_paths = [(p, TRAIN_LABEL.get(cid, cid)) for cid in IDS if (WEB / cid).exists() for p in sorted((WEB / cid).glob("*.jpg"))]
    thumb_paths = [(THUMBS / f"{cid}.png", TRAIN_LABEL.get(cid, cid)) for cid in IDS if (THUMBS / f"{cid}.png").exists()]
    print(f"zdjęcia z internetu: {len(web_paths)}, miniatury zestawu: {len(thumb_paths)}")

    Xw, ow = embed_all(engine, web_paths, args.web_augs, rng)
    Xt, ot = embed_all(engine, thumb_paths, args.thumb_augs, rng)
    yw = np.array([l for l, _ in ow]); yt = np.array([l for l, _ in ot])
    srcw = np.array([s for _, s in ow])

    # --- tekst (zero-shot) ---
    classes = sorted(set(TRAIN_LABEL.get(i, i) for i in IDS))
    with torch.no_grad():
        tok = engine._processor(text=[ce.TEXT_PROMPTS[c] for c in classes], return_tensors="pt", padding=True)
        T = engine._model.get_text_features(**tok)
        if not isinstance(T, torch.Tensor):
            T = T.pooler_output
        T = (T / T.norm(dim=-1, keepdim=True)).numpy().astype(np.float32)

    # --- czyszczenie etykiet w danych z internetu ---
    keep = np.ones(len(yw), dtype=bool)
    if not args.no_clean and len(yw):
        base_X = np.concatenate([Xw, Xt]); base_y = np.concatenate([yw, yt])
        clf0 = LogisticRegression(C=10, max_iter=400, class_weight="balanced")
        oof = cross_val_predict(clf0, base_X, base_y, cv=4, method="predict_proba")
        cls0 = sorted(set(base_y))
        idx = np.array([cls0.index(l) for l in yw])
        p_own = oof[: len(yw)][np.arange(len(yw)), idx]
        # zero-shot jako drugi głos: obraz zgodny z opisem klasy też zostaje
        zs = np.exp(100 * (Xw @ T.T)); zs /= zs.sum(1, keepdims=True)
        zs_own = zs[np.arange(len(yw)), [classes.index(l) for l in yw]]
        keep = (p_own > 0.12) | (zs_own > 0.35)
        print(f"czyszczenie: odrzucono {int((~keep).sum())} z {len(yw)} podejrzanych zdjęć")
        for c in classes:
            n = int((yw == c).sum()); k = int(((yw == c) & keep).sum())
            if n:
                print(f"   {c:20s} {k}/{n}")

    Xw, yw, srcw = Xw[keep], yw[keep], srcw[keep]

    # --- podział po zdjęciach (nie po augmentacjach!) ---
    base_srcs = np.array([s.split("#")[0] for s in srcw])
    uniq = sorted(set(base_srcs))
    tr_src, te_src = train_test_split(uniq, test_size=0.2, random_state=3)
    te_mask = np.isin(base_srcs, te_src) & ~np.char.endswith(srcw.astype(str), "#aug")
    tr_mask = np.isin(base_srcs, tr_src)
    X_train = np.concatenate([Xw[tr_mask], Xt]); y_train = np.concatenate([yw[tr_mask], yt])
    X_test, y_test = Xw[te_mask], yw[te_mask]

    clf = LogisticRegression(C=20, max_iter=1000, class_weight="balanced")
    clf.fit(X_train, y_train)
    if len(y_test):
        acc = (clf.predict(X_test) == y_test).mean()
        zs_pred = np.array(classes)[np.argmax(X_test @ T.T, axis=1)]
        zs_acc = (zs_pred == y_test).mean()
        probs = clf.predict_proba(X_test)
        top3 = np.mean([y in np.array(clf.classes_)[np.argsort(-p)[:3]] for y, p in zip(y_test, probs)])
        print(f"\n=== TEST (zdjęcia z internetu, niewidziane): n={len(y_test)} ===")
        print(f"CLIP + głowica: top-1 {acc:.1%}, top-3 {top3:.1%}")
        print(f"CLIP zero-shot (sam tekst): top-1 {zs_acc:.1%}")
        # stary klasyfikator
        try:
            import cv2
            from analyzer.vision_local import extract_visual_features
            old = pickle.load(open(ce.MODELS_DIR / "kit_classifier.pkl", "rb"))
            test_files = [s for s in srcw[te_mask]]
            oldX = np.stack([extract_visual_features(cv2.imread(f)) for f in test_files])
            old_pred = old["clf"].predict(oldX)
            old_pred = np.array([TRAIN_LABEL.get(c, c) for c in old_pred])
            print(f"stary klasyfikator OpenCV+RF: top-1 {(old_pred == y_test).mean():.1%}")
        except Exception as exc:
            print("(stary klasyfikator pominięty:", exc, ")")

    # --- finalny model na wszystkich danych ---
    clf_final = LogisticRegression(C=20, max_iter=1500, class_weight="balanced")
    clf_final.fit(np.concatenate([Xw, Xt]), np.concatenate([yw, yt]))
    order = [list(clf_final.classes_).index(c) for c in classes]
    W, b = clf_final.coef_[order], clf_final.intercept_[order]
    np.savez(ce.HEAD_PATH, classes=np.array(classes, dtype=object), W=W, b=b, text=T, model_name=ce.CLIP_MODEL_NAME)
    print(f"\nzapisano {ce.HEAD_PATH} (klasy: {len(classes)}, próbek: {len(yw) + len(yt)})")


if __name__ == "__main__":
    main()
