# Analizer Płytki Stykowej AI (Kamera 1080p 60 FPS + Arduino Uno R3 & ESP32)

Wizyjny asystent i analizer układów elektronicznych na płytce stykowej **830 pól (MB-102)** z pełną bazą wiedzy dla całego zestawu **RFID UNO Learning Kit** oraz płytek **Arduino Uno R3** i **ESP32 DevKit V1**.

## Najważniejsze funkcje

1. **Tryb „Pokaż element do kamery” (`[Spacja]`)**
   - Pokaż do kamerki internetowej (1080p 60 FPS) dowolny element z zestawu (diodę, czujnik DHT11, LM35DZ, czytnik RFID RC522, serwo SG90, silnik krokowy 28BYJ-48, ULN2003, wyświetlacz LCD1602, 74HC595, przekaźnik, Arduino Uno lub ESP32).
   - AI rozpoznaje element, **mówi po polsku** co widzi (*„O, spoko — to jest…”*), otwiera kartę katalogową z tabelą wyprowadzeń, napięciem pracy i ostrzeżeniami (np. obowiązkowe `3.3V` dla RC522 i logiki ESP32) oraz pyta, co chcesz z nim zbudować.

2. **Krok-po-kroku: Jak podłączyć na płytce stykowej 830 + Walidator DRC**
   - Napisz lub powiedz przez mikrofon, co chcesz zrobić (np. *„Chcę regulować jasność zielonej diody potencjometrem 10k”* lub *„Zrób zamek na kartę RFID otwierający serwo SG90 na ESP32”*).
   - System generuje instrukcję połączeń ze współrzędnymi konkretnych otworów płytki 830 (`a1..e63`, `f1..j63`, szyny `BP+`/`BP-`), weryfikuje obwód **walidatorem elektrycznym Union-Find DRC** (wykrywa zwarcia `5V-GND`, wpięcie dwóch nóżek w tę samą piątkę stykową, brak rezystora `220Ω` przy diodzie LED i przepięcie `5V` na `RC522`/`ESP32`), rysuje **interaktywny schemat SVG** oraz generuje gotowy kod **`.ino`**.

3. **Analiza całej płytki stykowej na żywo + Sonda USB Serial**
   - Wykrywa na obrazie z kamery płytkę stykową 830, Arduino Uno R3 / ESP32, potencjometry, diody LED oraz kolorowe przewody połączeniowe.
   - Po wgraniu szkicu `firmware/breadboard_probe/breadboard_probe.ino` na Arduino Uno lub ESP32 przesyła przez USB na żywo napięcia na wejściach analogowych (`A0..A5` / `GPIO32..39`), stany cyfrowe i adresy urządzeń na magistrali `I2C`.

4. **Hybrydowa architektura AI i Machine Learningu (działa od razu offline!)**
   - **Warstwa 1 (Domyślna, 100% Offline, 0 kluczy API):** Lokalny potok **OpenCV + wytrenowany klasyfikator RandomForest / Nearest-Prototype (`scikit-learn`)** na wyekstrahowanych zdjęciach elementów zestawu + możliwość **douczania modelu na żywo własną kamerą 1 kliknięciem (`Dodaj próbkę z kadru`)**.
   - **Warstwa 2 (Lokalny model VLM — Ollama):** Automatyczna współpraca z lokalnymi modelami wizyjnymi w Ollama (`qwen3-vl:4b`, `qwen3-vl:8b`, `gemma3:4b`, `llava`) na `http://127.0.0.1:11434`.
   - **Warstwa 3 (Chmurowe VLM — opcjonalnie):** Obsługa **Google Gemini Flash Vision** (`GEMINI_API_KEY`) oraz **OpenAI GPT-4o** (`OPENAI_API_KEY`).
   - **Trening detektora YOLO 60 FPS (opcjonalnie):** Skrypt `scripts/train_yolo.py` z gotową definicją wszystkich klas zestawu do treningu własnego modelu `YOLO11`/`YOLOv8`.

---

## Szybkie uruchomienie na Twoim komputerze

```bash
pip install -r requirements.txt
python run.py
```

Następnie otwórz w przeglądarce (Chrome / Edge z dostępem do kamery USB 1080p60 i głosu PL):

```text
http://127.0.0.1:8000
```

### (Opcjonalnie) Uruchomienie z lokalnym modelem wizyjnym AI w Ollama

```bash
ollama pull qwen3-vl:4b
python run.py
```
Aplikacja automatycznie wykryje działającą lokalnie Ollamę (możesz też przełączyć silnik w górnym pasku **Silnik AI**).

### Testy automatyczne

```bash
pytest -q
```

## Jak działa rozpoznawanie (CLIP) i jak je poprawiać

1. Kadr z kamery → model **CLIP** (ViT-B/32) zamienia go na wektor 512 liczb.
2. Wynik łączymy z trzech źródeł: **głowica LogisticRegression** (wytrenowana na ok. 4,5 tys. zdjęć z internetu + miniaturach zestawu z augmentacją), **zero-shot** (podobieństwo do opisów tekstowych) oraz **Twoje własne zdjęcia** z przycisku „Naucz” (najwyższy priorytet).
3. Gdy pewność < 45%, asystent mówi, że nie jest pewien i podaje dwie najbardziej prawdopodobne opcje.
4. Pierwsze uruchomienie pobiera model CLIP (~600 MB) z Hugging Face. Bez `torch` aplikacja używa starego klasyfikatora OpenCV.

Powiększanie bazy i ponowny trening:
```bash
python scripts/download_dataset.py --per-class 150   # Wikimedia Commons + Openverse (licencje w data/web_images/manifest.jsonl)
python scripts/train_clip.py                         # czyści błędne etykiety, wypisuje dokładność na zdjęciach testowych
```
Wyniki treningu (zdjęcia testowe, niewidziane przez model): top-1 76%, top-3 94% (stary klasyfikator: 3%).
Klasy z małą liczbą zdjęć w sieci (joystick, 74HC595, przekaźnik, DHT11) najlepiej poprawić przyciskiem „Naucz” własnymi zdjęciami.
