"""1-command launcher for the Breadboard & Arduino/ESP32 AI Vision Analyzer."""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Uruchom Analizer Płytki Stykowej AI (1080p60 + Arduino/ESP32)")
    parser.add_argument("--host", default="127.0.0.1", help="Adres nasłuchiwania (domyślnie 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port HTTP (domyślnie 8000)")
    parser.add_argument("--reload", action="store_true", help="Tryb automatycznego przeładowania dla deweloperów")
    args = parser.parse_args()

    comp_dir = Path(__file__).resolve().parent / "static" / "assets" / "components"
    if not comp_dir.exists() or not any(comp_dir.glob("*.png")):
        print("Brak wyekstrahowanych grafik zestawu — uruchamiam inicjalizację modelu ML...")
        from scripts.extract_kit_assets import train_initial_classifier

        train_initial_classifier()

    print(f"\n  Analizer Płytki Stykowej AI uruchomiony pod adresem: http://{args.host}:{args.port}\n")
    uvicorn.run("analyzer.app:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
