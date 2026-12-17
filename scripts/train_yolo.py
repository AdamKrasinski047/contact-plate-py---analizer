"""Optional Ultralytics YOLOv8 / YOLO11 Custom Object Detector Training Script.

If you collect bounding-box annotations of your desk setup (e.g. via Roboflow,
CVAT, or Label Studio in YOLO format) for the 35 RFID UNO Kit + ESP32 classes,
run this script on your PC/GPU to fine-tune a real-time 60 FPS YOLO detector:

    pip install ultralytics
    python scripts/train_yolo.py --data dataset/data.yaml --epochs 80 --imgsz 640
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from analyzer.catalog import COMPONENTS  # noqa: E402


def write_template_yaml(target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    names_lines = "\n".join(f"  {idx}: {c.id}" for idx, c in enumerate(COMPONENTS))
    content = (
        "# Szablon konfiguracji zbioru danych YOLO dla Zestawu RFID UNO + ESP32\n"
        "path: ./dataset\n"
        "train: images/train\n"
        "val: images/val\n\n"
        "names:\n"
        f"{names_lines}\n"
    )
    target.write_text(content, encoding="utf-8")
    print(f"Zapisano szablon klas YOLO ({len(COMPONENTS)} elementów) do: {target}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Trening detektora YOLO dla elementów płytki stykowej")
    parser.add_argument("--data", type=str, default="dataset/data.yaml", help="Ścieżka do pliku data.yaml")
    parser.add_argument("--model", type=str, default="yolo11n.pt", help="Bazowy model Ultralytics (np. yolo11n.pt / yolov8s.pt)")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--init-yaml", action="store_true", help="Wygeneruj gotowy plik dataset/data.yaml z listą 35 elementów zestawu")
    args = parser.parse_args()

    data_path = Path(args.data)
    if args.init_yaml or not data_path.exists():
        write_template_yaml(data_path)
        if args.init_yaml:
            return

    try:
        from ultralytics import YOLO
    except ImportError:
        print("Zainstaluj pakiet ultralytics: pip install ultralytics")
        sys.exit(1)

    detector = YOLO(args.model)
    detector.train(
        data=str(data_path),
        epochs=args.epochs,
        imgsz=args.imgsz,
        project=str(ROOT / "analyzer" / "models" / "yolo_runs"),
        name="contact_plate_detector",
    )


if __name__ == "__main__":
    main()
