"""Complete knowledge base for the RFID UNO Learning Kit + Arduino Uno R3 & ESP32.

Covers every component in the user's kit list and reference poster, including:
- Polish & English names and search aliases
- Physical/visual features for camera & multimodal AI identification
- Pinouts and electrical specifications (voltage, logic levels, required resistors)
- Safety warnings for both 5V (Arduino Uno R3) and 3.3V (ESP32) systems
- Ready-to-try project suggestions
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class PinSpec:
    name: str
    role: str  # power | gnd | digital | analog | pwm | spi | i2c | passive | mechanical
    description_pl: str


@dataclass(frozen=True)
class ComponentSpec:
    id: str
    name_pl: str
    name_en: str
    category: str  # mcu | breadboard | led | sensor | display | actuator | ic | input | power | wire | accessory
    aliases: tuple[str, ...]
    summary_pl: str
    visual_cues_pl: str
    voltage: str
    esp32_compatible: str
    pins: tuple[PinSpec, ...]
    warnings_pl: tuple[str, ...] = field(default_factory=tuple)
    project_ideas_pl: tuple[str, ...] = field(default_factory=tuple)
    poster_cell: tuple[int, int] | None = None  # (row 0..7, col 0..4) in RFID UNO Kit poster
    dominant_hsv_hint: str = "neutral"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["image_url"] = f"/static/assets/components/{self.id}.png"
        return data


COMPONENTS: tuple[ComponentSpec, ...] = (
    # --- MICROCONTROLLERS & BREADBOARD ---
    ComponentSpec(
        id="arduino_uno_r3",
        name_pl="Mikrokontroler Uno R3 (ATmega328P DIP / CH340G SMD)",
        name_en="Arduino Uno R3 Microcontroller Board",
        category="mcu",
        aliases=("uno", "arduino", "arduino uno", "uno r3", "atmega328p", "ch340g", "mikrokontroler"),
        summary_pl=(
            "Klasyczna płytka rozwojowa z mikrokontrolerem ATmega328P (logika 5V, 16 MHz). "
            "Posiada 14 pinów cyfrowych (D0–D13, w tym 6 PWM: ~3, ~5, ~6, ~9, ~10, ~11) oraz 6 wejść analogowych (A0–A5)."
        ),
        visual_cues_pl=(
            "Niebieskie PCB z dużym srebrnym gniazdem USB-B, czarnym gniazdem zasilania DC 7-12V, "
            "czerwonym przyciskiem RESET w rogu i czarnymi listwami żeńskimi po bokach. Wersja DIP ma długi czarny układ scalony w podstawce, a SMD mały kwadratowy chip."
        ),
        voltage="5V logika (zasilanie USB 5V lub gniazdo DC 7–12V; wyjście 3.3V max 50mA)",
        esp32_compatible="To główna płytka sterująca 5V (alternatywa dla ESP32).",
        pins=(
            PinSpec("5V", "power", "Wyjście zasilania 5V dla szyny zasilającej płytki stykowej"),
            PinSpec("3.3V", "power", "Wyjście 3.3V (obowiązkowe m.in. dla czytnika RFID RC522!)"),
            PinSpec("GND", "gnd", "Masa układu (3 piny GND — połącz z niebieską szyną '-' płytki)"),
            PinSpec("D0..D13", "digital", "Piny cyfrowe WE/WY (D0/D1 to UART USB, PWM na D3, D5, D6, D9, D10, D11)"),
            PinSpec("A0..A5", "analog", "Wejścia przetwornika ADC 10-bit (0–1023 odpowiada 0–5V; A4=SDA, A5=SCL)"),
        ),
        warnings_pl=(
            "Maksymalny bezpieczny prąd jednego pinu cyfrowego to 20 mA (absolutne maksimum 40 mA).",
            "Nie łącz pinu 5V bezpośrednio z GND — spowoduje to zwarcie i wyłączenie portu USB.",
            "Nie podłączaj silników ani cewek przekaźnika bezpośrednio do pinów cyfrowych bez drivera/tranzystora.",
        ),
        project_ideas_pl=(
            "Stacja pogodowa z DHT11 i ekranem LCD1602",
            "Zamek szyfrowy RFID RC522 z serwem SG90",
            "Regulator jasności diody LED potencjometrem 10k",
        ),
        poster_cell=(0, 0),
        dominant_hsv_hint="blue_pcb",
    ),
    ComponentSpec(
        id="esp32_devkit_v1",
        name_pl="Płytka rozwojowa ESP32 DevKit V1 (Wi-Fi + Bluetooth)",
        name_en="ESP32 DevKit V1 (ESP-WROOM-32)",
        category="mcu",
        aliases=("esp32", "esp 32", "esp-wroom-32", "devkit", "nodemcu esp32"),
        summary_pl=(
            "Dwurdzeniowy mikrokontroler 32-bit (240 MHz) z Wi-Fi i Bluetooth BLE. "
            "Działa na logice 3.3V! Można go wpiąć bezpośrednio w płytkę stykową 830 (zostawia po 1 rzędzie wolnych otworów z boku lub łączymy kablami M-Ż)."
        ),
        visual_cues_pl=(
            "Ciemnoczarne prostokątne PCB ze srebrną metalową puszką ekranującą moduł ESP-WROOM-32 z anteną PCB na jednym końcu "
            "oraz gniazdem micro-USB / USB-C i dwoma małymi przyciskami EN i BOOT na drugim końcu."
        ),
        voltage="Logika 3.3V! (zasilanie 5V z USB na pinie VIN/5V, piny GPIO tolerują TYLKO max 3.3V)",
        esp32_compatible="Natywna płytka 3.3V — pamiętaj o dzielniku napięcia przy czujnikach zwracających 5V.",
        pins=(
            PinSpec("3V3", "power", "Zasilanie 3.3V dla czujników i szyny '+' na płytce stykowej"),
            PinSpec("VIN / 5V", "power", "Napięcie 5V z USB (przydatne dla serwa SG90 lub podświetlenia LCD)"),
            PinSpec("GND", "gnd", "Masa układu (wspólna z płytką stykową)"),
            PinSpec("GPIO 4,5,16..23,25..27,32,33", "digital", "Piny cyfrowe / PWM (I2C: SDA=21, SCL=22; SPI: SS=5, SCK=18, MISO=19, MOSI=23)"),
            PinSpec("GPIO 32..39 (ADC1)", "analog", "Wejścia analogowe 12-bit (0–4095 = 0–3.3V; piny 34, 35, 36, 39 są TYLKO wejściowe!)"),
        ),
        warnings_pl=(
            "UWAGA: Piny GPIO ESP32 NIE są odporne na 5V! Podanie 5V z czujnika bezpośrednio na GPIO może uszkodzić układ.",
            "Piny GPIO 34, 35, 36 (VP) i 39 (VN) działają wyłącznie jako WEJŚCIA (brak pull-up i trybu OUTPUT).",
            "Podczas korzystania z Wi-Fi używaj kanałów ADC1 (GPIO 32–39), ponieważ ADC2 jest blokowane przez stos Wi-Fi.",
        ),
        project_ideas_pl=(
            "Bezprzewodowy termometr Wi-Fi z DHT11 wysyłający dane na stronę WWW",
            "Zdalne sterowanie serwem SG90 lub przekaźnikiem przez telefon",
            "Czytnik kart RFID RC522 (oba działają natywnie na 3.3V!)",
        ),
        poster_cell=None,
        dominant_hsv_hint="black_metal",
    ),
    ComponentSpec(
        id="breadboard_830",
        name_pl="Płytka stykowa 830 pól (MB-102)",
        name_en="830 Tie-Points Solderless Breadboard",
        category="breadboard",
        aliases=("płytka stykowa", "plytka stykowa", "stykówka", "breadboard", "830", "mb-102", "płutka stykowa"),
        summary_pl=(
            "Płytka prototypowa 830 otworów pozwalająca budować układy bez lutowania. "
            "Posiada 63 kolumny robocze podzielone rowkiem środkowym (otwory a–e są połączone ze sobą w jednym numerze 1..63, "
            "oraz f–j są połączone ze sobą) i 4 podłużne szyny zasilające (+ czerwona i - niebieska po obu stronach)."
        ),
        visual_cues_pl=(
            "Biały podłużny plastikowy prostokąt z siatką małych kwadratowych otworów, rowkiem przez środek "
            "oraz czerwonymi (+) i niebieskimi (-) liniami wzdłuż długich krawędzi."
        ),
        voltage="Maks. zalecane do prototypów: 5V–12V, prąd ścieżki maks. ~1A",
        esp32_compatible="W pełni kompatybilna (przy wpięciu szerokiego ESP32 zostaje rzadziej dostępnych dziurek — wygodnie użyć przewodów M-Ż lub 2 płytek).",
        pins=(
            PinSpec("Szyny + (czerwone)", "power", "Połączone poziomo wzdłuż długiej krawędzi — podłącz tu 5V lub 3.3V"),
            PinSpec("Szyny - (niebieskie)", "gnd", "Połączone poziomo wzdłuż długiej krawędzi — podłącz tu GND"),
            PinSpec("Pola a1..e63", "passive", "Każda piątka otworów a-b-c-d-e w tym samym wierszu (1..63) to jeden wspólny węzeł"),
            PinSpec("Pola f1..j63", "passive", "Każda piątka otworów f-g-h-i-j w tym samym wierszu (1..63) to osobny wspólny węzeł za rowkiem"),
        ),
        warnings_pl=(
            "Nigdy nie wpinaj obu nóżek tego samego elementu (np. diody LED lub przycisku) w tę samą piątkę a–e tego samego numeru wiersza — zewrzesz je ze sobą!",
            "Układy scalone DIP (np. 74HC595) oraz przyciski tact-switch wpinaj OKRAKIEM nad środkowym rowkiem (między kolumną 'e' i 'f').",
            "W niektórych płytkach 830 szyny zasilające mają przerwę w połowie (między rzędem 30 a 31) — zmostkuj je krótkim kabelkiem, jeśli linia czerwona/niebieska jest przerwana.",
        ),
        project_ideas_pl=(
            "Podstawa każdego układu prototypowego z Arduino Uno lub ESP32",
        ),
        poster_cell=(0, 2),
        dominant_hsv_hint="white_grid",
    ),

    # --- LEDS & DISPLAYS ---
    ComponentSpec(
        id="led_red",
        name_pl="Dioda LED 5mm — Czerwona",
        name_en="5mm Red LED",
        category="led",
        aliases=("dioda czerwona", "czerwona dioda", "red led", "led czerwony", "led czerwona"),
        summary_pl=(
            "Dioda elektroluminescencyjna świecąca na czerwono. Napięcie przewodzenia Vf ≈ 1.8–2.1V, prąd znamionowy ~10–20 mA. "
            "Wymaga szeregowego rezystora ograniczającego prąd (z zestawu najlepiej 220 Ω lub 1 kΩ)."
        ),
        visual_cues_pl="Mała czerwona półprzezroczysta kopułka 5mm z dwiema metalowymi nóżkami (dłuższa to plus/anoda, krótsza ze ścięciem obudowy to minus/katoda).",
        voltage="Vf ≈ 2.0V (zawsze przez rezystor 220Ω–1kΩ z pinu 5V lub 3.3V!)",
        esp32_compatible="Tak — z GPIO 3.3V przez rezystor 220Ω popłynie bezpieczne ~6 mA i dioda zaświeci wyraźnie.",
        pins=(
            PinSpec("Anoda (+) — dłuższa nóżka", "passive", "Plus diody: przez rezystor 220Ω do pinu cyfrowego (np. D9)"),
            PinSpec("Katoda (-) — krótsza nóżka (ścięcie)", "gnd", "Minus diody: do szyny GND (-) na płytce stykowej"),
        ),
        warnings_pl=(
            "OBOWIĄZKOWO użyj rezystora 220Ω szeregowo! Bez rezystora dioda przepali się w ułamku sekundy.",
            "Dłuższa nóżka (+) i krótsza (-) muszą trafić do DWÓCH RÓŻNYCH numerów wierszy na płytce stykowej (np. e10 i e11).",
        ),
        project_ideas_pl=(
            "Migająca dioda (Blink) i płynne ściemnianie PWM",
            "Sygnalizator drogowy z diodą czerwoną, żółtą i zieloną",
            "Kontrolka alarmu temperatury lub poziomu wody",
        ),
        poster_cell=(6, 0),
        dominant_hsv_hint="red",
    ),
    ComponentSpec(
        id="led_yellow",
        name_pl="Dioda LED 5mm — Żółta",
        name_en="5mm Yellow LED",
        category="led",
        aliases=("dioda żółta", "dioda zolta", "żółta dioda", "yellow led", "led żółty"),
        summary_pl=(
            "Dioda LED 5mm świecąca na żółto. Napięcie przewodzenia Vf ≈ 2.0–2.2V. "
            "Podłącza się ją identycznie jak czerwoną — zawsze szeregowo z rezystorem 220Ω."
        ),
        visual_cues_pl="Mała żółta/bursztynowa kopułka 5mm z dwiema metalowymi nóżkami różnej długości.",
        voltage="Vf ≈ 2.1V (przez rezystor 220Ω z pinu GPIO 5V lub 3.3V)",
        esp32_compatible="Tak — działa bezpośrednio z GPIO ESP32 przez rezystor 220Ω.",
        pins=(
            PinSpec("Anoda (+) — dłuższa nóżka", "passive", "Plus diody: przez rezystor 220Ω do pinu cyfrowego"),
            PinSpec("Katoda (-) — krótsza nóżka", "gnd", "Minus diody: do GND"),
        ),
        warnings_pl=("Zawsze stosuj rezystor 220Ω–1kΩ szeregowo oraz wpinaj nóżki w dwa sąsiednie wiersze płytki.",),
        project_ideas_pl=("Środkowe światło w sygnalizatorze ulicznym", "Wskaźnik ostrzegawczy średniego poziomu wody"),
        poster_cell=(6, 1),
        dominant_hsv_hint="yellow",
    ),
    ComponentSpec(
        id="led_green",
        name_pl="Dioda LED 5mm — Zielona",
        name_en="5mm Green LED",
        category="led",
        aliases=("dioda zielona", "zielona dioda", "green led", "led zielony", "dioda"),
        summary_pl=(
            "Dioda LED 5mm świecąca na zielono. Napięcie przewodzenia Vf ≈ 2.1–3.0V. "
            "Świetna jako wskaźnik poprawnego odczytu karty RFID lub stanu OK."
        ),
        visual_cues_pl="Mała zielona plastikowa kopułka 5mm z dwiema srebrnymi nóżkami (dłuższa = anoda +, krótsza = katoda -).",
        voltage="Vf ≈ 2.2–3.0V (przez rezystor 220Ω)",
        esp32_compatible="Tak — z rezystorem 220Ω działa zarówno z Arduino Uno (5V), jak i ESP32 (3.3V).",
        pins=(
            PinSpec("Anoda (+) — dłuższa nóżka", "passive", "Plus diody: przez rezystor 220Ω do pinu cyfrowego"),
            PinSpec("Katoda (-) — krótsza nóżka", "gnd", "Minus diody: do szyny GND (-)"),
        ),
        warnings_pl=("Nie zapomnij o rezystorze 220Ω i wpięciu nóżek w dwa osobne rzędy płytki stykowej!",),
        project_ideas_pl=(
            "Sterowanie jasnością zielonej diody za pomocą potencjometru 10k",
            "Zielone światło dostępu po zbliżeniu breloka RFID",
        ),
        poster_cell=(5, 4),
        dominant_hsv_hint="green",
    ),
    ComponentSpec(
        id="rgb_led",
        name_pl="Dioda / Moduł LED RGB (KY-016 / 4-pin)",
        name_en="RGB LED / RGB Module",
        category="led",
        aliases=("dioda rgb", "rgb", "led rgb", "moduł rgb", "ky-016"),
        summary_pl=(
            "Trójkolorowa dioda LED łącząca struktury Red, Green i Blue w jednej obudowie — pozwala mieszać dowolne kolory za pomocą 3 kanałów PWM. "
            "W zestawie występuje jako moduł PCB z 4 goldpinami ( - / R / G / B ) lub pojedyncza dioda 4-nóżkowa."
        ),
        visual_cues_pl=(
            "Przezroczysta 5mm dioda LED z 4 nóżkami lub zamontowana na małej czarnej płytce PCB z 4 pinami opisanymi '-', 'R', 'G', 'B' i małymi rezystorami SMD."
        ),
        voltage="5V / 3.3V PWM (jeśli używasz gołej diody 4-nóżkowej lub modułu bez rezystorów SMD, daj 3x rezystor 220Ω na R, G, B)",
        esp32_compatible="Tak — użyj 3 dowolnych pinów GPIO z obsługą LEDC PWM (np. GPIO 25, 26, 27).",
        pins=(
            PinSpec("- / GND (lub wspólna katoda)", "gnd", "Wspólna masa (w wersji ze wspólną anodą podłącza się do +5V/3.3V)"),
            PinSpec("R", "pwm", "Kanał czerwony — przez rezystor 220Ω do pinu PWM (np. D9)"),
            PinSpec("G", "pwm", "Kanał zielony — przez rezystor 220Ω do pinu PWM (np. D10)"),
            PinSpec("B", "pwm", "Kanał niebieski — przez rezystor 220Ω do pinu PWM (np. D11)"),
        ),
        warnings_pl=(
            "Każda z 4 nóżek musi trafić w OSOBNY wiersz płytki stykowej (np. wiersze 20, 21, 22, 23).",
            "Sprawdź na płytce modułu, czy rezystory SMD (np. '151' / '221') są już wlutowane; jeśli są puste pola '0' lub goła dioda, dodaj 3 rezystory 220Ω.",
        ),
        project_ideas_pl=(
            "Tęczowa lampka nastrojowa sterowana joystickiem lub potencjometrem",
            "Wizualny termometr zmieniający barwę od niebieskiej (zimno) do czerwonej (ciepło) z LM35",
        ),
        poster_cell=(1, 3),
        dominant_hsv_hint="clear_4pin",
    ),
    ComponentSpec(
        id="seg7_1digit",
        name_pl="1-cyfrowy wyświetlacz LED 7-segmentowy (z kropką = 8 seg.)",
        name_en="1-Digit 7-Segment LED Display",
        category="display",
        aliases=("1-cyfrowy", "1 digit", "wyswietlacz 7 segmentowy", "7-segmentowy", "1-cyfrowy 8 segmentowy"),
        summary_pl=(
            "Pojedynczy wyświetlacz cyfr 0–9 i liter A–F złożony z 7 segmentów (A..G) oraz kropki (DP). "
            "Posiada 10 nóżek w dwóch rzędach po 5 (środkowe piny na górze i dole to wspólna katoda GND lub wspólna anoda VCC)."
        ),
        visual_cues_pl="Czarny/szary prostopadłościan z białą cyfrą '8.' na froncie i 10 nóżkami z tyłu (po 5 na górnej i dolnej krawędzi).",
        voltage="Vf ≈ 2.0V na segment (wymaga rezystorów 220Ω–1kΩ!)",
        esp32_compatible="Tak (najwygodniej sterować przez rejestr przesuwny 74HC595, oszczędzając piny GPIO).",
        pins=(
            PinSpec("COM (pin 3 i 8 — środkowe)", "gnd", "Wspólna katoda (do GND) lub wspólna anoda (do 5V/3.3V zależnie od modelu 5161AS/5161BS)"),
            PinSpec("A, B, C, D, E, F, G, DP", "digital", "Poszczególne segmenty cyfry i kropka — podłączaj przez rezystory 220Ω–1kΩ"),
        ),
        warnings_pl=(
            "Wpinaj wyświetlacz okrakiem nad środkowym rowkiem płytki, tak aby górne 5 nóżek i dolne 5 nóżek nie zwarły się ze sobą!",
            "Stosuj rezystory ograniczające prąd (minimum na pinach segmentów lub rezystor przy małej liczbie aktywnych segmentów).",
        ),
        project_ideas_pl=(
            "Licznik kliknięć przycisku tact-switch od 0 do 9",
            "Elektroniczna kostka do gry reagująca na czujnik drgań",
        ),
        poster_cell=(3, 2),
        dominant_hsv_hint="black_white_segments",
    ),
    ComponentSpec(
        id="seg7_4digit",
        name_pl="4-cyfrowy wyświetlacz LED 7-segmentowy (multipleksowany)",
        name_en="4-Digit 7-Segment LED Display",
        category="display",
        aliases=("4-cyfrowy", "4 digit", "4-cyfrowy 8 segmentowy", "poczwórny wyświetlacz"),
        summary_pl=(
            "Wyświetlacz czterech cyfr (12 pinów: 8 wspólnych linii segmentów A–G+DP oraz 4 piny wyboru aktywnej cyfry D1–D4). "
            "Sterowany metodą szybkiego przełączania (multipleksowania)."
        ),
        visual_cues_pl="Podłużny czarny moduł z czterema białymi cyframi '8.8.8.8.' na froncie i dwoma rzędami po 6 nóżek z tyłu.",
        voltage="Vf ≈ 2.0V na segment (multipleksowanie 5V / 3.3V z rezystorami 220Ω na liniach segmentów)",
        esp32_compatible="Tak, choć zużywa 12 pinów (lub mniej przy użyciu 74HC595).",
        pins=(
            PinSpec("DIG1..DIG4 (piny 12, 9, 8, 6)", "digital", "Wybór jednej z czterech cyfr"),
            PinSpec("A..G, DP (piny 11, 7, 4, 2, 1, 10, 5, 3)", "digital", "Wspólne linie segmentów — przez 8 rezystorów 220Ω"),
        ),
        warnings_pl=("Wepnij okrakiem nad środkowym rowkiem płytki stykowej, by nie zewrzeć górnego rzędu 6 pinów z dolnym!",),
        project_ideas_pl=("Stoper sekundowy", "Cyfrowy zegar z modułem RTC DS1302", "Wyświetlacz temperatury z LM35 lub DHT11"),
        poster_cell=(3, 1),
        dominant_hsv_hint="black_white_segments",
    ),
    ComponentSpec(
        id="led_matrix_8x8",
        name_pl="Matryca LED 8x8 (1088AS / 1088BS)",
        name_en="8x8 Dot Matrix LED Display",
        category="display",
        aliases=("matryca led", "matryca 8x8", "8x8", "8*8 matrix", "matrix"),
        summary_pl=(
            "Kwadratowa matryca 64 diod LED (8 wierszy x 8 kolumn) z 16 wyprowadzeniami (2 rzędy po 8 nóżek). "
            "Pozwala wyświetlać emotikony, strzałki, animacje i proste gry (np. Snake)."
        ),
        visual_cues_pl="Kwadratowa czarna kostka z siatką 64 białych okrągłych kropek na froncie i 16 nóżkami od spodu.",
        voltage="Vf ≈ 2.0V (multipleksowanie wiersz/kolumna przez rezystory 220Ω lub dwa układy 74HC595)",
        esp32_compatible="Tak (najlepiej sterować przez 2x 74HC595 po 3 liniach danych).",
        pins=(
            PinSpec("Piny 1..8 (dolny rząd)", "digital", "Mieszane linie wierszy i kolumn wg schematu 1088AS (pin 1 po stronie nadruku na boku obudowy)"),
            PinSpec("Piny 9..16 (górny rząd)", "digital", "Pozostałe linie wierszy i kolumn"),
        ),
        warnings_pl=("Numeracja pinów w 1088AS nie jest po kolei wierszami — zawsze sprawdzaj bok z czarnym nadrukiem modelu (tam jest pin 1)!",),
        project_ideas_pl=("Wyświetlanie uśmiechniętej buźki lub serca", "Kropka poruszająca się po ekranie za pomocą joysticka analogowego"),
        poster_cell=(7, 1),
        dominant_hsv_hint="matrix_dots",
    ),
    ComponentSpec(
        id="lcd_1602",
        name_pl="Wyświetlacz tekstowy LCD 1602 (2x16 znaków, HD44780)",
        name_en="LCD1602 Character Display",
        category="display",
        aliases=("lcd", "lcd1602", "1602", "1602lcd", "wyświetlacz lcd", "wyswietlacz lcd"),
        summary_pl=(
            "Alfanumeryczny wyświetlacz ciekłokrystaliczny 2 wiersze po 16 znaków ze sterownikiem HD44780 i niebieskim podświetleniem LED. "
            "W zestawie w wersji 16-pinowej równoległej (używamy trybu 4-bitowego + potencjometru 10k do regulacji kontrastu na pinie V0!)."
        ),
        visual_cues_pl=(
            "Zielona podłużna płytka PCB z czarną metalową ramką i ciemnoniebieskim/zielonkawym szklanym ekranem oraz rzędem 16 pinów (VSS..K) u góry."
        ),
        voltage="5V logika i podświetlenie (z ESP32 zasilaj VCC z 5V/VIN i tylko zapisuj dane RW=GND, lub użyj konwertera I2C)",
        esp32_compatible="Tak — przy podłączeniu równoległym RW MUSI być zwarte do GND (wtedy LCD nie wysyła 5V z powrotem na GPIO ESP32).",
        pins=(
            PinSpec("1:VSS i 16:K", "gnd", "Masa logiki (VSS) oraz katoda podświetlenia (K) -> do GND"),
            PinSpec("2:VDD i 15:A", "power", "Zasilanie 5V (VDD) oraz anoda podświetlenia (A, przez rezystor 220Ω do 5V)"),
            PinSpec("3:V0", "analog", "Kontrast znaków! Podłącz do środkowej nóżki potencjometru 10k (skrajne do 5V i GND)"),
            PinSpec("4:RS, 5:RW, 6:E", "digital", "Sterowanie: RS -> D12, RW -> GND, E -> D11"),
            PinSpec("11..14: D4..D7", "digital", "4 linie danych: D4 -> D5, D5 -> D4, D6 -> D3, D7 -> D2"),
        ),
        warnings_pl=(
            "Jeśli ekran świeci na niebiesko, ale NIE widać liter — musisz podłączyć i przekręcić potencjometr 10k na pinie 3 (V0 - kontrast)!",
            "Jeśli w zestawie goldpiny nie są jeszcze przylutowane do LCD1602, przyłożenie ich luźno bez lutowania powoduje przerywanie styku — muszą ciasno stykać lub być przylutowane.",
        ),
        project_ideas_pl=(
            "Domowa stacja pogody: temperatura i wilgotność z DHT11 na ekranie LCD",
            "Terminal powitalny pokazujący ID zeskanowanej karty RFID",
        ),
        poster_cell=(1, 2),
        dominant_hsv_hint="lcd_green_blue",
    ),

    # --- SENSORS ---
    ComponentSpec(
        id="dht11_module",
        name_pl="Czujnik temperatury i wilgotności DHT11 (moduł 3-pin)",
        name_en="DHT11 Temperature & Humidity Sensor Module",
        category="sensor",
        aliases=("dht11", "dht 11", "czujnik wilgotności", "temperatura i wilgotność"),
        summary_pl=(
            "Cyfrowy czujnik temperatury (0–50°C, ±2°C) i wilgotności względnej powietrza (20–90% RH). "
            "Na module 3-pinowym znajduje się już wbudowany rezystor podciągający (pull-up) 10kΩ."
        ),
        visual_cues_pl="Charakterystyczna jasnoniebieska plastikowa kratkowana kostka na małej czarnej płytce PCB z 3 goldpinami (+, out/S, -).",
        voltage="3.3V – 5V (uniwersalny!)",
        esp32_compatible="W 100% kompatybilny — zasil go z 3V3 na ESP32!",
        pins=(
            PinSpec("VCC / +", "power", "Zasilanie 5V (Arduino Uno) lub 3.3V (ESP32)"),
            PinSpec("DATA / OUT / S", "digital", "Cyfrowa linia danych 1-Wire (np. Arduino D2 lub ESP32 GPIO 4)"),
            PinSpec("GND / -", "gnd", "Masa układu"),
        ),
        warnings_pl=(
            "Sprawdź kolejność opisów na swojej płytce DHT11! W zależności od partii środkowy pin bywa DATA albo VCC — zawsze czytaj nadruk (+, out, -).",
            "DHT11 odświeża pomiar maksymalnie raz na 1–2 sekundy.",
        ),
        project_ideas_pl=(
            "Termohigrometr wyświetlający wynik w Serial Monitorze lub na LCD1602",
            "Alarm zbyt wysokiej wilgotności włączający diodę lub buzzer",
        ),
        poster_cell=(0, 3),
        dominant_hsv_hint="cyan_grid",
    ),
    ComponentSpec(
        id="lm35dz",
        name_pl="Analogowy czujnik temperatury LM35DZ (TO-92)",
        name_en="LM35DZ Analog Temperature Sensor",
        category="sensor",
        aliases=("lm35", "lm35dz", "czujnik temperatury", "analogowy czujnik temperatury"),
        summary_pl=(
            "Precyzyjny analogowy czujnik temperatury w obudowie TO-92. Napięcie wyjściowe rośnie liniowo: 10 mV na każdy 1°C "
            "(np. 250 mV = 0.25V oznacza 25.0°C)."
        ),
        visual_cues_pl="Mały czarny półokrągły element z 3 długimi nóżkami (jak mały tranzystor) z wygrawerowanym napisem 'LM35DZ' na płaskiej ściance.",
        voltage="4V – 20V (zasilaj z 5V!)",
        esp32_compatible="Tak — zasil z VIN (5V), a wyjście (0..1.0V dla 0..100°C) jest bezpieczne dla ADC1 ESP32 (np. GPIO 34).",
        pins=(
            PinSpec("1: +Vs (lewa, patrząc na płaski napis)", "power", "Zasilanie +5V"),
            PinSpec("2: Vout (środkowa)", "analog", "Wyjście analogowe 10 mV/°C -> do A0 (Arduino) lub GPIO 34 (ESP32)"),
            PinSpec("3: GND (prawa)", "gnd", "Masa GND"),
        ),
        warnings_pl=(
            "KRYTYCZNE: Nie pomyl lewej i prawej nóżki (+Vs z GND)! Odwrotne podłączenie zasilania błyskawicznie rozgrzewa LM35 do >100°C i może oparzyć palce!",
            "Patrz na PŁASKĄ ściankę z napisem LM35 skierowaną do siebie i nóżkami w dół: od lewej jest 5V, środek A0, prawa GND.",
        ),
        project_ideas_pl=("Szybki termometr pokojowy na porcie analogowym A0", "Termometr barwny z diodą RGB"),
        poster_cell=(5, 1),
        dominant_hsv_hint="black_to92",
    ),
    ComponentSpec(
        id="flame_sensor",
        name_pl="Czujnik płomieni (fotodioda IR 760–1100 nm)",
        name_en="IR Flame Sensor Photodiode / Module",
        category="sensor",
        aliases=("czujnik płomieni", "czujnik plomieni", "flame", "flame sensor", "ogień", "fotodioda ir"),
        summary_pl=(
            "Element wykrywający promieniowanie podczerwone emitowane przez ogień/płomień (ok. 760–1100 nm). "
            "W zestawach RFID UNO występuje jako czarna 5mm fotodioda IR (wygląda jak czarna dioda LED, łączona w dzielniku z rezystorem 10kΩ w polaryzacji zaporowej) lub moduł KY-026."
        ),
        visual_cues_pl="Wygląda jak całkowicie czarna/ciemnofioletowa dioda LED 5mm z dwiema nóżkami (lub moduł PCB z czarną diodą z przodu i niebieskim potencjometrem).",
        voltage="3.3V – 5V (w dzielniku napięcia z rezystorem 10kΩ na wejście analogowe A0)",
        esp32_compatible="Tak — zasil dzielnik z 3.3V i podłącz punkt środkowy do GPIO 34 (ADC1).",
        pins=(
            PinSpec("Katoda (krótsza nóżka)", "power", "W fotodiodzie polaryzowanej zaporowo: krótsza nóżka idzie do +5V (lub 3.3V)!"),
            PinSpec("Anoda (dłuższa nóżka)", "analog", "Punkt pomiarowy: do wejścia A0 ORAZ przez rezystor 10kΩ do GND"),
        ),
        warnings_pl=(
            "Fotodiodę płomienia podłącza się ZAPOROWO (krótsza nóżka do +5V, dłuższa przez rezystor 10kΩ do GND i do A0) — odwrotnie niż zwykłą świecącą diodę LED!",
        ),
        project_ideas_pl=("Detektor pożaru uruchamiający aktywny buzzer i czerwoną diodę LED po zbliżeniu zapalniczki"),
        poster_cell=None,
        dominant_hsv_hint="dark_ir_led",
    ),
    ComponentSpec(
        id="photoresistor_5528",
        name_pl="Fotorezystor GL5528 (czujnik natężenia światła LDR)",
        name_en="Photoresistor GL5528 (LDR)",
        category="sensor",
        aliases=("fotorezystor", "fotorezystory", "ldr", "5528", "czujnik światła", "czujnik natężenia światła"),
        summary_pl=(
            "Rezystor światłoczuły — w ciemności ma duży opór (>100 kΩ), a w jasnym świetle mały (~1–10 kΩ). "
            "Nie ma biegunowości! Aby odczytać go na Arduino/ESP32, budujemy dzielnik napięcia z rezystorem 10 kΩ."
        ),
        visual_cues_pl="Mała płaska pomarańczowo-beżowa pastylka z charakterystycznym zygzakowatym ('wężykowym') wzorkiem na czole i dwiema długimi nóżkami.",
        voltage="3.3V lub 5V (w dzielniku napięcia z rezystorem 10 kΩ)",
        esp32_compatible="W 100% tak — zasil dzielnik z 3.3V i podepnij środek do GPIO 34.",
        pins=(
            PinSpec("Nóżka 1", "power", "Do +5V (Arduino) lub +3.3V (ESP32)"),
            PinSpec("Nóżka 2", "analog", "Wspólny węzeł: do pinu analogowego A0 ORAZ przez rezystor 10 kΩ do GND"),
        ),
        warnings_pl=("Sam fotorezystor wpięty między 5V a A0 bez rezystora 10kΩ do GND zawsze pokaże 1023 — dzielnik napięcia z rezystorem 10kΩ jest niezbędny!",),
        project_ideas_pl=("Automatyczna lampka nocna zapalająca diodę LED gdy zrobi się ciemno", "Theremin świetlny sterujący wysokością dźwięku buzzera pasywnego"),
        poster_cell=(3, 4),
        dominant_hsv_hint="orange_zigzag",
    ),
    ComponentSpec(
        id="tilt_vibration_sw",
        name_pl="Czujnik drgań i przechyłu (SW-520D / kulkowy)",
        name_en="Tilt / Vibration Ball Switch",
        category="sensor",
        aliases=("czujnik drgań", "czujnik drgan", "tilt switch", "przechyłu", "wibracji", "sw-520d"),
        summary_pl=(
            "Mechaniczny czujnik z metalową kulką wewnątrz cylindrycznej obudowy. Zwierając lub rozwierając obwód podczas wstrząsu albo przechylenia, "
            "działa dokładnie jak przycisk cyfrowy (użyj `INPUT_PULLUP`)."
        ),
        visual_cues_pl="Mały czarny lub złoty metalowy walec (rurka termokurczliwa z napisem np. YDH/SW-520D) z dwiema nóżkami wychodzącymi z jednego końca; przy potrząsaniu cicho grzechocze.",
        voltage="3.3V – 5V (styk pasywny, brak polaryzacji)",
        esp32_compatible="Tak — między GPIO (z `INPUT_PULLUP`) a GND.",
        pins=(
            PinSpec("Nóżka 1", "digital", "Do pinu cyfrowego (np. D2) skonfigurowanego jako `INPUT_PULLUP`"),
            PinSpec("Nóżka 2", "gnd", "Do masy GND"),
        ),
        warnings_pl=("Nie wymaga zewnętrznego rezystora, gdy w kodzie ustawisz `pinMode(pin, INPUT_PULLUP)`.",),
        project_ideas_pl=("Alarm antykradzieżowy z buzzerem reagujący na poruszenie pudełka", "Potrząsana elektroniczna kostka do gry"),
        poster_cell=(5, 3),
        dominant_hsv_hint="black_cylinder",
    ),
    ComponentSpec(
        id="ir_receiver",
        name_pl="Odbiornik podczerwieni IR 38 kHz (VS1838B)",
        name_en="IR Receiver 38kHz (VS1838B)",
        category="sensor",
        aliases=("odbiornik ir", "ir receiver", "podczerwień", "vs1838b", "czujnik ir"),
        summary_pl=(
            "Odbiornik zdemodulowanego sygnału podczerwieni 38 kHz wysyłanego przez pilota IR z zestawu. "
            "Zwraca gotowe impulsy cyfrowe dla biblioteki `IRremote`."
        ),
        visual_cues_pl="Mała czarna kostka z metalową srebrną 'klatką' z krzyżykiem (X) i wypukłą półkulą soczewki na środku oraz 3 długimi nóżkami.",
        voltage="2.7V – 5.5V",
        esp32_compatible="Tak — działa bezpośrednio na 3.3V!",
        pins=(
            PinSpec("1: OUT (lewa, patrząc na wypukłą soczewkę)", "digital", "Wyjście sygnału do pinu cyfrowego (np. D11 lub D2)"),
            PinSpec("2: GND (środkowa)", "gnd", "Masa GND"),
            PinSpec("3: VCC (prawa)", "power", "Zasilanie +5V (Uno) lub +3.3V (ESP32)"),
        ),
        warnings_pl=("Uważaj na kolejność pinów: w gołym elemencie VS1838B (soczewką do siebie) od lewej jest OUT, GND, VCC!",),
        project_ideas_pl=("Zdalne włączanie diod LED lub przekaźnika pilotem 21-klawiszowym"),
        poster_cell=(3, 3),
        dominant_hsv_hint="metal_cage_3pin",
    ),
    ComponentSpec(
        id="sound_sensor_ky037",
        name_pl="Czujnik dźwięku z mikrofonem i LM393 (KY-037 / KY-038)",
        name_en="Microphone Sound Sensor Module (LM393)",
        category="sensor",
        aliases=("czujnik dźwięku", "czujnik dzwieku", "mikrofon", "lm393", "ky-037", "ky-038", "sound sensor"),
        summary_pl=(
            "Moduł z mikrofonem pojemnościowym, komparatorem LM393 i niebieskim potencjometrem wieloobrotowym do regulacji czułości progu (np. klaśnięcia). "
            "Udostępnia wyjście analogowe (AO) oraz progowe cyfrowe (DO)."
        ),
        visual_cues_pl="Czerwona płytka PCB ze srebrnym okrągłym mikrofonem na jednym końcu, niebieską kostką potencjometru ze złotą śrubką na środku i 4 pinami z drugiego końca.",
        voltage="3.3V – 5V",
        esp32_compatible="Tak — zasilaj z 3.3V, wtedy wyjścia AO i DO będą w bezpiecznym zakresie 0–3.3V.",
        pins=(
            PinSpec("AO", "analog", "Sygnał analogowy natężenia dźwięku -> A0"),
            PinSpec("G / GND", "gnd", "Masa układu"),
            PinSpec("+ / VCC", "power", "Zasilanie 5V (Uno) lub 3.3V (ESP32)"),
            PinSpec("DO", "digital", "Wyjście cyfrowe (zmienia stan po przekroczeniu progu ustawionego śrubką) -> D2"),
        ),
        warnings_pl=(
            "Jeśli dioda progowa na module świeci cały czas lub wcale nie reaguje na klaśnięcie, kręć złotą śrubką na niebieskim potencjometrze (nawet 10–15 obrotów!) aż do momentu samej granicy zgaśnięcia diody L2.",
        ),
        project_ideas_pl=("Włącznik światła na klaśnięcie ('Clap Switch') z diodą LED lub przekaźnikiem"),
        poster_cell=(2, 2),
        dominant_hsv_hint="red_pcb_mic",
    ),
    ComponentSpec(
        id="water_sensor",
        name_pl="Czujnik poziomu wody / deszczu",
        name_en="Water Level Sensor Module",
        category="sensor",
        aliases=("czujnik poziomu wody", "czujnik wody", "water sensor", "poziom wody"),
        summary_pl=(
            "Analogowy czujnik zanurzenia z odsłoniętymi równoległymi ścieżkami. Im więcej wody pokrywa ścieżki, tym większe napięcie pojawia się na wyjściu `S`."
        ),
        visual_cues_pl="Czerwona prostokątna płytka z dziesięcioma długimi srebrnymi/złotymi równoległymi paskami jak grzebień oraz 3 pinami (+, -, S) u góry.",
        voltage="3.3V – 5V",
        esp32_compatible="Tak — zasilaj z 3.3V i podłącz S do GPIO 34.",
        pins=(
            PinSpec("S (Signal)", "analog", "Wyjście analogowe -> A0 (Uno) lub GPIO 34 (ESP32)"),
            PinSpec("+ (VCC)", "power", "Zasilanie 5V / 3.3V (najlepiej zasilać z pinu cyfrowego tylko na czas pomiaru, żeby ścieżki nie korodowały!)"),
            PinSpec("- (GND)", "gnd", "Masa GND"),
        ),
        warnings_pl=("Zanurzaj w wodzie TYLKO część z równoległymi paskami — nie zamocz górnej części z tranzystorem i złączem 3-pinowym!",),
        project_ideas_pl=("Alarm przelania doniczki lub zbiornika z aktywnym buzzerem i 3 diodami poziomu (zielona/żółta/czerwona)"),
        poster_cell=(0, 4),
        dominant_hsv_hint="red_stripes",
    ),
    ComponentSpec(
        id="rfid_rc522",
        name_pl="Czytnik RFID MFRC522 13.56 MHz + Karta i Brelok",
        name_en="RC522 RFID Reader Module + Card & Keyfob",
        category="sensor",
        aliases=("rfid", "rc522", "mfrc522", "czytnik rfid", "karta rfid", "brelok rfid"),
        summary_pl=(
            "Bezstykowy czytnik i programator kart/breloków zbliżeniowych MIFARE 13.56 MHz komunikujący się po magistrali SPI. "
            "W komplecie biała karta zbliżeniowa oraz niebieski brelok do kluczy."
        ),
        visual_cues_pl="Niebieska płytka PCB z białym rysunkiem fal radiowych (antena na obwodzie płytki), 8 pinami, a obok biała plastikowa karta i niebieski owalny brelok.",
        voltage="WYŁĄCZNIE 3.3V na pinie 3.3V! (nigdy 5V!)",
        esp32_compatible="IDEALNIE kompatybilny z ESP32 (oba mają logikę 3.3V: SDA=GPIO5, SCK=18, MOSI=23, MISO=19, RST=22).",
        pins=(
            PinSpec("SDA (SS)", "spi", "Chip Select SPI -> Arduino D10 (lub ESP32 GPIO 5)"),
            PinSpec("SCK", "spi", "Zegar SPI -> Arduino D13 (lub ESP32 GPIO 18)"),
            PinSpec("MOSI", "spi", "Dane Master->Slave -> Arduino D11 (lub ESP32 GPIO 23)"),
            PinSpec("MISO", "spi", "Dane Slave->Master -> Arduino D12 (lub ESP32 GPIO 19)"),
            PinSpec("IRQ", "digital", "Przerwanie — zostaw NIEPODŁĄCZONY"),
            PinSpec("GND", "gnd", "Masa układu -> GND"),
            PinSpec("RST", "digital", "Reset czytnika -> Arduino D9 (lub ESP32 GPIO 22)"),
            PinSpec("3.3V", "power", "ZASILANIE 3.3V -> OBOWIĄZKOWO do pinu 3.3V (NIE do 5V!)"),
        ),
        warnings_pl=(
            "KRYTYCZNE OSTRZEŻENIE: Pin zasilania RC522 MUSI być podłączony do 3.3V na Arduino, NIGDY do 5V — 5V spali układ MFRC522!",
        ),
        project_ideas_pl=(
            "Elektroniczny zamek drzwiowy: zbliżenie niebieskiego breloka otwiera szlaban na serwie SG90 i zapala zieloną diodę",
            "Rejestrator wejść z zegarem RTC DS1302 i ekranem LCD1602",
        ),
        poster_cell=(2, 3),
        dominant_hsv_hint="blue_rfid",
    ),

    # --- INPUTS & CONTROLS ---
    ComponentSpec(
        id="tact_switch",
        name_pl="Przycisk monostabilny Tact-Switch (12x12mm / 6x6mm)",
        name_en="Tactile Push Button Switch",
        category="input",
        aliases=("przycisk", "tact-switch", "tact switch", "button", "guzik", "switch"),
        summary_pl=(
            "Chwilowy przycisk zwierny z 4 nóżkami. Pary nóżek po przeciwległych bokach są wewnętrznie połączone na stałe, "
            "a naciśnięcie zwiera górną parę z dolną. Pasują na niego kolorowe okrągłe nakładki z zestawu."
        ),
        visual_cues_pl="Mały czarny kwadratowy przycisk z okrągłym czarnym trzpieniem pośrodku (na który wciska się kolorowy kapsel/nakładkę) i 4 zakrzywionymi nóżkami w rogach.",
        voltage="Styk pasywny (3.3V / 5V z `INPUT_PULLUP`)",
        esp32_compatible="Tak — podłącz między dowolny GPIO z `INPUT_PULLUP` a GND.",
        pins=(
            PinSpec("Para A (lewa/górna)", "digital", "Do pinu cyfrowego (np. D2) z włączonym `INPUT_PULLUP` w kodzie"),
            PinSpec("Para B (prawa/dolna)", "gnd", "Do masy GND (wciśnięcie daje stan `LOW`)"),
        ),
        warnings_pl=(
            "Najpewniejszy trik na płytce stykowej: wepnij przycisk OKRAKIEM nad środkowym rowkiem płytki i podłącz kabelki po PRZEKĄTNEJ (np. lewy-górny do D2, prawy-dolny do GND) — wtedy na 100% trafisz w rozłączane styki niezależnie od obrotu o 90°!",
        ),
        project_ideas_pl=("Włącznik diody LED lub dzwonka z buzzerem", "Przycisk zmiany trybu na ekranie"),
        poster_cell=(4, 4),
        dominant_hsv_hint="black_square_btn",
    ),
    ComponentSpec(
        id="button_cap",
        name_pl="Kolorowa nakładka na przycisk Tact-Switch",
        name_en="Tactile Button Cap",
        category="accessory",
        aliases=("nakładka", "nakładki na tact-switch", "button cap", "kapsel"),
        summary_pl="Plastikowa okrągła nakładka wciskana na trzpień dużego przycisku tact-switch 12x12mm dla wygodniejszego klikania.",
        visual_cues_pl="Okrągły kolorowy (żółty/czerwony/niebieski) plastikowy kapselek przypominający mały korek.",
        voltage="Element mechaniczny (brak połączeń elektrycznych)",
        esp32_compatible="Tak (element mechaniczny).",
        pins=(PinSpec("Zatrzask mechaniczny", "mechanical", "Wciśnij od góry na okrągły trzpień przycisku Tact-Switch 12x12 mm"),),
        poster_cell=(5, 0),
        dominant_hsv_hint="yellow_cap",
    ),
    ComponentSpec(
        id="potentiometer_10k",
        name_pl="Potencjometr obrotowy 10 kΩ (B10K)",
        name_en="10k Ohm Rotary Potentiometer",
        category="input",
        aliases=("potencjometr", "potencjometr 10k", "b10k", "10k ohm", "pokrętło", "potentiometer"),
        summary_pl=(
            "Regulowany dzielnik napięcia z obrotową metalową osią i 3 nóżkami. "
            "Pozwala płynnie zmieniać napięcie na środkowej nóżce od 0V do 5V (lub 3.3V) oraz regulować kontrast ekranu LCD1602."
        ),
        visual_cues_pl="Okrągła metalowa puszka z długim radełkowanym srebrnym pokrętłem (osią) do kręcenia palcami i 3 prostymi nóżkami w jednym rzędzie.",
        voltage="0..5V (Arduino Uno) lub 0..3.3V (ESP32)",
        esp32_compatible="Tak — na ESP32 skrajną nóżkę zasilaj z 3V3 (NIE z 5V!), a środkową daj na GPIO 34.",
        pins=(
            PinSpec("1: Skrajna lewa", "gnd", "Masa GND (niebieska szyna '-')"),
            PinSpec("2: Środkowa (suwak)", "analog", "Napięcie regulowane -> wejście analogowe A0 (lub pin V0 kontrastu LCD1602)"),
            PinSpec("3: Skrajna prawa", "power", "Zasilanie +5V (Uno) lub +3.3V (ESP32)"),
        ),
        warnings_pl=(
            "Wepnij potencjometr tak, aby jego 3 nóżki trafiły w 3 SĄSIEDNIE NUMERY WIERSZY (np. e55, e57, e59), a nie w tę samą piątkę a-b-c-d-e!",
            "Nigdy nie podłączaj środkowej nóżki do 5V, gdy druga jest na GND — przekręcenie pokrętła do końca zrobi wtedy pełne zwarcie zasilania!",
        ),
        project_ideas_pl=(
            "Ściemniacz jasności diody LED (odczyt A0 -> PWM na D9)",
            "Ręczny sterownik kąta obrotu serwa SG90 (0°–180°)",
            "Regulator kontrastu wyświetlacza LCD1602",
        ),
        poster_cell=(4, 3),
        dominant_hsv_hint="silver_knob",
    ),
    ComponentSpec(
        id="joystick_ky023",
        name_pl="Joystick analogowy dwuosiowy z przyciskiem (KY-023)",
        name_en="Dual-Axis Analog Joystick Module",
        category="input",
        aliases=("joystick", "joystick analogowy", "gałka", "ky-023"),
        summary_pl=(
            "Moduł gałki analogowej (jak w padzie od konsoli): zawiera dwa potencjometry (oś X i oś Y) oraz przycisk wciskany pionowo (SW)."
        ),
        visual_cues_pl="Czarna grzybkowa gumowana gałka na czarnej płytce PCB z 5 wygiętymi goldpinami z boku (GND, +5V, VRx, VRy, SW).",
        voltage="5V (Arduino Uno) lub 3.3V (ESP32)",
        esp32_compatible="Tak — zasilaj pin '+5V' napięciem 3.3V z ESP32, a VRx/VRy podepnij do GPIO 34 i GPIO 35!",
        pins=(
            PinSpec("GND", "gnd", "Masa układu"),
            PinSpec("+5V", "power", "Zasilanie: 5V na Arduino Uno, ale 3.3V na ESP32!"),
            PinSpec("VRx", "analog", "Pozycja pozioma X -> A0 (Uno) / GPIO 34 (ESP32)"),
            PinSpec("VRy", "analog", "Pozycja pionowa Y -> A1 (Uno) / GPIO 35 (ESP32)"),
            PinSpec("SW", "digital", "Przycisk wciśnięcia gałki -> D2 z `INPUT_PULLUP`"),
        ),
        warnings_pl=("Na ESP32 podłącz pin opisany '+5V' na module do 3.3V, żeby wyjścia VRx/VRy nie przekroczyły 3.3V!",),
        project_ideas_pl=("Sterowanie kropeczką na matrycy LED 8x8", "Wychylanie serwa SG90 w lewo i w prawo gałką"),
        poster_cell=(4, 2),
        dominant_hsv_hint="black_thumbstick",
    ),
    ComponentSpec(
        id="keypad_4x4",
        name_pl="Klawiatura matrycowa 4x4 (16 przycisków)",
        name_en="4x4 Matrix Keypad Module",
        category="input",
        aliases=("klawiatura", "klawiatura 4x4", "4x4", "4*4 matrix", "keypad"),
        summary_pl=(
            "Klawiatura 16 przycisków (S1..S16 / 0–9, A–D, *, #) połączonych w matrycę 4 wierszy (R1–R4) i 4 kolumn (C1–C4). "
            "Potrzebuje 8 pinów cyfrowych i biblioteki `Keypad`."
        ),
        visual_cues_pl="Zielona kwadratowa płytka PCB z 16 czarnymi małymi przyciskami tact-switch ułożonymi w siatkę 4x4 i 8-pinowym złączem u dołu.",
        voltage="Styki pasywne (3.3V / 5V)",
        esp32_compatible="Tak — działa z dowolnymi 8 pinami GPIO (unikaj GPIO 34-39 dla wierszy, bo wymagają trybu OUTPUT).",
        pins=(
            PinSpec("R1..R4 (piny 1..4)", "digital", "4 linie wierszy -> np. D9, D8, D7, D6"),
            PinSpec("C1..C4 (piny 5..8)", "digital", "4 linie kolumn -> np. D5, D4, D3, D2"),
        ),
        warnings_pl=("Wepnij 8-pinową listwę wzdłuż jednego rzędu kolumn na płytce (każdy pin w osobny numer wiersza 1..8).",),
        project_ideas_pl=("Zamek szyfrowy na kod PIN z serwem SG90 i sygnałem dźwiękowym buzzera"),
        poster_cell=(1, 0),
        dominant_hsv_hint="green_grid_16btn",
    ),
    ComponentSpec(
        id="ir_remote_21",
        name_pl="Pilot zdalnego sterowania IR (21 klawiszy)",
        name_en="21-Key Infrared Remote Control",
        category="input",
        aliases=("pilot", "pilot ir", "pilot 21 klawiszy", "remote control"),
        summary_pl=(
            "Bezprzewodowy nadajnik kodów NEC 38 kHz na podczerwień (klawisze CH-, CH, CH+, |<<, >>|, >||, -, +, EQ, 0–9). "
            "Współpracuje bezpośrednio z odbiornikiem IR (VS1838B) podłączonym do płytki stykowej."
        ),
        visual_cues_pl="Płaski srebrno-czarny mini-pilot z 21 okrągłymi przyciskami (niebieskie, czerwone, szare i białe cyfry 0–9).",
        voltage="Bateria pastylkowa CR2025 3V w szufladce pilota (nie podłącza się kablami do płytki!)",
        esp32_compatible="Tak (współpracuje z odbiornikiem IR podłączonym do ESP32).",
        pins=(PinSpec("Dioda nadawcza IR", "passive", "Komunikuje się bezprzewodowo z Odbiornikiem IR wpiętym w płytkę stykową"),),
        warnings_pl=("Przed pierwszym użyciem wyciągnij przezroczystą plastikową zawleczkę zabezpieczającą baterię CR2025 na dole pilota!",),
        project_ideas_pl=("Sterowanie kanałami RGB, przekaźnikiem lub silnikiem krokowym z kanapy"),
        poster_cell=(2, 1),
        dominant_hsv_hint="remote_buttons",
    ),

    # --- BUZZERS, ACTUATORS & DRIVERS ---
    ComponentSpec(
        id="buzzer_active",
        name_pl="Buzzer aktywny (z wbudowanym generatorem)",
        name_en="Active Buzzer",
        category="actuator",
        aliases=("buzzer z generatorem", "buzzer aktywny", "active buzzer", "brzęczyk aktywny"),
        summary_pl=(
            "Brzęczyk piezoelektryczny z wbudowanym generatorem dźwięku — wystarczy podać stały stan `HIGH` (5V/3.3V), aby wydawał głośny ciągły pisk (~2.5 kHz)."
        ),
        visual_cues_pl=(
            "Czarny mały walec z białą papierową naklejką zabezpieczającą na górze ('REMOVE SEAL AFTER WASHING') "
            "i czarną zalaną żywicą od spodu oraz znakiem '+' na obudowie i dłuższą nóżką dodatnią."
        ),
        voltage="3.3V – 5V (~20–30 mA)",
        esp32_compatible="Tak (dla ciągłej pracy bezpieczniej sterować przez tranzystor, krótkie sygnały działają z GPIO).",
        pins=(
            PinSpec("+ (dłuższa nóżka, znak '+' na górze)", "digital", "Plus zasilania sygnału -> pin cyfrowy (np. D8)"),
            PinSpec("- (krótsza nóżka)", "gnd", "Minus -> masa GND"),
        ),
        warnings_pl=(
            "Jak odróżnić aktywny od pasywnego? Buzzer AKTYWNY ma zwykle białą naklejkę na wierzchu i czarną gładką żywicę od spodu (pasywny ma zielone PCB od spodu).",
        ),
        project_ideas_pl=("Sygnał potwierdzenia odczytu karty RFID", "Alarm czujnika wody lub płomienia"),
        poster_cell=(4, 0),
        dominant_hsv_hint="black_white_sticker",
    ),
    ComponentSpec(
        id="buzzer_passive",
        name_pl="Buzzer pasywny (do wygrywania melodii `tone()`)",
        name_en="Passive Piezo Buzzer",
        category="actuator",
        aliases=("buzzer pasywny", "passive buzzer", "głośniczek", "melodie"),
        summary_pl=(
            "Przetwornik piezoelektryczny BEZ własnego generatora — po podaniu stałego 5V jedynie kliknie. "
            "Aby grał nuty i melodie, podajemy falę prostokątną funkcją `tone(pin, czestotliwosc_Hz)`!"
        ),
        visual_cues_pl="Czarny mały walec z dziurką na górze (bez białej naklejki) i widoczną zieloną płytką PCB od spodu wokół dwóch nóżek.",
        voltage="3.3V – 5V PWM / `tone()`",
        esp32_compatible="Tak — użyj funkcji `tone()` / `ledcWriteTone()` na dowolnym GPIO wyjściowym.",
        pins=(
            PinSpec("+ / S (oznaczony plusem)", "pwm", "Wejście sygnału audio -> pin cyfrowy (np. D8)"),
            PinSpec("- / GND", "gnd", "Masa -> GND"),
        ),
        warnings_pl=("Jeśli podasz `digitalWrite(HIGH)` i nic nie piszczy (tylko cicho pyknie), to masz w ręku właśnie buzzer PASYWNY — użyj `tone(8, 1000)`!",),
        project_ideas_pl=("Odtwarzacz melodii (np. Marsz Imperialny)", "Instrument muzyczny z 4 przyciskami lub fotorezystorem"),
        poster_cell=(4, 1),
        dominant_hsv_hint="black_cylinder_hole",
    ),
    ComponentSpec(
        id="servo_sg90",
        name_pl="Mikroserwo TowerPro SG90 (obrót 0°–180°)",
        name_en="SG90 9g Micro Servo Motor",
        category="actuator",
        aliases=("serwo", "serwo sg90", "sg90", "9g servo", "serwomechanizm"),
        summary_pl=(
            "Serwomechanizm modelarski ustawiający ramię pod zadanym kątem 0°–180° za pomocą sygnału PWM (biblioteka `Servo.h`). "
            "Posiada 3-żyłowy kabelek z gniazdem żeńskim (wepnij w nie 3 przewody męsko-męskie)."
        ),
        visual_cues_pl="Mała półprzezroczysta niebieska plastikowa obudowa z białą zębatką wyjściową, białymi orczykami/śmigiełkami i trójkolorowym kablem (brązowy, czerwony, pomarańczowy).",
        voltage="4.8V – 6.0V (zasilaj z 5V, sygnał sterujący działa i z 5V, i z 3.3V ESP32!)",
        esp32_compatible="Tak — czerwony daj do VIN (5V z USB), brązowy do GND, a pomarańczowy sygnał do np. GPIO 18 (biblioteka `ESP32Servo`).",
        pins=(
            PinSpec("Brązowy przewód", "gnd", "Masa GND"),
            PinSpec("Czerwony przewód (środkowy)", "power", "Zasilanie +5V (dla większego obciążenia użyj zewnętrznego zasilacza 5V z wspólną masą)"),
            PinSpec("Pomarańczowy / Żółty przewód", "pwm", "Sygnał sterujący PWM -> np. Arduino D9 lub ESP32 GPIO 18"),
        ),
        warnings_pl=(
            "Nie blokuj ramienia serwa siłą podczas pracy — zablokowane SG90 pobiera ponad 500 mA i może zresetować Arduino na porcie USB!",
        ),
        project_ideas_pl=("Automatyczny szlaban otwierany kartą RFID", "Ramię śledzące obrót potencjometru 10k lub joysticka"),
        poster_cell=(1, 4),
        dominant_hsv_hint="blue_servo",
    ),
    ComponentSpec(
        id="stepper_28byj48",
        name_pl="Silnik krokowy 28BYJ-48 5V z przekładnią",
        name_en="28BYJ-48 5V Stepper Motor",
        category="actuator",
        aliases=("silnik krokowy", "28byj-48", "28byj", "stepper motor"),
        summary_pl=(
            "Unipolarny silnik krokowy 5V z wbudowaną przekładnią 1:64 (2048 kroków na pełny obrót wału). "
            "Zakończony białą 5-pinową wtyczką JST-XH, którą wpina się bezpośrednio w białe gniazdo na płytce sterownika ULN2003!"
        ),
        visual_cues_pl="Srebrny metalowy okrągły silnik ze złotawym spłaszczonym wałem, niebieską kostką wyprowadzeń i 5 kolorowymi przewodami zakończonymi białą wtyczką.",
        voltage="5V DC (ZAWSZE przez płytkę sterownika ULN2003!)",
        esp32_compatible="Tak — przez sterownik ULN2003 (zasilanie ULN2003 z 5V/VIN, piny IN1..IN4 z GPIO ESP32).",
        pins=(
            PinSpec("Biała wtyczka 5-pin", "mechanical", "Wepnij bezpośrednio w białe gniazdo na module sterownika ULN2003 (nie bezpośrednio w płytkę stykową!)"),
        ),
        warnings_pl=("NIGDY nie podłączaj uzwojeń silnika bezpośrednio do pinów Arduino/ESP32 — zawsze używaj dołączonej płytki ULN2003!",),
        project_ideas_pl=("Obrotowy stolik / wskazówka zegara / roleta okienna sterowana pilotem IR"),
        poster_cell=(1, 1),
        dominant_hsv_hint="silver_motor",
    ),
    ComponentSpec(
        id="driver_uln2003",
        name_pl="Sterownik silnika krokowego ULN2003 (4 diody faz)",
        name_en="ULN2003 Stepper Motor Driver Board",
        category="actuator",
        aliases=("uln2003", "sterownik silnika", "sterownik uln2003", "driver board"),
        summary_pl=(
            "Moduł wzmacniacza prądowego z układem Darlingtona ULN2003APG i 4 diodami LED A-B-C-D pokazującymi na żywo sekwencję kroków silnika 28BYJ-48."
        ),
        visual_cues_pl="Mała płytka PCB z długim czarnym układem scalonym ULN2003, białym 5-pinowym gniazdem na silnik, 4 małymi diodami A-B-C-D i pinami IN1–IN4 oraz zasilaniem +/-.",
        voltage="5V DC (zworka obok pinów +/- musi być założona)",
        esp32_compatible="Tak — IN1..IN4 akceptują sygnały 3.3V z ESP32 (np. GPIO 19, 18, 5, 17).",
        pins=(
            PinSpec("IN1, IN2, IN3, IN4", "digital", "Wejścia sterujące krokami (użyj przewodów M-Ż) -> Arduino D8, D9, D10, D11"),
            PinSpec("+ (5V)", "power", "Zasilanie silnika +5V (dla długiej pracy najlepiej zewnętrzne 5V)"),
            PinSpec("- (GND)", "gnd", "Masa GND (wspólna z GND Arduino/ESP32!)"),
        ),
        warnings_pl=("W bibliotece Arduino `Stepper` dla 28BYJ-48 podawaj kolejność pinów `(IN1, IN3, IN2, IN4)` np. `Stepper(2048, 8, 10, 9, 11)`, inaczej silnik będzie tylko drżał w miejscu!",),
        project_ideas_pl=("Precyzyjny obrót o zadany kąt za pomocą przycisków lub pilota IR"),
        poster_cell=(1, 1),
        dominant_hsv_hint="driver_board",
    ),
    ComponentSpec(
        id="relay_5v",
        name_pl="Moduł przekaźnika 1-kanałowego 5V",
        name_en="1-Channel 5V Relay Module",
        category="actuator",
        aliases=("przekaźnik", "przekaznik", "relay", "5v relay", "przekaźnik 1-kanałowy"),
        summary_pl=(
            "Elektromagnetyczny łącznik pozwalający niskim napięciem z mikrokontrolera włączać oddzielny obwód większej mocy (styki COM, NO — normalnie otwarty, NC — normalnie zamknięty)."
        ),
        visual_cues_pl="Niebieska prostokątna kostka (SRD-05VDC-SL-C) na płytce PCB z zielonym/niebieskim potrójnym złączem śrubowym z jednej strony i 3 goldpinami (+, -, S / VCC, GND, IN) z drugiej.",
        voltage="Cewka 5V DC (~70 mA przy załączeniu)",
        esp32_compatible="Zasilaj VCC z 5V (VIN), a przed podłączeniem IN sprawdź czy moduł jest wyzwalany stanem HIGH czy LOW (większość działa z 3.3V na IN).",
        pins=(
            PinSpec("VCC / +", "power", "Zasilanie cewki przekaźnika +5V"),
            PinSpec("GND / -", "gnd", "Masa GND"),
            PinSpec("IN / S", "digital", "Sygnał załączający przekaźnik -> pin cyfrowy (np. D7)"),
            PinSpec("COM i NO (śrubowe)", "passive", "Styki wykonawcze: COM i NO działają jak włącznik (bezpiecznie testuj na napięciach niskich 5V–12V DC!)"),
        ),
        warnings_pl=(
            "BEZPIECZEŃSTWO: Do nauki na biurku przełączaj przekaźnikiem wyłącznie bezpieczne niskie napięcia (5V–12V DC, np. baterię 9V i pasek LED)! Nigdy nie podłączaj odkrytej płytki do sieci 230V AC!",
        ),
        project_ideas_pl=("Włącznik lampki 9V sterowany klaśnięciem (KY-037) lub pilotem IR"),
        poster_cell=(7, 0),
        dominant_hsv_hint="blue_box_relay",
    ),

    # --- INTEGRATED CIRCUITS & MODULES ---
    ComponentSpec(
        id="ic_74hc595",
        name_pl="Rejestr przesuwny 8-bitowy SN74HC595N (DIP-16)",
        name_en="SN74HC595 8-Bit Shift Register IC",
        category="ic",
        aliases=("74hc595", "sn74hc595", "rejestr przesuwny", "układ scalony", "ic 74hc595"),
        summary_pl=(
            "Układ scalony rozszerzający 3 piny cyfrowe mikrokontrolera (DATA, LATCH, CLOCK) do 8 niezależnych wyjść cyfrowych (QA..QH). "
            "Idealny do sterowania 8 diodami LED, wyświetlaczem 7-segmentowym lub matrycą 8x8."
        ),
        visual_cues_pl="Czarny podłużny układ scalony z 16 srebrnymi nóżkami (po 8 z każdej strony) i półokrągłym wcięciem (notchem) na jednym końcu wskazującym pin 1.",
        voltage="2.0V – 6.0V (działa zarówno na 5V, jak i na 3.3V!)",
        esp32_compatible="W 100% kompatybilny z 3.3V ESP32.",
        pins=(
            PinSpec("Pin 16 (VCC) i Pin 10 (SRCLR/MR)", "power", "Oba podłącz do +5V (lub +3.3V na ESP32) — nie zostawiaj pinu 10 wiszącego!"),
            PinSpec("Pin 8 (GND) i Pin 13 (OE)", "gnd", "Oba podłącz do GND (OE=LOW włącza wyjścia)"),
            PinSpec("Pin 14 (SER / DS)", "digital", "Wejście danych szeregowych -> Arduino D11"),
            PinSpec("Pin 12 (RCLK / ST_CP)", "digital", "Zatrzask (Latch) -> Arduino D8"),
            PinSpec("Pin 11 (SRCLK / SH_CP)", "digital", "Zegar (Clock) -> Arduino D12"),
            PinSpec("Pin 15 (QA) oraz Piny 1..7 (QB..QH)", "digital", "8 wyjść równoległych -> np. przez 8 rezystorów 220Ω do 8 diod LED"),
        ),
        warnings_pl=(
            "Wepnij układ OKRAKIEM nad środkowym rowkiem płytki stykowej! Półokrągłe wcięcie skieruj w górę — wtedy Pin 1 jest u góry po lewej, Pin 8 na dole po lewej, Pin 9 na dole po prawej, a Pin 16 u góry po prawej.",
            "Częsty błąd: zapomnienie o podłączeniu pinu 10 (MR) do +5V i pinu 13 (OE) do GND sprawia, że układ nic nie wyświetla!",
        ),
        project_ideas_pl=("Linijka świetlna 8 diod LED ('Knight Rider') używająca tylko 3 pinów Arduino"),
        poster_cell=(5, 2),
        dominant_hsv_hint="dip16_ic",
    ),
    ComponentSpec(
        id="rtc_ds1302",
        name_pl="Moduł zegara czasu rzeczywistego RTC DS1302 (z baterią CR2032)",
        name_en="DS1302 Real-Time Clock Module",
        category="ic",
        aliases=("rtc", "ds1302", "zegar", "zegar czasu rzeczywistego", "moduł zegara"),
        summary_pl=(
            "Zegar i kalendarz sprzętowy podtrzymywany baterią pastylkową CR2032 — pamięta dokładną godzinę i datę nawet po odłączeniu zasilania Arduino."
        ),
        visual_cues_pl="Zielona lub niebieska płytka PCB z dużym okrągłym czarnym koszykiem na srebrną baterię CR2032, małym srebrnym cylindrycznym kwarcem i 5 pinami (VCC, GND, CLK, DAT, RST).",
        voltage="2.0V – 5.5V",
        esp32_compatible="Tak — zasilaj VCC z 3.3V na ESP32!",
        pins=(
            PinSpec("VCC", "power", "Zasilanie 5V (Uno) lub 3.3V (ESP32)"),
            PinSpec("GND", "gnd", "Masa GND"),
            PinSpec("CLK / SCLK", "digital", "Zegar -> np. Arduino D6"),
            PinSpec("DAT / I/O", "digital", "Linia danych -> np. Arduino D7"),
            PinSpec("RST / CE", "digital", "Chip Enable -> np. Arduino D8"),
        ),
        warnings_pl=("Zwróć uwagę, że DS1302 używa własnego 3-przewodowego interfejsu (CLK, DAT, RST), a nie I2C — użyj biblioteki `ThreeWire` / `RtcDS1302`.",),
        project_ideas_pl=("Zegar biurkowy wyświetlający godzinę i datę na LCD1602"),
        poster_cell=(2, 0),
        dominant_hsv_hint="coin_battery_pcb",
    ),

    # --- PASSIVE COMPONENTS, WIRES & POWER ---
    ComponentSpec(
        id="resistor_220r",
        name_pl="Rezystor 220 Ω (ograniczający prąd diod LED)",
        name_en="220 Ohm Resistor",
        category="power",
        aliases=("rezystor 220", "220 ohm", "220r", "220", "opornik 220", "zestaw rezystorów", "rezystor"),
        summary_pl=(
            "Podstawowy rezystor ochronny do diod LED, wyświetlaczy 7-segmentowych i podświetlenia LCD1602. "
            "Nie ma biegunowości (można wpinać dowolną stroną)."
        ),
        visual_cues_pl=(
            "Mały beżowy lub jasnoniebieski wałeczek na cienkich drucikach z kolorowymi paskami: "
            "4-paskowy (Czerwony-Czerwony-Brązowy-Złoty) lub 5-paskowy 1% (Czerwony-Czerwony-Czarny-Czarny-Brązowy), często na papierowej taśmie opisanej '220R'."
        ),
        voltage="Dowolne w układach 3.3V / 5V (moc 0.25 W)",
        esp32_compatible="Tak.",
        pins=(
            PinSpec("Wyprowadzenie 1", "passive", "Pierwszy koniec rezystora (brak biegunowości)"),
            PinSpec("Wyprowadzenie 2", "passive", "Drugi koniec rezystora (wepnij w inny wiersz płytki niż koniec 1!)"),
        ),
        warnings_pl=("Zegnij druciki o 90° i wepnij w dwa różne wiersze płytki stykowej.",),
        project_ideas_pl=("Obowiązkowy element szeregowy dla każdej diody LED i segmentu wyświetlacza"),
        poster_cell=(6, 2),
        dominant_hsv_hint="resistor_stripes",
    ),
    ComponentSpec(
        id="resistor_1k",
        name_pl="Rezystor 1 kΩ (1000 Ω)",
        name_en="1k Ohm Resistor",
        category="power",
        aliases=("rezystor 1k", "1k", "1k ohm", "1000 ohm", "opornik 1k"),
        summary_pl=(
            "Uniwersalny rezystor 1000 Ω — stosowany na bazę tranzystorów, do delikatniejszego świecenia diod LED (~3 mA przy 5V) oraz w dzielnikach napięcia (np. 5V -> 3.3V razem z 2kΩ)."
        ),
        visual_cues_pl="Wałeczek z paskami: Brązowy-Czarny-Czerwony-Złoty (4 paski) lub Brązowy-Czarny-Czarny-Brązowy-Brązowy (5 pasków, opis '1K' na taśmie).",
        voltage="Moc 0.25 W",
        esp32_compatible="Tak.",
        pins=(
            PinSpec("Wyprowadzenie 1", "passive", "Brak polaryzacji"),
            PinSpec("Wyprowadzenie 2", "passive", "Brak polaryzacji"),
        ),
        poster_cell=(6, 3),
        dominant_hsv_hint="resistor_stripes",
    ),
    ComponentSpec(
        id="resistor_10k",
        name_pl="Rezystor 10 kΩ (podciągający / do dzielników z LDR i czujnikiem płomienia)",
        name_en="10k Ohm Resistor",
        category="power",
        aliases=("rezystor 10k", "10k", "10k rezystor", "opornik 10k"),
        summary_pl=(
            "Rezystor 10 000 Ω — idealny jako rezystor pull-up / pull-down do przycisków oraz jako druga połowa dzielnika napięcia dla fotorezystora GL5528 i czujnika płomieni!"
        ),
        visual_cues_pl="Wałeczek z paskami: Brązowy-Czarny-Pomarańczowy-Złoty (4 paski) lub Brązowy-Czarny-Czarny-Czerwony-Brązowy (5 pasków, opis '10K' na taśmie).",
        voltage="Moc 0.25 W",
        esp32_compatible="Tak.",
        pins=(
            PinSpec("Wyprowadzenie 1", "passive", "Brak polaryzacji"),
            PinSpec("Wyprowadzenie 2", "passive", "Brak polaryzacji"),
        ),
        warnings_pl=("Nie używaj 10kΩ szeregowo ze zwykłą diodą LED, jeśli chcesz jasne światło — przy 10kΩ dioda będzie ledwo widocznie się żarzyć (~0.3 mA).",),
        project_ideas_pl=("Dzielnik napięcia z fotorezystorem GL5528 na wejście A0"),
        poster_cell=(6, 4),
        dominant_hsv_hint="resistor_stripes",
    ),
    ComponentSpec(
        id="jumper_wires_mm",
        name_pl="Przewody połączeniowe męsko-męskie (M-M)",
        name_en="Male-to-Male Jumper Wires",
        category="wire",
        aliases=("przewody męsko-męskie", "kable", "kabelki", "jumper wire", "zworki", "męsko-męskie"),
        summary_pl=(
            "Kolorowe przewody ze sztywnymi szpilkami po obu stronach — służą do łączenia otworów płytki stykowej ze sobą oraz z gniazdami żeńskimi Arduino Uno."
        ),
        visual_cues_pl="Wiązka wielokolorowych elastycznych przewodów z czarnymi okrągłymi/kwadratowymi tulejkami i wystającymi metalowymi szpilkami na obu końcach.",
        voltage="Sygnałowe i zasilające niskiego napięcia (do ~1A)",
        esp32_compatible="Tak (gdy ESP32 jest wpięte w płytkę stykową).",
        pins=(
            PinSpec("Szpilka A -> Szpilka B", "passive", "Dobra praktyka kolorystyczna: CZERWONY = +5V/3.3V, CZARNY/NIEBIESKI = GND, inne kolory = sygnały"),
        ),
        poster_cell=(2, 4),
        dominant_hsv_hint="colorful_wires",
    ),
    ComponentSpec(
        id="jumper_wires_mf",
        name_pl="Przewody połączeniowe męsko-żeńskie (M-Ż / Dupont)",
        name_en="Male-to-Female Dupont Jumper Wires",
        category="wire",
        aliases=("przewody męsko-żeńskie", "dupont", "male to female", "męsko-żeńskie", "taśma dupont"),
        summary_pl=(
            "Przewody mające z jednej strony gniazdo żeńskie (nasuwane na goldpiny modułów takich jak ULN2003, RC522, KY-037, Joystick, RTC lub ESP32), a z drugiej szpilkę męską do płytki stykowej lub Arduino Uno."
        ),
        visual_cues_pl="Płaska kolorowa taśma przewodów z prostokątnymi czarnymi plastikowymi końcówkami Dupont (jedna strona ma dziurkę, druga szpilkę).",
        voltage="Sygnałowe i zasilające do ~1A",
        esp32_compatible="Niezastąpione do wygodnego podłączania ESP32 z płytką stykową bez zajmowania jej szerokości!",
        pins=(PinSpec("Gniazdo żeńskie <-> Szpilka męska", "passive", "Łączy goldpiny modułów z płytką stykową lub gniazdami Arduino Uno"),),
        poster_cell=(3, 0),
        dominant_hsv_hint="ribbon_wires",
    ),
    ComponentSpec(
        id="battery_9v_clip",
        name_pl="Złącze baterii 9V z wtykiem DC 5.5/2.1 mm",
        name_en="9V Battery Snap to DC Barrel Plug",
        category="power",
        aliases=("kabel dc", "gniazdo 9v", "9v battery", "klips 9v", "zasilanie 9v"),
        summary_pl=(
            "Adapter pozwalający zasilić Arduino Uno R3 mobilnie z baterii 9V (6F22) poprzez czarne okrągłe gniazdo DC (wbudowany stabilizator na Arduino obniży 9V do bezpiecznego 5V)."
        ),
        visual_cues_pl="Czarny skórzany/plastikowy klips z dwoma zatrzaskami na baterię 9V, czerwono-czarnym przewodem i okrągłym czarnym wtykiem DC.",
        voltage="9V DC -> wyłącznie do okrągłego gniazda DC lub pinu VIN na Arduino Uno!",
        esp32_compatible="UWAGA: NIE podłączaj 9V bezpośrednio do ESP32 (większość DevKit V1 toleruje na VIN maks. 5–6V lub grzeje stabilizator AMS1117)!",
        pins=(
            PinSpec("Wtyk DC (plus w środku)", "power", "Włóż wyłącznie do okrągłego czarnego gniazda zasilania na Arduino Uno R3"),
        ),
        warnings_pl=("NIGDY nie podłączaj 9V bezpośrednio do szyny +5V płytki stykowej — spalisz czujniki i mikrokontroler!",),
        poster_cell=(7, 2),
        dominant_hsv_hint="black_red_clip",
    ),
    ComponentSpec(
        id="usb_cable_ab",
        name_pl="Przewód USB A -> USB B (do programowania i zasilania Arduino Uno)",
        name_en="50cm USB-A to USB-B Cable",
        category="power",
        aliases=("kabel usb", "przewód połączeniowy", "50cm usb cable", "usb b"),
        summary_pl="Przewód łączący komputer z Arduino Uno R3 — jednocześnie zasila układ napięciem 5V, wgrywa programy i przesyła telemetrię na żywo do naszego Analizera!",
        visual_cues_pl="Niebieski półprzezroczysty (lub szary) gruby kabel USB z płaską wtyczką USB-A z jednej i kwadratową wtyczką 'drukarkową' USB-B z drugiej strony.",
        voltage="5V USB (do 500 mA)",
        esp32_compatible="Do ESP32 użyj kabla micro-USB lub USB-C z liniami danych (nie kabla 'tylko do ładowania').",
        pins=(PinSpec("USB Data + 5V", "power", "Łączy PC z gniazdem USB Arduino Uno R3"),),
        poster_cell=(0, 1),
        dominant_hsv_hint="blue_cable",
    ),
    ComponentSpec(
        id="pin_header_male",
        name_pl="Listwa kołkowa Goldpin męska 1x40 (raster 2.54 mm)",
        name_en="40-Pin 2.54mm Male Pin Header",
        category="accessory",
        aliases=("goldpiny", "goldpin", "goldpiny męskie", "2.54mm pin", "listwa kołkowa"),
        summary_pl=(
            "Listwa 40 szpilek o rastrze 2.54 mm (takim samym jak otwory płytki stykowej), którą można łatwo odłamywać na mniejsze odcinki (np. 16 pinów do wlutowania w ekran LCD1602 lub 8 pinów do czytnika RFID RC522)."
        ),
        visual_cues_pl="Długa czarna plastikowa listewka przebita rzędem 40 błyszczących metalowych szpilek.",
        voltage="Złącze pasywne",
        esp32_compatible="Tak.",
        pins=(PinSpec("Raster 2.54 mm", "mechanical", "Do wlutowania w moduły (LCD1602, RC522) lub jako łącznik gniazd żeńskich z płytką stykową"),),
        poster_cell=(7, 3),
        dominant_hsv_hint="black_pin_strip",
    ),
    ComponentSpec(
        id="resistor_card",
        name_pl="Karta kodów paskowych rezystorów + Organizer",
        name_en="Resistor Color Code Card & Organizer Box",
        category="accessory",
        aliases=("karta rezystorów", "resistor card", "organizer", "pudełko"),
        summary_pl="Ściągawka pomagająca odczytać wartość rezystora w omach na podstawie kolorowych pasków oraz plastikowy organizer z przegródkami na elementy zestawu.",
        visual_cues_pl="Mała laminowana kartonikowa tabela z kolorowymi paskami (czarny=0, brązowy=1, czerwony=2, pomarańczowy=3...) oraz przezroczyste pudełko z przegródkami.",
        voltage="Akcesorium pomocnicze",
        esp32_compatible="Tak.",
        pins=(PinSpec("Tabela barwna", "mechanical", "Pomaga odróżnić 220Ω, 1kΩ i 10kΩ przed wpięciem w płytkę"),),
        poster_cell=(7, 4),
        dominant_hsv_hint="color_chart",
    ),
)


CATALOG_BY_ID: dict[str, ComponentSpec] = {c.id: c for c in COMPONENTS}


def get_component(component_id: str) -> ComponentSpec | None:
    return CATALOG_BY_ID.get(component_id)


def list_components(category: str | None = None) -> list[dict[str, Any]]:
    items = COMPONENTS if not category else tuple(c for c in COMPONENTS if c.category == category)
    return [c.to_dict() for c in items]


def find_components_in_text(text: str) -> list[ComponentSpec]:
    """Match component mentions in Polish or English user messages."""
    lowered = text.lower()
    matched: list[tuple[int, ComponentSpec]] = []
    for comp in COMPONENTS:
        best_len = 0
        candidates = (comp.id.replace("_", " "), comp.name_pl.lower(), comp.name_en.lower(), *comp.aliases)
        for alias in candidates:
            alias_l = alias.lower().strip()
            if len(alias_l) >= 3 and alias_l in lowered:
                best_len = max(best_len, len(alias_l))
        if best_len > 0:
            matched.append((best_len, comp))
    matched.sort(key=lambda item: item[0], reverse=True)
    return [comp for _, comp in matched]


def detect_target_mcu(text: str, default_mcu: str = "arduino_uno_r3") -> str:
    lowered = text.lower()
    if "esp32" in lowered or "esp 32" in lowered or "esp-32" in lowered:
        return "esp32_devkit_v1"
    if "uno" in lowered or "arduino" in lowered:
        return "arduino_uno_r3"
    return default_mcu


def catalog_prompt_digest() -> str:
    """Compact catalog digest injected into Multimodal VLM system prompts."""
    lines = ["DOSTĘPNE ELEMENTY ZESTAWU (używaj dokładnie tych `id`):"]
    for c in COMPONENTS:
        lines.append(f"- `{c.id}`: {c.name_pl} | Wygląd: {c.visual_cues_pl} | Zasilanie: {c.voltage}")
    return "\n".join(lines)
