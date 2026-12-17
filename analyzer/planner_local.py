"""Expert Circuit Planner & Arduino/ESP32 Sketch Generator for all kit components.

Generates deterministic, DRC-validated 830-point breadboard wiring plans (exact hole
coordinates `a1..j63`, power rails `BP+`/`BP-`, wire colors, Polish spoken guidance,
and ready-to-flash `.ino` code) for BOTH Arduino Uno R3 (5V) and ESP32 DevKit V1 (3.3V).

Used directly in offline/local mode and as a validated fallback / reference blueprint
for Ollama, Gemini, and OpenAI multimodal providers.
"""

from __future__ import annotations

from analyzer.breadboard import (
    ComponentPlacement,
    PinPlacement,
    WireStep,
    WiringPlan,
    validate_wiring_plan,
)
from analyzer.catalog import CATALOG_BY_ID, detect_target_mcu, find_components_in_text


def _mcu_pins(mcu: str) -> dict[str, str]:
    """Standard pin mapping helper adapting recipes between Arduino Uno R3 and ESP32."""
    if mcu == "esp32_devkit_v1":
        return {
            "NAME": "ESP32 DevKit V1",
            "VCC_LOGIC": "ESP32:3V3",
            "VCC_5V": "ESP32:VIN",
            "VCC_3V3": "ESP32:3V3",
            "GND": "ESP32:GND",
            "PWM1": "ESP32:GPIO25",
            "PWM2": "ESP32:GPIO26",
            "PWM3": "ESP32:GPIO27",
            "SERVO": "ESP32:GPIO18",
            "DIG1": "ESP32:GPIO4",
            "DIG2": "ESP32:GPIO16",
            "DIG3": "ESP32:GPIO17",
            "DIG4": "ESP32:GPIO5",
            "ADC0": "ESP32:GPIO34",
            "ADC1": "ESP32:GPIO35",
            "SPI_SS": "ESP32:GPIO5",
            "SPI_SCK": "ESP32:GPIO18",
            "SPI_MOSI": "ESP32:GPIO23",
            "SPI_MISO": "ESP32:GPIO19",
            "SPI_RST": "ESP32:GPIO22",
            "ADC_MAX": "4095",
            "VREF": "3.3",
            "PWM_PIN_NUM": "25",
            "DIG1_NUM": "4",
            "ADC0_NUM": "34",
        }
    return {
        "NAME": "Arduino Uno R3",
        "VCC_LOGIC": "UNO:5V",
        "VCC_5V": "UNO:5V",
        "VCC_3V3": "UNO:3.3V",
        "GND": "UNO:GND",
        "PWM1": "UNO:D9",
        "PWM2": "UNO:D10",
        "PWM3": "UNO:D11",
        "SERVO": "UNO:D9",
        "DIG1": "UNO:D2",
        "DIG2": "UNO:D7",
        "DIG3": "UNO:D8",
        "DIG4": "UNO:D12",
        "ADC0": "UNO:A0",
        "ADC1": "UNO:A1",
        "SPI_SS": "UNO:D10",
        "SPI_SCK": "UNO:D13",
        "SPI_MOSI": "UNO:D11",
        "SPI_MISO": "UNO:D12",
        "SPI_RST": "UNO:D9",
        "ADC_MAX": "1023",
        "VREF": "5.0",
        "PWM_PIN_NUM": "9",
        "DIG1_NUM": "2",
        "ADC0_NUM": "A0",
    }


def build_wiring_plan(
    user_goal: str,
    primary_component_id: str | None = None,
    mcu: str | None = None,
) -> WiringPlan:
    """Create a complete, electrically validated 830-breadboard wiring plan."""
    target_mcu = mcu or detect_target_mcu(user_goal, "arduino_uno_r3")
    p = _mcu_pins(target_mcu)

    mentioned = [c.id for c in find_components_in_text(user_goal)]
    if primary_component_id and primary_component_id in CATALOG_BY_ID:
        if primary_component_id not in mentioned:
            mentioned.insert(0, primary_component_id)

    comp_set = set(mentioned)
    primary = mentioned[0] if mentioned else (primary_component_id or "led_green")

    # --- MULTI-COMPONENT COMBO RECIPES ---
    # 1. Potentiometer + LED (exact setup from user's desk photo!)
    if "potentiometer_10k" in comp_set and (
        comp_set & {"led_green", "led_red", "led_yellow"}
    ):
        led_id = next(
            cid for cid in mentioned if cid in ("led_green", "led_red", "led_yellow")
        )
        led_spec = CATALOG_BY_ID[led_id]
        plan = WiringPlan(
            title_pl=f"Sterowanie jasnością: {led_spec.name_pl} + Potencjometr 10k ({p['NAME']})",
            mcu=target_mcu,
            summary_pl=(
                f"Układ odczytuje napięcie z suwaka potencjometru 10kΩ na wejściu {p['ADC0']} "
                f"i płynnie reguluje jasność diody ({led_spec.name_pl}) sygnałem PWM na pinie {p['PWM1']}."
            ),
            spoken_intro_pl=(
                f"O, świetny pomysł! Połączymy potencjometr 10 kilo-omów i element {led_spec.name_pl} na płytce stykowej z {p['NAME']}. "
                "Najpierw podłączymy wspólną szynę zasilania i masy, potem trzy nóżki potencjometru w osobne rzędy, a na końcu diodę przez rezystor ochronny 220 omów."
            ),
            placements=[
                ComponentPlacement(
                    component_id="potentiometer_10k",
                    label="Potencjometr 10kΩ",
                    value="10kΩ",
                    pins=[
                        PinPlacement("1: GND (lewa)", "e52"),
                        PinPlacement("2: Suwak (środek)", "e54"),
                        PinPlacement("3: VCC (prawa)", "e56"),
                    ],
                ),
                ComponentPlacement(
                    component_id=led_id,
                    label=led_spec.name_pl,
                    pins=[
                        PinPlacement("Anoda (+) dłuższa", "e15"),
                        PinPlacement("Katoda (-) krótsza", "e16"),
                    ],
                ),
                ComponentPlacement(
                    component_id="resistor_220r",
                    label="Rezystor 220Ω",
                    value="220Ω",
                    pins=[
                        PinPlacement("Nóżka 1", "f15"),
                        PinPlacement("Nóżka 2", "b15"),
                    ],
                ),
            ],
            wires=[
                WireStep(1, p["VCC_LOGIC"], "BP+2", "red", f"Podłącz zasilanie {p['VCC_LOGIC']} do dolnej czerwonej szyny '+' (otwór BP+2).", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz masę {p['GND']} do dolnej niebieskiej szyny '-' (otwór BP-2).", "gnd"),
                WireStep(3, "a52", "BP-52", "black", "Połącz lewą nóżkę potencjometru (rząd 52, otwór a52) z niebieską szyną masy '-'.", "gnd"),
                WireStep(4, "a56", "BP+56", "red", "Połącz prawą nóżkę potencjometru (rząd 56, otwór a56) z czerwoną szyną zasilania '+'.", "power"),
                WireStep(5, "a54", p["ADC0"], "yellow", f"Połącz środkową nóżkę potencjometru (otwór a54) z wejściem analogowym {p['ADC0']}.", "signal"),
                WireStep(6, "j15", p["PWM1"], "green", f"Podłącz pin PWM {p['PWM1']} do rzędu f15–j15 (otwór j15), skąd prąd przejdzie przez rezystor 220Ω na anodę (+) diody w e15.", "signal"),
                WireStep(7, "a16", "BP-16", "blue", "Połącz katodę (-) diody LED (krótsza nóżka, otwór a16) z niebieską szyną masy '-'.", "gnd"),
            ],
            arduino_code=(
                f"// Regulacja jasności diody LED potencjometrem 10k ({p['NAME']})\n"
                f"const int PIN_POT = {p['ADC0_NUM']};\n"
                f"const int PIN_LED = {p['PWM_PIN_NUM']};\n\n"
                "void setup() {\n"
                "  Serial.begin(115200);\n"
                "  pinMode(PIN_LED, OUTPUT);\n"
                "}\n\n"
                "void loop() {\n"
                "  int raw = analogRead(PIN_POT);\n"
                f"  int pwm = map(raw, 0, {p['ADC_MAX']}, 0, 255);\n"
                "  analogWrite(PIN_LED, pwm);\n"
                "  Serial.print(\"Potencjometr: \"); Serial.print(raw);\n"
                "  Serial.print(\" -> Jasnosc PWM: \"); Serial.println(pwm);\n"
                "  delay(40);\n"
                "}\n"
            ),
            notes_pl=[
                "Rezystor 220Ω przeskakuje nad środkowym rowkiem (f15 -> b15), dzięki czemu prąd musi przez niego przepłynąć zanim trafi do anody diody w e15.",
                "Na ESP32 potencjometr zasilany jest z 3V3, więc napięcie na GPIO 34 nigdy nie przekroczy bezpiecznego progu 3.3V.",
            ],
        )
        return validate_wiring_plan(plan)

    # 2. RFID RC522 + Servo SG90 (+ optional Green LED) access lock
    if "rfid_rc522" in comp_set and "servo_sg90" in comp_set:
        plan = WiringPlan(
            title_pl=f"Zamek zbliżeniowy RFID RC522 + Serwo SG90 ({p['NAME']})",
            mcu=target_mcu,
            summary_pl=(
                "Po zbliżeniu karty lub breloka RFID do czytnika RC522 (zasilanego bezpiecznie z 3.3V!), "
                "mikrokontroler otwiera ramię serwa SG90 do pozycji 90° na 3 sekundy."
            ),
            spoken_intro_pl=(
                f"Budujemy inteligentny zamek RFID z serwem SG90 na {p['NAME']}! "
                "Bardzo ważne: czytnik RC522 zasilamy wyłącznie z pinu 3.3 wolta, natomiast serwo SG90 zasilamy z 5 woltów."
            ),
            placements=[
                ComponentPlacement(
                    component_id="rfid_rc522",
                    label="Czytnik RFID RC522",
                    pins=[
                        PinPlacement("SDA(SS)", "e20"),
                        PinPlacement("SCK", "e21"),
                        PinPlacement("MOSI", "e22"),
                        PinPlacement("MISO", "e23"),
                        PinPlacement("GND", "e25"),
                        PinPlacement("RST", "e26"),
                        PinPlacement("3.3V", "e27"),
                    ],
                ),
                ComponentPlacement(
                    component_id="servo_sg90",
                    label="Serwo SG90",
                    pins=[
                        PinPlacement("Brązowy (GND)", "f40"),
                        PinPlacement("Czerwony (5V)", "f41"),
                        PinPlacement("Pomarańczowy (PWM)", "f42"),
                    ],
                ),
            ],
            wires=[
                WireStep(1, p["GND"], "BP-2", "black", f"Połącz {p['GND']} z niebieską szyną masy '-' (BP-2).", "gnd"),
                WireStep(2, p["VCC_3V3"], "a27", "orange", f"KRYTYCZNE: Połącz pin {p['VCC_3V3']} bezpośrednio z pinem 3.3V czytnika RC522 (a27). Nigdy 5V!", "power"),
                WireStep(3, "a25", "BP-25", "black", "Połącz GND czytnika RC522 (a25) z szyną masy '-'.", "gnd"),
                WireStep(4, "a20", p["SPI_SS"], "yellow", f"Połącz SDA (SS) czytnika RC522 (a20) z {p['SPI_SS']}.", "signal"),
                WireStep(5, "a21", p["SPI_SCK"], "blue", f"Połącz SCK czytnika RC522 (a21) z {p['SPI_SCK']}.", "signal"),
                WireStep(6, "a22", p["SPI_MOSI"], "green", f"Połącz MOSI czytnika RC522 (a22) z {p['SPI_MOSI']}.", "signal"),
                WireStep(7, "a23", p["SPI_MISO"], "white", f"Połącz MISO czytnika RC522 (a23) z {p['SPI_MISO']}.", "signal"),
                WireStep(8, "a26", p["SPI_RST"], "purple", f"Połącz RST czytnika RC522 (a26) z {p['SPI_RST']}.", "signal"),
                WireStep(9, "j40", "BP-40", "black", "Podłącz brązowy przewód serwa SG90 (j40) do szyny masy '-'.", "gnd"),
                WireStep(10, "j41", p["VCC_5V"], "red", f"Podłącz czerwony przewód serwa SG90 (j41) do zasilania 5V ({p['VCC_5V']}).", "power"),
                WireStep(11, "j42", "UNO:D6" if target_mcu == "arduino_uno_r3" else "ESP32:GPIO25", "orange", "Podłącz pomarańczowy przewód sygnałowy serwa (j42) do pinu PWM (D6 na Uno / GPIO25 na ESP32).", "signal"),
            ],
            arduino_code=(
                "#include <SPI.h>\n#include <MFRC522.h>\n#include <Servo.h>\n\n"
                f"#define SS_PIN  {10 if target_mcu == 'arduino_uno_r3' else 5}\n"
                f"#define RST_PIN {9 if target_mcu == 'arduino_uno_r3' else 22}\n"
                f"#define SERVO_PIN {6 if target_mcu == 'arduino_uno_r3' else 25}\n\n"
                "MFRC522 rfid(SS_PIN, RST_PIN);\nServo zamek;\n\n"
                "void setup() {\n"
                "  Serial.begin(115200);\n  SPI.begin();\n  rfid.PCD_Init();\n"
                "  zamek.attach(SERVO_PIN);\n  zamek.write(0);\n"
                "  Serial.println(\"Zbliz karte lub brelok RFID...\");\n}\n\n"
                "void loop() {\n"
                "  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return;\n"
                "  Serial.print(\"Wykryto UID karty!\");\n"
                "  zamek.write(90);\n  delay(3000);\n  zamek.write(0);\n"
                "  rfid.PICC_HaltA();\n}\n"
            ),
            notes_pl=[
                "Zwróć szczególną uwagę, że czytnik RC522 bierze zasilanie z 3.3V, natomiast serwo SG90 potrzebuje 5V (masę GND mają wspólną).",
            ],
        )
        return validate_wiring_plan(plan)

    # 3. DHT11 + LCD1602 weather station
    if "dht11_module" in comp_set and "lcd_1602" in comp_set:
        plan = WiringPlan(
            title_pl=f"Stacja pogodowa: DHT11 + Wyświetlacz LCD1602 ({p['NAME']})",
            mcu=target_mcu,
            summary_pl="Odczyt temperatury i wilgotności z modułu DHT11 z wyświetlaniem na żywo na ekranie LCD 2x16 znaków (kontrast regulowany potencjometrem 10kΩ).",
            spoken_intro_pl=f"Zbudujemy stację pogodową z czujnikiem DHT11 i ekranem LCD 1602 na {p['NAME']}. Pamiętaj o potencjometrze 10k na trzecim pinie V0 ekranu do ustawienia kontrastu liter!",
            placements=[
                ComponentPlacement(
                    component_id="lcd_1602",
                    label="LCD 1602 (piny 1..16 w e10..e25)",
                    pins=[
                        PinPlacement("1:VSS", "e10"),
                        PinPlacement("2:VDD", "e11"),
                        PinPlacement("3:V0", "e12"),
                        PinPlacement("4:RS", "e13"),
                        PinPlacement("5:RW", "e14"),
                        PinPlacement("6:E", "e15"),
                        PinPlacement("11:D4", "e20"),
                        PinPlacement("12:D5", "e21"),
                        PinPlacement("13:D6", "e22"),
                        PinPlacement("14:D7", "e23"),
                        PinPlacement("15:A", "e24"),
                        PinPlacement("16:K", "e25"),
                    ],
                ),
                ComponentPlacement(
                    component_id="potentiometer_10k",
                    label="Potencjometr kontrastu 10kΩ",
                    value="10kΩ",
                    pins=[
                        PinPlacement("1:GND", "f32"),
                        PinPlacement("2:Suwak V0", "f34"),
                        PinPlacement("3:5V", "f36"),
                    ],
                ),
                ComponentPlacement(
                    component_id="resistor_220r",
                    label="Rezystor podświetlenia 220Ω",
                    value="220Ω",
                    pins=[PinPlacement("1", "a24"), PinPlacement("2", "BP+24")],
                ),
                ComponentPlacement(
                    component_id="dht11_module",
                    label="Moduł DHT11",
                    pins=[
                        PinPlacement("VCC(+)", "e48"),
                        PinPlacement("DATA(out)", "e49"),
                        PinPlacement("GND(-)", "e50"),
                    ],
                ),
            ],
            wires=[
                WireStep(1, p["VCC_5V"], "BP+2", "red", f"Podłącz 5V ({p['VCC_5V']}) do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz masę ({p['GND']}) do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "a10", "BP-10", "black", "LCD pin 1 (VSS) -> szyna masy '-'.", "gnd"),
                WireStep(4, "a11", "BP+11", "red", "LCD pin 2 (VDD) -> szyna +5V.", "power"),
                WireStep(5, "a14", "BP-14", "black", "LCD pin 5 (RW) -> szyna masy '-' (tryb zapisu).", "gnd"),
                WireStep(6, "a25", "BP-25", "black", "LCD pin 16 (K - minus podświetlenia) -> szyna masy '-'. (Pin 15 idzie przez rezystor 220Ω do +5V).", "gnd"),
                WireStep(7, "j32", "BP-32", "black", "Potencjometr 10k skrajny pin (j32) -> szyna masy '-'.", "gnd"),
                WireStep(8, "j36", "BP+36", "red", "Potencjometr 10k drugi skrajny pin (j36) -> szyna +5V.", "power"),
                WireStep(9, "j34", "a12", "yellow", "Środkowy pin potencjometru (j34) -> LCD pin 3 (V0 kontrast, a12).", "signal"),
                WireStep(10, "a13", "UNO:D12" if target_mcu == "arduino_uno_r3" else "ESP32:GPIO19", "blue", "LCD pin 4 (RS) -> D12 (Uno) / GPIO19 (ESP32).", "signal"),
                WireStep(11, "a15", "UNO:D11" if target_mcu == "arduino_uno_r3" else "ESP32:GPIO23", "green", "LCD pin 6 (E) -> D11 (Uno) / GPIO23 (ESP32).", "signal"),
                WireStep(12, "a20", "UNO:D5" if target_mcu == "arduino_uno_r3" else "ESP32:GPIO18", "orange", "LCD D4..D7 (a20..a23) -> piny D5, D4, D3, D2 (Uno) lub GPIO 18, 17, 16, 15 (ESP32).", "signal"),
                WireStep(13, "a48", p["VCC_LOGIC"], "red", f"DHT11 VCC (a48) -> {p['VCC_LOGIC']}.", "power"),
                WireStep(14, "a49", "UNO:D8" if target_mcu == "arduino_uno_r3" else "ESP32:GPIO4", "yellow", "DHT11 DATA (a49) -> D8 (Uno) / GPIO4 (ESP32).", "signal"),
                WireStep(15, "a50", "BP-50", "black", "DHT11 GND (a50) -> szyna masy '-'.", "gnd"),
            ],
            arduino_code=(
                "#include <LiquidCrystal.h>\n#include <DHT.h>\n\n"
                + (
                    "LiquidCrystal lcd(12, 11, 5, 4, 3, 2);\n#define DHTPIN 8\n"
                    if target_mcu == "arduino_uno_r3"
                    else "LiquidCrystal lcd(19, 23, 18, 17, 16, 15);\n#define DHTPIN 4\n"
                )
                + "DHT dht(DHTPIN, DHT11);\n\n"
                "void setup() {\n  lcd.begin(16, 2);\n  dht.begin();\n  lcd.print(\"Stacja Pogodowa\");\n}\n\n"
                "void loop() {\n  delay(2000);\n  float h = dht.readHumidity();\n  float t = dht.readTemperature();\n"
                "  lcd.setCursor(0, 1);\n  lcd.print(\"T:\"); lcd.print(t, 1);\n  lcd.print(\"C H:\"); lcd.print(h, 0); lcd.print(\"%  \");\n}\n"
            ),
            notes_pl=["Po włączeniu zasilania pokręć potencjometrem 10kΩ, aż na ekranie LCD wyraźnie pojawią się białe napisy."],
        )
        return validate_wiring_plan(plan)

    # --- SINGLE-COMPONENT RECIPES COVERING EVERY KIT ELEMENT ---
    return _build_single_component_plan(primary, target_mcu, p, user_goal)


def _build_single_component_plan(
    comp_id: str,
    mcu: str,
    p: dict[str, str],
    user_goal: str,
) -> WiringPlan:
    spec = CATALOG_BY_ID.get(comp_id, CATALOG_BY_ID["led_green"])

    # LEDs (Red / Yellow / Green)
    if comp_id in ("led_red", "led_yellow", "led_green") or comp_id.startswith("resistor_"):
        led_id = comp_id if comp_id.startswith("led_") else "led_red"
        led_spec = CATALOG_BY_ID[led_id]
        plan = WiringPlan(
            title_pl=f"Podłączenie {led_spec.name_pl} z rezystorem 220Ω ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Bezpieczne sterowanie diodą ({led_spec.name_pl}) z pinu {p['PWM1']} poprzez szeregowy rezystor ograniczający prąd 220Ω.",
            spoken_intro_pl=(
                f"O, spoko! To jest {spec.name_pl}. Żeby bezpiecznie podłączyć diodę na płytce stykowej do {p['NAME']}, "
                f"wpinamy jej dwie nóżki w dwa sąsiednie wiersze, dajemy szeregowo rezystor 220 omów do pinu {p['PWM1']}, a krótszą nóżkę łączymy z masą GND."
            ),
            placements=[
                ComponentPlacement(
                    component_id=led_id,
                    label=led_spec.name_pl,
                    pins=[
                        PinPlacement("Anoda (+) dłuższa", "e12"),
                        PinPlacement("Katoda (-) krótsza", "e13"),
                    ],
                ),
                ComponentPlacement(
                    component_id="resistor_220r",
                    label="Rezystor 220Ω",
                    value="220Ω",
                    pins=[PinPlacement("Nóżka 1", "f12"), PinPlacement("Nóżka 2", "b12")],
                ),
            ],
            wires=[
                WireStep(1, p["GND"], "BP-2", "black", f"Połącz pin masy {p['GND']} z niebieską szyną '-' na dole płytki stykowej (BP-2).", "gnd"),
                WireStep(2, p["PWM1"], "j12", "green", f"Poprowadź przewód sygnałowy z pinu {p['PWM1']} do otworu j12 (przed rezystorem 220Ω).", "signal"),
                WireStep(3, "a13", "BP-13", "blue", "Połącz krótszą nóżkę diody (katodę w rzędzie 13, otwór a13) z niebieską szyną masy '-'.", "gnd"),
            ],
            arduino_code=(
                f"// Miganie i płynne rozjaśnianie PWM: {led_spec.name_pl}\n"
                f"const int LED_PIN = {p['PWM_PIN_NUM']};\n\n"
                "void setup() {\n  pinMode(LED_PIN, OUTPUT);\n}\n\n"
                "void loop() {\n"
                "  for (int b = 0; b <= 255; b += 5) { analogWrite(LED_PIN, b); delay(15); }\n"
                "  for (int b = 255; b >= 0; b -= 5) { analogWrite(LED_PIN, b); delay(15); }\n"
                "}\n"
            ),
            notes_pl=[
                "Dłuższa nóżka diody (anoda +) jest w e12, a krótsza (katoda -) w e13 — są w osobnych rzędach, więc się nie zwierają.",
            ],
        )
        return validate_wiring_plan(plan)

    if comp_id == "rgb_led":
        plan = WiringPlan(
            title_pl=f"Mieszanie barw na diodzie / module LED RGB ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Sterowanie trzema kanałami R, G, B za pomocą 3 wyjść PWM ({p['PWM1']}, {p['PWM2']}, {p['PWM3']}) przez rezystory 220Ω.",
            spoken_intro_pl=f"O, spoko! To jest {spec.name_pl}. Wpinamy jej cztery nóżki w cztery kolejne rzędy płytki stykowej od 20 do 23 i łączymy kanały R, G, B przez rezystory 220 omów do trzech pinów PWM.",
            placements=[
                ComponentPlacement(
                    component_id="rgb_led",
                    label="Dioda / Moduł RGB",
                    pins=[
                        PinPlacement("GND (-)", "e20"),
                        PinPlacement("R (Czerwony)", "e21"),
                        PinPlacement("G (Zielony)", "e22"),
                        PinPlacement("B (Niebieski)", "e23"),
                    ],
                ),
                ComponentPlacement("resistor_220r", "Rezystor R 220Ω", [PinPlacement("1", "b21"), PinPlacement("2", "f21")], "220Ω"),
                ComponentPlacement("resistor_220r", "Rezystor G 220Ω", [PinPlacement("1", "b22"), PinPlacement("2", "f22")], "220Ω"),
                ComponentPlacement("resistor_220r", "Rezystor B 220Ω", [PinPlacement("1", "b23"), PinPlacement("2", "f23")], "220Ω"),
            ],
            wires=[
                WireStep(1, p["GND"], "BP-2", "black", f"Połącz {p['GND']} z niebieską szyną masy '-'.", "gnd"),
                WireStep(2, "a20", "BP-20", "black", "Wspólną katodę '-' diody RGB (a20) połącz z szyną masy '-'.", "gnd"),
                WireStep(3, "j21", p["PWM1"], "red", f"Kanał R po rezystorze (j21) połącz z {p['PWM1']}.", "signal"),
                WireStep(4, "j22", p["PWM2"], "green", f"Kanał G po rezystorze (j22) połącz z {p['PWM2']}.", "signal"),
                WireStep(5, "j23", p["PWM3"], "blue", f"Kanał B po rezystorze (j23) połącz z {p['PWM3']}.", "signal"),
            ],
            arduino_code=(
                f"const int R_PIN = {9 if mcu == 'arduino_uno_r3' else 25};\n"
                f"const int G_PIN = {10 if mcu == 'arduino_uno_r3' else 26};\n"
                f"const int B_PIN = {11 if mcu == 'arduino_uno_r3' else 27};\n\n"
                "void setColor(int r, int g, int b) {\n"
                "  analogWrite(R_PIN, r); analogWrite(G_PIN, g); analogWrite(B_PIN, b);\n}\n\n"
                "void setup() { pinMode(R_PIN, OUTPUT); pinMode(G_PIN, OUTPUT); pinMode(B_PIN, OUTPUT); }\n"
                "void loop() {\n"
                "  setColor(255, 0, 0); delay(600);\n"
                "  setColor(0, 255, 0); delay(600);\n"
                "  setColor(0, 0, 255); delay(600);\n"
                "  setColor(255, 180, 0); delay(600);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "dht11_module":
        plan = WiringPlan(
            title_pl=f"Pomiar temperatury i wilgotności DHT11 ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Odczyt cyfrowy czujnika DHT11 podłączonego do pinu {p['DIG1']} i zasilanego z {p['VCC_LOGIC']}.",
            spoken_intro_pl=f"O, spoko — to jest moduł czujnika temperatury i wilgotności DHT11! Wepnij go w trzy sąsiednie wiersze płytki stykowej i podłącz plus do zasilania, minus do masy, a środkowy lub opisany out sygnał do pinu {p['DIG1']}.",
            placements=[
                ComponentPlacement(
                    component_id="dht11_module",
                    label="Moduł DHT11",
                    pins=[
                        PinPlacement("VCC (+)", "e20"),
                        PinPlacement("DATA (OUT/S)", "e21"),
                        PinPlacement("GND (-)", "e22"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["VCC_LOGIC"], "BP+2", "red", f"Podłącz zasilanie {p['VCC_LOGIC']} do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz masę {p['GND']} do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "a20", "BP+20", "red", "Połącz pin '+' modułu DHT11 (a20) z czerwoną szyną zasilania '+'.", "power"),
                WireStep(4, "a21", p["DIG1"], "yellow", f"Połącz pin sygnałowy OUT/DATA (a21) z pinem cyfrowym {p['DIG1']}.", "signal"),
                WireStep(5, "a22", "BP-22", "black", "Połącz pin '-' modułu DHT11 (a22) z niebieską szyną masy '-'.", "gnd"),
            ],
            arduino_code=(
                "#include <DHT.h>\n"
                f"#define DHTPIN {p['DIG1_NUM']}\n"
                "#define DHTTYPE DHT11\nDHT dht(DHTPIN, DHTTYPE);\n\n"
                "void setup() { Serial.begin(115200); dht.begin(); }\n"
                "void loop() {\n  delay(2000);\n"
                "  float h = dht.readHumidity();\n  float t = dht.readTemperature();\n"
                "  Serial.print(\"Wilgotnosc: \"); Serial.print(h);\n"
                "  Serial.print(\"%  Temperatura: \"); Serial.print(t); Serial.println(\" C\");\n}\n"
            ),
            notes_pl=["Przed włączeniem zerknij na nadruk przy nóżkach swojego DHT11 (+ / out / -), bo część modułów ma pin sygnałowy z lewej, a część na środku."],
        )
        return validate_wiring_plan(plan)

    if comp_id == "potentiometer_10k":
        plan = WiringPlan(
            title_pl=f"Odczyt analogowy potencjometru 10kΩ ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Pomiar napięcia regulowanego pokrętłem potencjometru 10kΩ od 0V do {p['VREF']}V na wejściu {p['ADC0']}.",
            spoken_intro_pl=f"O, spoko! Pokazujesz potencjometr obrotowy 10 kilo-omów. Wpinamy jego trzy nóżki w osobne rzędy płytki stykowej: skrajne dajemy do zasilania i masy, a środkowy suwak prosto na wejście analogowe {p['ADC0']}.",
            placements=[
                ComponentPlacement(
                    component_id="potentiometer_10k",
                    label="Potencjometr 10kΩ",
                    value="10kΩ",
                    pins=[
                        PinPlacement("1: Lewe wyprowadzenie", "e30"),
                        PinPlacement("2: Środkowy suwak", "e32"),
                        PinPlacement("3: Prawe wyprowadzenie", "e34"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["VCC_LOGIC"], "BP+2", "red", f"Podłącz {p['VCC_LOGIC']} do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz {p['GND']} do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "a30", "BP-30", "black", "Lewą nóżkę potencjometru (a30) połącz z niebieską szyną masy '-'.", "gnd"),
                WireStep(4, "a34", "BP+34", "red", "Prawą nóżkę potencjometru (a34) połącz z czerwoną szyną '+'.", "power"),
                WireStep(5, "a32", p["ADC0"], "yellow", f"Środkową nóżkę potencjometru (a32) połącz z wejściem analogowym {p['ADC0']}.", "signal"),
            ],
            arduino_code=(
                f"const int POT_PIN = {p['ADC0_NUM']};\n\n"
                "void setup() { Serial.begin(115200); }\n"
                "void loop() {\n"
                "  int raw = analogRead(POT_PIN);\n"
                f"  float volts = raw * ({p['VREF']} / {p['ADC_MAX']}.0);\n"
                "  Serial.print(\"ADC: \"); Serial.print(raw);\n"
                "  Serial.print(\"  Napiecie: \"); Serial.print(volts, 2); Serial.println(\" V\");\n"
                "  delay(100);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id in ("photoresistor_5528", "flame_sensor"):
        is_flame = comp_id == "flame_sensor"
        plan = WiringPlan(
            title_pl=f"Dzielnik pomiarowy: {spec.name_pl} + Rezystor 10kΩ ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Układ dzielnika napięcia z rezystorem 10kΩ podłączony do wejścia analogowego {p['ADC0']}.",
            spoken_intro_pl=(
                f"O, spoko! To jest {spec.name_pl}. Żeby mikrokontroler widział zmiany światła na wejściu analogowym {p['ADC0']}, "
                "łączymy go na płytce stykowej w dzielnik napięcia razem z rezystorem 10 kilo-omów do masy."
            ),
            placements=[
                ComponentPlacement(
                    component_id=comp_id,
                    label=spec.name_pl,
                    pins=[
                        PinPlacement("Katoda (krótsza) do +" if is_flame else "Nóżka 1", "e18"),
                        PinPlacement("Anoda (dłuższa) pomiar" if is_flame else "Nóżka 2 (pomiar)", "e20"),
                    ],
                ),
                ComponentPlacement(
                    component_id="resistor_10k",
                    label="Rezystor 10kΩ (dzielnik do GND)",
                    value="10kΩ",
                    pins=[PinPlacement("Nóżka 1", "c20"), PinPlacement("Nóżka 2", "BP-20")],
                ),
            ],
            wires=[
                WireStep(1, p["VCC_LOGIC"], "BP+2", "red", f"Podłącz {p['VCC_LOGIC']} do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz {p['GND']} do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "a18", "BP+18", "red", f"Pierwszą nóżkę elementu (a18) połącz z czerwoną szyną '+'.", "power"),
                WireStep(4, "a20", p["ADC0"], "yellow", f"Wspólny rząd czujnika i rezystora 10kΩ (otwór a20) połącz z wejściem analogowym {p['ADC0']}.", "signal"),
            ],
            arduino_code=(
                f"const int SENSOR_PIN = {p['ADC0_NUM']};\n\n"
                "void setup() { Serial.begin(115200); }\n"
                "void loop() {\n"
                "  int val = analogRead(SENSOR_PIN);\n"
                "  Serial.print(\"Poziom sygnalu: \"); Serial.println(val);\n"
                "  delay(150);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "lm35dz":
        plan = WiringPlan(
            title_pl=f"Termometr analogowy LM35DZ ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Pomiar temperatury 10 mV/°C z czujnika LM35DZ na wejściu analogowym {p['ADC0']}.",
            spoken_intro_pl=(
                "O, spoko! To jest analogowy czujnik temperatury LM35DZ. Skieruj płaską ściankę z napisem do siebie: "
                f"lewa nóżka idzie do 5 woltów, środkowa do wejścia analogowego {p['ADC0']}, a prawa do masy GND. Nie pomyl stron zasilania!"
            ),
            placements=[
                ComponentPlacement(
                    component_id="lm35dz",
                    label="LM35DZ (płaskim przodem do siebie)",
                    pins=[
                        PinPlacement("1: +Vs (lewa)", "e24"),
                        PinPlacement("2: Vout (środkowa)", "e25"),
                        PinPlacement("3: GND (prawa)", "e26"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["VCC_5V"], "BP+2", "red", f"Podłącz 5V ({p['VCC_5V']}) do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz {p['GND']} do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "a24", "BP+24", "red", "Lewą nóżkę LM35 (+Vs, a24) połącz z czerwoną szyną +5V.", "power"),
                WireStep(4, "a25", p["ADC0"], "yellow", f"Środkową nóżkę LM35 (Vout, a25) połącz z pinem {p['ADC0']}.", "signal"),
                WireStep(5, "a26", "BP-26", "black", "Prawą nóżkę LM35 (GND, a26) połącz z niebieską szyną masy '-'.", "gnd"),
            ],
            arduino_code=(
                f"const int LM35_PIN = {p['ADC0_NUM']};\n\n"
                "void setup() { Serial.begin(115200); }\n"
                "void loop() {\n"
                "  int raw = analogRead(LM35_PIN);\n"
                f"  float mv = raw * ({p['VREF']} * 1000.0 / {p['ADC_MAX']}.0);\n"
                "  float tempC = mv / 10.0;\n"
                "  Serial.print(\"Temperatura: \"); Serial.print(tempC, 1); Serial.println(\" C\");\n"
                "  delay(500);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id in ("tact_switch", "button_cap", "tilt_vibration_sw"):
        actual_id = "tilt_vibration_sw" if comp_id == "tilt_vibration_sw" else "tact_switch"
        plan = WiringPlan(
            title_pl=f"Odczyt cyfrowy z podciąganiem INPUT_PULLUP: {CATALOG_BY_ID[actual_id].name_pl} ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Podłączenie styku między pinem cyfrowym {p['DIG1']} (z wewnętrznym rezystorem `INPUT_PULLUP`) a masą GND.",
            spoken_intro_pl=(
                f"O, spoko! To jest {spec.name_pl}. Najprościej podłączyć go bez żadnych dodatkowych rezystorów: "
                f"wpinamy go okrakiem nad środkowym rowkiem płytki, jedną nóżkę dajemy do pinu {p['DIG1']}, a przekątną do masy GND."
            ),
            placements=[
                ComponentPlacement(
                    component_id=actual_id,
                    label=CATALOG_BY_ID[actual_id].name_pl,
                    pins=[
                        PinPlacement("Styk A", "e18"),
                        PinPlacement("Styk B", "f20"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["GND"], "BP-2", "black", f"Połącz {p['GND']} z niebieską szyną '-'.", "gnd"),
                WireStep(2, "a18", p["DIG1"], "yellow", f"Połącz pierwszy styk (a18) z pinem cyfrowym {p['DIG1']}.", "signal"),
                WireStep(3, "j20", "BP-20", "black", "Połącz drugi styk po przekątnej (j20) z niebieską szyną masy '-'.", "gnd"),
            ],
            arduino_code=(
                f"const int BTN_PIN = {p['DIG1_NUM']};\n\n"
                "void setup() {\n  Serial.begin(115200);\n  pinMode(BTN_PIN, INPUT_PULLUP);\n  pinMode(LED_BUILTIN, OUTPUT);\n}\n\n"
                "void loop() {\n  bool pressed = (digitalRead(BTN_PIN) == LOW);\n"
                "  digitalWrite(LED_BUILTIN, pressed ? HIGH : LOW);\n"
                "  if (pressed) { Serial.println(\"Wykryto zwarcie styku!\"); delay(150); }\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id in ("buzzer_active", "buzzer_passive"):
        is_passive = comp_id == "buzzer_passive"
        plan = WiringPlan(
            title_pl=f"Sygnalizacja dźwiękowa: {spec.name_pl} ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Sterowanie elementem {spec.name_pl} z pinu {p['PWM1']} oraz masy GND.",
            spoken_intro_pl=(
                f"O, spoko! To jest {spec.name_pl}. Zwróć uwagę na znak plusa na obudowie i dłuższą nóżkę: "
                f"plus wpinamy w rząd połączony z pinem {p['PWM1']}, a krótszą nóżkę minusową w osobny rząd do masy GND."
            ),
            placements=[
                ComponentPlacement(
                    component_id=comp_id,
                    label=spec.name_pl,
                    pins=[
                        PinPlacement("+ (dłuższa nóżka)", "e22"),
                        PinPlacement("- (krótsza nóżka)", "e25"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["GND"], "BP-2", "black", f"Połącz {p['GND']} z niebieską szyną masy '-'.", "gnd"),
                WireStep(2, "a22", p["PWM1"], "yellow", f"Połącz dodatnią nóżkę buzzera (a22) z pinem {p['PWM1']}.", "signal"),
                WireStep(3, "a25", "BP-25", "black", "Połącz ujemną nóżkę buzzera (a25) z szyną masy '-'.", "gnd"),
            ],
            arduino_code=(
                f"const int BUZ_PIN = {p['PWM_PIN_NUM']};\n"
                + (
                    "int notes[] = {262, 294, 330, 349, 392, 440, 494, 523};\n"
                    "void setup() {}\n"
                    "void loop() {\n"
                    "  for (int i = 0; i < 8; i++) { tone(BUZ_PIN, notes[i], 180); delay(230); }\n"
                    "  noTone(BUZ_PIN); delay(1500);\n}\n"
                    if is_passive
                    else "void setup() { pinMode(BUZ_PIN, OUTPUT); }\n"
                    "void loop() {\n  digitalWrite(BUZ_PIN, HIGH); delay(150);\n  digitalWrite(BUZ_PIN, LOW); delay(850);\n}\n"
                )
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "servo_sg90":
        plan = WiringPlan(
            title_pl=f"Sterowanie kątem obrotu 0°–180°: Serwo SG90 ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Podłączenie 3 przewodów serwa SG90: zasilanie 5V ({p['VCC_5V']}), masa GND oraz sygnał PWM na {p['SERVO']}.",
            spoken_intro_pl=(
                f"O, spoko — to mikroserwo SG90! W jego potrójną wtyczkę wpinamy trzy przewody męsko-męskie: "
                f"brązowy dajemy do masy GND, środkowy czerwony do 5 woltów, a pomarańczowy sygnał do pinu PWM {p['SERVO']}."
            ),
            placements=[
                ComponentPlacement(
                    component_id="servo_sg90",
                    label="Serwo SG90 (złącze 3-pin)",
                    pins=[
                        PinPlacement("Brązowy (GND)", "e30"),
                        PinPlacement("Czerwony (+5V)", "e31"),
                        PinPlacement("Pomarańczowy (PWM)", "e32"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["VCC_5V"], "BP+2", "red", f"Podłącz 5V ({p['VCC_5V']}) do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz {p['GND']} do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "a30", "BP-30", "black", "Brązowy przewód serwa (a30) -> niebieska szyna masy '-'.", "gnd"),
                WireStep(4, "a31", "BP+31", "red", "Czerwony przewód serwa (a31) -> czerwona szyna +5V.", "power"),
                WireStep(5, "a32", p["SERVO"], "orange", f"Pomarańczowy przewód sygnałowy (a32) -> {p['SERVO']}.", "signal"),
            ],
            arduino_code=(
                "#include <Servo.h>\nServo sg90;\n"
                f"const int SERVO_PIN = {9 if mcu == 'arduino_uno_r3' else 18};\n\n"
                "void setup() { sg90.attach(SERVO_PIN); }\n"
                "void loop() {\n  sg90.write(0); delay(800);\n  sg90.write(90); delay(800);\n  sg90.write(180); delay(800);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id in ("stepper_28byj48", "driver_uln2003"):
        in_pins = ("UNO:D8", "UNO:D9", "UNO:D10", "UNO:D11") if mcu == "arduino_uno_r3" else ("ESP32:GPIO19", "ESP32:GPIO18", "ESP32:GPIO5", "ESP32:GPIO17")
        plan = WiringPlan(
            title_pl=f"Silnik krokowy 28BYJ-48 + Sterownik ULN2003 ({p['NAME']})",
            mcu=mcu,
            summary_pl="Silnik 28BYJ-48 wpinamy białą wtyczką w moduł ULN2003, a wejścia IN1..IN4 łączymy przewodami męsko-żeńskimi (M-Ż) z 4 pinami cyfrowymi.",
            spoken_intro_pl=(
                f"O, spoko! To zestaw napędu krokowego: silnik 28BYJ-48 i sterownik ULN2003. "
                "Białą wtyczkę silnika zatrzaśnij w gnieździe na płytce ULN2003, a piny IN1 do IN4 oraz zasilanie 5V i masę połącz przewodami męsko-żeńskimi."
            ),
            placements=[
                ComponentPlacement(
                    component_id="driver_uln2003",
                    label="Sterownik ULN2003",
                    pins=[
                        PinPlacement("IN1", "MOD:ULN2003:IN1"),
                        PinPlacement("IN2", "MOD:ULN2003:IN2"),
                        PinPlacement("IN3", "MOD:ULN2003:IN3"),
                        PinPlacement("IN4", "MOD:ULN2003:IN4"),
                        PinPlacement("+5V", "MOD:ULN2003:5V"),
                        PinPlacement("GND(-)", "MOD:ULN2003:GND"),
                    ],
                ),
                ComponentPlacement(
                    component_id="stepper_28byj48",
                    label="Silnik 28BYJ-48 (w gnieździe ULN2003)",
                    pins=[PinPlacement("JST-5P", "MOD:ULN2003:MOTOR")],
                ),
            ],
            wires=[
                WireStep(1, p["VCC_5V"], "BP+2", "red", f"Podłącz 5V ({p['VCC_5V']}) do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz masę ({p['GND']}) do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "MOD:ULN2003:5V", "BP+10", "red", "Przewodem M-Ż połącz pin '+' na ULN2003 z czerwoną szyną +5V.", "power"),
                WireStep(4, "MOD:ULN2003:GND", "BP-10", "black", "Przewodem M-Ż połącz pin '-' na ULN2003 z niebieską szyną masy '-'.", "gnd"),
                WireStep(5, "MOD:ULN2003:IN1", in_pins[0], "yellow", f"Połącz IN1 ze sterownika z {in_pins[0]}.", "signal"),
                WireStep(6, "MOD:ULN2003:IN2", in_pins[1], "orange", f"Połącz IN2 ze sterownika z {in_pins[1]}.", "signal"),
                WireStep(7, "MOD:ULN2003:IN3", in_pins[2], "green", f"Połącz IN3 ze sterownika z {in_pins[2]}.", "signal"),
                WireStep(8, "MOD:ULN2003:IN4", in_pins[3], "blue", f"Połącz IN4 ze sterownika z {in_pins[3]}.", "signal"),
            ],
            arduino_code=(
                "#include <Stepper.h>\nconst int STEPS_PER_REV = 2048;\n"
                + (
                    "Stepper silnik(STEPS_PER_REV, 8, 10, 9, 11); // Kolejnosc IN1, IN3, IN2, IN4!\n"
                    if mcu == "arduino_uno_r3"
                    else "Stepper silnik(STEPS_PER_REV, 19, 5, 18, 17); // Kolejnosc IN1, IN3, IN2, IN4!\n"
                )
                + "void setup() { silnik.setSpeed(12); }\n"
                "void loop() {\n  silnik.step(STEPS_PER_REV / 2);\n  delay(500);\n  silnik.step(-STEPS_PER_REV / 2);\n  delay(500);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "rfid_rc522":
        plan = WiringPlan(
            title_pl=f"Skaner kart i breloków RFID MFRC522 ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Podłączenie magistrali SPI czytnika RC522 z obowiązkowym zasilaniem 3.3V ({p['VCC_3V3']}).",
            spoken_intro_pl=(
                f"O, spoko! To czytnik zbliżeniowy RFID RC522. Pamiętaj o najważniejszej zasadzie: "
                f"jego zasilanie podłączamy wyłącznie do pinu 3.3 wolta ({p['VCC_3V3']}), nigdy do 5 woltów!"
            ),
            placements=[
                ComponentPlacement(
                    component_id="rfid_rc522",
                    label="Czytnik RFID RC522",
                    pins=[
                        PinPlacement("SDA(SS)", "e20"),
                        PinPlacement("SCK", "e21"),
                        PinPlacement("MOSI", "e22"),
                        PinPlacement("MISO", "e23"),
                        PinPlacement("IRQ (wolny)", "e24"),
                        PinPlacement("GND", "e25"),
                        PinPlacement("RST", "e26"),
                        PinPlacement("3.3V", "e27"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["GND"], "BP-2", "black", f"Połącz {p['GND']} z niebieską szyną masy '-'.", "gnd"),
                WireStep(2, p["VCC_3V3"], "a27", "orange", f"OBOWIĄZKOWO 3.3V: Połącz {p['VCC_3V3']} z pinem 3.3V czytnika (a27).", "power"),
                WireStep(3, "a25", "BP-25", "black", "Połącz GND czytnika (a25) z szyną masy '-'.", "gnd"),
                WireStep(4, "a20", p["SPI_SS"], "yellow", f"Połącz SDA(SS) (a20) z {p['SPI_SS']}.", "signal"),
                WireStep(5, "a21", p["SPI_SCK"], "blue", f"Połącz SCK (a21) z {p['SPI_SCK']}.", "signal"),
                WireStep(6, "a22", p["SPI_MOSI"], "green", f"Połącz MOSI (a22) z {p['SPI_MOSI']}.", "signal"),
                WireStep(7, "a23", p["SPI_MISO"], "white", f"Połącz MISO (a23) z {p['SPI_MISO']}.", "signal"),
                WireStep(8, "a26", p["SPI_RST"], "purple", f"Połącz RST (a26) z {p['SPI_RST']}. (Pin IRQ w rzędzie 24 zostaje wolny).", "signal"),
            ],
            arduino_code=(
                "#include <SPI.h>\n#include <MFRC522.h>\n"
                f"MFRC522 rfid({10 if mcu == 'arduino_uno_r3' else 5}, {9 if mcu == 'arduino_uno_r3' else 22});\n\n"
                "void setup() { Serial.begin(115200); SPI.begin(); rfid.PCD_Init(); Serial.println(\"Zbliz karte RFID...\"); }\n"
                "void loop() {\n  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return;\n"
                "  Serial.print(\"UID:\");\n"
                "  for (byte i = 0; i < rfid.uid.size; i++) { Serial.print(\" \"); Serial.print(rfid.uid.uidByte[i], HEX); }\n"
                "  Serial.println();\n  rfid.PICC_HaltA();\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id in ("ir_receiver", "ir_remote_21"):
        plan = WiringPlan(
            title_pl=f"Odbiór sygnałów z pilota IR 21 klawiszy na VS1838B ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Podłączenie odbiornika podczerwieni VS1838B do pinu {p['DIG1']} i dekodowanie przycisków pilota.",
            spoken_intro_pl=(
                f"O, spoko! To zestaw podczerwieni IR. Wpinamy odbiornik VS1838B wypukłą soczewką do siebie w trzy sąsiednie wiersze: "
                f"lewa nóżka to sygnał do {p['DIG1']}, środkowa to masa GND, a prawa to zasilanie {p['VCC_LOGIC']}."
            ),
            placements=[
                ComponentPlacement(
                    component_id="ir_receiver",
                    label="Odbiornik IR VS1838B (soczewką do siebie)",
                    pins=[
                        PinPlacement("1: OUT (lewa)", "e15"),
                        PinPlacement("2: GND (środkowa)", "e16"),
                        PinPlacement("3: VCC (prawa)", "e17"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["VCC_LOGIC"], "BP+2", "red", f"Podłącz {p['VCC_LOGIC']} do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz {p['GND']} do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "a15", p["DIG1"], "yellow", f"Lewą nóżkę OUT odbiornika IR (a15) połącz z pinem {p['DIG1']}.", "signal"),
                WireStep(4, "a16", "BP-16", "black", "Środkową nóżkę GND (a16) połącz z niebieską szyną masy '-'.", "gnd"),
                WireStep(5, "a17", "BP+17", "red", "Prawą nóżkę VCC (a17) połącz z czerwoną szyną '+'.", "power"),
            ],
            arduino_code=(
                "#include <IRremote.hpp>\n"
                f"const int IR_PIN = {p['DIG1_NUM']};\n\n"
                "void setup() { Serial.begin(115200); IrReceiver.begin(IR_PIN, ENABLE_LED_FEEDBACK); }\n"
                "void loop() {\n  if (IrReceiver.decode()) {\n"
                "    Serial.print(\"Kod przycisku HEX: 0x\");\n"
                "    Serial.println(IrReceiver.decodedIRData.command, HEX);\n"
                "    IrReceiver.resume();\n  }\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id in ("sound_sensor_ky037", "water_sensor"):
        is_sound = comp_id == "sound_sensor_ky037"
        pins = (
            [PinPlacement("AO", "e20"), PinPlacement("GND", "e21"), PinPlacement("VCC(+)", "e22"), PinPlacement("DO", "e23")]
            if is_sound
            else [PinPlacement("S (Signal)", "e20"), PinPlacement("+ (VCC)", "e22"), PinPlacement("- (GND)", "e21")]
        )
        wires = [
            WireStep(1, p["VCC_LOGIC"], "BP+2", "red", f"Podłącz {p['VCC_LOGIC']} do czerwonej szyny '+'.", "power"),
            WireStep(2, p["GND"], "BP-2", "black", f"Podłącz {p['GND']} do niebieskiej szyny '-'.", "gnd"),
            WireStep(3, "a22", "BP+22", "red", "Pin zasilania '+' modułu (a22) połącz z czerwoną szyną '+'.", "power"),
            WireStep(4, "a21", "BP-21", "black", "Pin masy '-' / GND modułu (a21) połącz z niebieską szyną '-'.", "gnd"),
            WireStep(5, "a20", p["ADC0"], "yellow", f"Wyjście analogowe (a20) połącz z wejściem {p['ADC0']}.", "signal"),
        ]
        if is_sound:
            wires.append(WireStep(6, "a23", p["DIG1"], "green", f"Wyjście progowe DO (a23) połącz z pinem cyfrowym {p['DIG1']}.", "signal"))
        plan = WiringPlan(
            title_pl=f"Podłączenie czujnika: {spec.name_pl} ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Pomiar sygnału analogowego na {p['ADC0']}" + (f" oraz wyzwalania progowego na {p['DIG1']}." if is_sound else "."),
            spoken_intro_pl=f"O, spoko! To jest {spec.name_pl}. Zasilamy go z szyny plus i minus na płytce stykowej, a sygnał prowadzimy na wejście analogowe {p['ADC0']}.",
            placements=[ComponentPlacement(comp_id, spec.name_pl, pins)],
            wires=wires,
            arduino_code=(
                f"const int ANALOG_PIN = {p['ADC0_NUM']};\n"
                "void setup() { Serial.begin(115200); }\n"
                "void loop() {\n  Serial.println(analogRead(ANALOG_PIN));\n  delay(100);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "joystick_ky023":
        plan = WiringPlan(
            title_pl=f"Odczyt osi X/Y i przycisku: Joystick analogowy ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Oś X na {p['ADC0']}, oś Y na {p['ADC1']}, przycisk SW na {p['DIG1']} (zasilanie {p['VCC_LOGIC']}).",
            spoken_intro_pl=f"O, spoko — to dwuosiowy joystick analogowy! Użyj pięciu przewodów męsko-żeńskich: zasil go z {p['VCC_LOGIC']}, masę daj do GND, osie VRx i VRy podepnij pod {p['ADC0']} i {p['ADC1']}, a przycisk SW pod {p['DIG1']}.",
            placements=[
                ComponentPlacement(
                    "joystick_ky023",
                    "Joystick KY-023",
                    [
                        PinPlacement("GND", "MOD:JOY:GND"),
                        PinPlacement("+5V/VCC", "MOD:JOY:VCC"),
                        PinPlacement("VRx", "MOD:JOY:VRX"),
                        PinPlacement("VRy", "MOD:JOY:VRY"),
                        PinPlacement("SW", "MOD:JOY:SW"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["VCC_LOGIC"], "MOD:JOY:VCC", "red", f"Pin '+5V' joysticka podłącz do {p['VCC_LOGIC']} (na ESP32 koniecznie 3V3!).", "power"),
                WireStep(2, p["GND"], "MOD:JOY:GND", "black", f"Pin GND joysticka podłącz do {p['GND']}.", "gnd"),
                WireStep(3, "MOD:JOY:VRX", p["ADC0"], "yellow", f"Pin VRx podłącz do {p['ADC0']}.", "signal"),
                WireStep(4, "MOD:JOY:VRY", p["ADC1"], "green", f"Pin VRy podłącz do {p['ADC1']}.", "signal"),
                WireStep(5, "MOD:JOY:SW", p["DIG1"], "blue", f"Pin przycisku SW podłącz do {p['DIG1']}.", "signal"),
            ],
            arduino_code=(
                f"const int PIN_X = {p['ADC0_NUM']};\n"
                f"const int PIN_Y = {'A1' if mcu == 'arduino_uno_r3' else '35'};\n"
                f"const int PIN_SW = {p['DIG1_NUM']};\n\n"
                "void setup() { Serial.begin(115200); pinMode(PIN_SW, INPUT_PULLUP); }\n"
                "void loop() {\n"
                "  Serial.print(\"X:\"); Serial.print(analogRead(PIN_X));\n"
                "  Serial.print(\" Y:\"); Serial.print(analogRead(PIN_Y));\n"
                "  Serial.print(\" Klik:\"); Serial.println(digitalRead(PIN_SW) == LOW);\n"
                "  delay(120);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "relay_5v":
        plan = WiringPlan(
            title_pl=f"Sterowanie przekaźnikiem 1-kanałowym 5V ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Załączanie cewki przekaźnika 5V sygnałem z pinu {p['DIG2']}.",
            spoken_intro_pl=f"O, spoko — to moduł przekaźnika 5V! Zasilamy jego cewkę z 5 woltów i masy GND, a wejście sterujące IN podłączamy do pinu {p['DIG2']}. Pamiętaj: na biurku przełączaj nim tylko bezpieczne niskie napięcia 5–12V!",
            placements=[
                ComponentPlacement(
                    "relay_5v",
                    "Przekaźnik 5V",
                    [
                        PinPlacement("VCC(+)", "e20"),
                        PinPlacement("GND(-)", "e21"),
                        PinPlacement("IN/S", "e22"),
                    ],
                )
            ],
            wires=[
                WireStep(1, p["VCC_5V"], "a20", "red", f"Zasilanie przekaźnika VCC (a20) -> {p['VCC_5V']}.", "power"),
                WireStep(2, p["GND"], "a21", "black", f"Masa przekaźnika GND (a21) -> {p['GND']}.", "gnd"),
                WireStep(3, p["DIG2"], "a22", "yellow", f"Wejście sygnałowe IN/S (a22) -> {p['DIG2']}.", "signal"),
            ],
            arduino_code=(
                f"const int RELAY_PIN = {7 if mcu == 'arduino_uno_r3' else 16};\n"
                "void setup() { pinMode(RELAY_PIN, OUTPUT); }\n"
                "void loop() {\n  digitalWrite(RELAY_PIN, HIGH); delay(1500);\n  digitalWrite(RELAY_PIN, LOW); delay(1500);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "ic_74hc595":
        plan = WiringPlan(
            title_pl=f"Rozszerzenie portów przez rejestr przesuwny SN74HC595 ({p['NAME']})",
            mcu=mcu,
            summary_pl="Układ 74HC595 wpięty okrakiem nad rowkiem (e10..e17 oraz f10..f17) sterowany 3 liniami: DATA, LATCH i CLOCK.",
            spoken_intro_pl=(
                f"O, spoko! To 8-bitowy rejestr przesuwny 74HC595. Wpinamy go okrakiem nad środkowym rowkiem płytki wcięciem w lewo/górę. "
                "Bardzo ważne: oprócz VCC na pinie 16 podłącz też pin 10 (MR) do plusa, a pin 13 (OE) razem z pinem 8 do masy GND!"
            ),
            placements=[
                ComponentPlacement(
                    "ic_74hc595",
                    "SN74HC595 (okrakiem nad rowkiem)",
                    [
                        PinPlacement("1:QB", "e10"),
                        PinPlacement("8:GND", "e17"),
                        PinPlacement("10:MR(SRCLR)", "f16"),
                        PinPlacement("11:SH_CP(CLK)", "f15"),
                        PinPlacement("12:ST_CP(LATCH)", "f14"),
                        PinPlacement("13:OE", "f13"),
                        PinPlacement("14:DS(DATA)", "f12"),
                        PinPlacement("15:QA", "f11"),
                        PinPlacement("16:VCC", "f10"),
                    ],
                ),
                ComponentPlacement("resistor_220r", "Rezystor QA 220Ω", [PinPlacement("1", "j11"), PinPlacement("2", "j22")], "220Ω"),
                ComponentPlacement("led_green", "Dioda testowa QA", [PinPlacement("Anoda(+)", "f22"), PinPlacement("Katoda(-)", "f23")]),
            ],
            wires=[
                WireStep(1, p["VCC_LOGIC"], "BP+2", "red", f"Podłącz {p['VCC_LOGIC']} do czerwonej szyny '+'.", "power"),
                WireStep(2, p["GND"], "BP-2", "black", f"Podłącz {p['GND']} do niebieskiej szyny '-'.", "gnd"),
                WireStep(3, "j10", "BP+10", "red", "Pin 16 (VCC, j10) -> czerwona szyna '+'.", "power"),
                WireStep(4, "j16", "BP+16", "red", "Pin 10 (MR/SRCLR, j16) -> czerwona szyna '+' (aktywny brak resetu!).", "power"),
                WireStep(5, "a17", "BP-17", "black", "Pin 8 (GND, a17) -> niebieska szyna masy '-'.", "gnd"),
                WireStep(6, "j13", "BP-13", "black", "Pin 13 (OE, j13) -> niebieska szyna masy '-' (włączenie wyjść!).", "gnd"),
                WireStep(7, "j12", p["PWM3"], "yellow", f"Pin 14 (DATA/DS, j12) -> {p['PWM3']}.", "signal"),
                WireStep(8, "j14", p["DIG3"], "green", f"Pin 12 (LATCH/ST_CP, j14) -> {p['DIG3']}.", "signal"),
                WireStep(9, "j15", p["DIG4"], "blue", f"Pin 11 (CLOCK/SH_CP, j15) -> {p['DIG4']}.", "signal"),
                WireStep(10, "j23", "BP-23", "black", "Katoda diody testowej QA (j23) -> szyna masy '-'.", "gnd"),
            ],
            arduino_code=(
                f"const int DATA_PIN  = {11 if mcu == 'arduino_uno_r3' else 27};\n"
                f"const int LATCH_PIN = {8 if mcu == 'arduino_uno_r3' else 17};\n"
                f"const int CLOCK_PIN = {12 if mcu == 'arduino_uno_r3' else 5};\n\n"
                "void setup() { pinMode(DATA_PIN, OUTPUT); pinMode(LATCH_PIN, OUTPUT); pinMode(CLOCK_PIN, OUTPUT); }\n"
                "void loop() {\n"
                "  for (int i = 0; i < 8; i++) {\n"
                "    digitalWrite(LATCH_PIN, LOW);\n"
                "    shiftOut(DATA_PIN, CLOCK_PIN, MSBFIRST, (1 << i));\n"
                "    digitalWrite(LATCH_PIN, HIGH);\n"
                "    delay(150);\n  }\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "rtc_ds1302":
        plan = WiringPlan(
            title_pl=f"Zegar czasu rzeczywistego RTC DS1302 ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Podłączenie 5 pinów modułu DS1302 (VCC, GND, CLK, DAT, RST) do {p['NAME']}.",
            spoken_intro_pl=f"O, spoko — to moduł zegara RTC DS1302 z baterią podtrzymującą czas! Łączymy go pięcioma przewodami męsko-żeńskimi: zasilanie, masę oraz trzy linie CLK, DAT i RST.",
            placements=[
                ComponentPlacement(
                    "rtc_ds1302",
                    "RTC DS1302",
                    [
                        PinPlacement("VCC", "MOD:RTC:VCC"),
                        PinPlacement("GND", "MOD:RTC:GND"),
                        PinPlacement("CLK", "MOD:RTC:CLK"),
                        PinPlacement("DAT", "MOD:RTC:DAT"),
                        PinPlacement("RST", "MOD:RTC:RST"),
                    ],
                )
            ],
            wires=[
                WireStep(1, "MOD:RTC:VCC", p["VCC_LOGIC"], "red", f"VCC modułu DS1302 -> {p['VCC_LOGIC']}.", "power"),
                WireStep(2, "MOD:RTC:GND", p["GND"], "black", f"GND modułu DS1302 -> {p['GND']}.", "gnd"),
                WireStep(3, "MOD:RTC:CLK", p["DIG1"], "blue", f"CLK modułu DS1302 -> {p['DIG1']}.", "signal"),
                WireStep(4, "MOD:RTC:DAT", p["DIG2"], "yellow", f"DAT modułu DS1302 -> {p['DIG2']}.", "signal"),
                WireStep(5, "MOD:RTC:RST", p["DIG3"], "green", f"RST modułu DS1302 -> {p['DIG3']}.", "signal"),
            ],
            arduino_code=(
                "// Wymaga biblioteki Rtc by Makuna (ThreeWire + RtcDS1302)\n"
                "#include <ThreeWire.h>\n#include <RtcDS1302.h>\n"
                f"ThreeWire myWire({7 if mcu == 'arduino_uno_r3' else 16}, {2 if mcu == 'arduino_uno_r3' else 4}, {8 if mcu == 'arduino_uno_r3' else 17}); // DAT, CLK, RST\n"
                "RtcDS1302<ThreeWire> Rtc(myWire);\n\n"
                "void setup() { Serial.begin(115200); Rtc.Begin(); }\n"
                "void loop() { RtcDateTime now = Rtc.GetDateTime(); Serial.println(now.Second()); delay(1000); }\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "keypad_4x4":
        pins_mcu = (
            ("UNO:D9", "UNO:D8", "UNO:D7", "UNO:D6", "UNO:D5", "UNO:D4", "UNO:D3", "UNO:D2")
            if mcu == "arduino_uno_r3"
            else ("ESP32:GPIO13", "ESP32:GPIO12", "ESP32:GPIO14", "ESP32:GPIO27", "ESP32:GPIO26", "ESP32:GPIO25", "ESP32:GPIO33", "ESP32:GPIO32")
        )
        plan = WiringPlan(
            title_pl=f"Klawiatura matrycowa 4x4 — 16 przycisków ({p['NAME']})",
            mcu=mcu,
            summary_pl="Wpięcie 8-pinowego złącza klawiatury w wiersze e10..e17 i połączenie 4 wierszy oraz 4 kolumn z 8 pinami cyfrowymi.",
            spoken_intro_pl=f"O, spoko — to klawiatura matrycowa 4 na 4! Nie wymaga zasilania ani masy — wpinamy jej osiem pinów w osiem kolejnych rzędów płytki stykowej od e10 do e17 i prowadzimy osiem przewodów do pinów cyfrowych {p['NAME']}.",
            placements=[
                ComponentPlacement(
                    "keypad_4x4",
                    "Klawiatura 4x4",
                    [PinPlacement(f"Pin {i+1}", f"e{10+i}") for i in range(8)],
                )
            ],
            wires=[
                WireStep(i + 1, f"a{10+i}", pins_mcu[i], "yellow" if i < 4 else "blue", f"Pin {i+1} klawiatury ({'R'+str(i+1) if i<4 else 'C'+str(i-3)}, otwór a{10+i}) -> {pins_mcu[i]}.", "signal")
                for i in range(8)
            ],
            arduino_code=(
                "#include <Keypad.h>\nconst byte ROWS = 4, COLS = 4;\n"
                "char keys[ROWS][COLS] = {{'1','2','3','A'},{'4','5','6','B'},{'7','8','9','C'},{'*','0','#','D'}};\n"
                + (
                    "byte rowPins[ROWS] = {9, 8, 7, 6};\nbyte colPins[COLS] = {5, 4, 3, 2};\n"
                    if mcu == "arduino_uno_r3"
                    else "byte rowPins[ROWS] = {13, 12, 14, 27};\nbyte colPins[COLS] = {26, 25, 33, 32};\n"
                )
                + "Keypad keypad = Keypad(makeKeymap(keys), rowPins, colPins, ROWS, COLS);\n"
                "void setup() { Serial.begin(115200); }\n"
                "void loop() { char k = keypad.getKey(); if (k) Serial.println(k); }\n"
            ),
        )
        return validate_wiring_plan(plan)

    if comp_id == "lcd_1602":
        return build_wiring_plan("dht11 lcd1602", "lcd_1602", mcu)

    if comp_id in ("seg7_1digit", "seg7_4digit", "led_matrix_8x8"):
        plan = WiringPlan(
            title_pl=f"Podłączenie wyświetlacza: {spec.name_pl} ({p['NAME']})",
            mcu=mcu,
            summary_pl=f"Wpięcie modułu {spec.name_pl} okrakiem nad środkowym rowkiem płytki stykowej (e20.. i f20..) z rezystorami ochronnymi 220Ω.",
            spoken_intro_pl=(
                f"O, spoko! To jest {spec.name_pl}. Najważniejsza zasada montażu: wepnij go okrakiem nad środkowym rowkiem płytki stykowej, "
                "tak aby górny rząd nóżek był w kolumnie e, a dolny w kolumnie f — dzięki temu nóżki się nie zewrą! Na linie segmentów dajemy rezystory 220 omów."
            ),
            placements=[
                ComponentPlacement(
                    comp_id,
                    f"{spec.name_pl} (okrakiem nad rowkiem)",
                    [
                        PinPlacement("Rząd A (górny)", "e20"),
                        PinPlacement("COM (masa wspólna)", "e22"),
                        PinPlacement("Rząd B (dolny)", "f20"),
                    ],
                ),
                ComponentPlacement("resistor_220r", "Rezystor segmentu A 220Ω", [PinPlacement("1", "b20"), PinPlacement("2", "b14")], "220Ω"),
                ComponentPlacement("resistor_220r", "Rezystor segmentu B 220Ω", [PinPlacement("1", "j20"), PinPlacement("2", "j14")], "220Ω"),
            ],
            wires=[
                WireStep(1, p["GND"], "BP-2", "black", f"Połącz {p['GND']} z niebieską szyną masy '-'.", "gnd"),
                WireStep(2, "a22", "BP-22", "black", "Pin wspólnej katody COM (a22) połącz z niebieską szyną masy '-'.", "gnd"),
                WireStep(3, "a14", p["DIG1"], "green", f"Segment A przez rezystor 220Ω (a14) połącz z pinem {p['DIG1']}.", "signal"),
                WireStep(4, "f14", p["DIG2"], "yellow", f"Segment B przez rezystor 220Ω (f14) połącz z pinem {p['DIG2']}.", "signal"),
            ],
            arduino_code=(
                f"const int SEG_A = {p['DIG1_NUM']};\n"
                f"const int SEG_B = {7 if mcu == 'arduino_uno_r3' else 16};\n"
                "void setup() { pinMode(SEG_A, OUTPUT); pinMode(SEG_B, OUTPUT); }\n"
                "void loop() {\n  digitalWrite(SEG_A, HIGH); digitalWrite(SEG_B, LOW); delay(400);\n"
                "  digitalWrite(SEG_A, LOW); digitalWrite(SEG_B, HIGH); delay(400);\n}\n"
            ),
        )
        return validate_wiring_plan(plan)

    # Default for boards/cables/accessories (Arduino Uno, ESP32, Breadboard, Wires, etc.)
    plan = WiringPlan(
        title_pl=f"Przygotowanie bazowe: {spec.name_pl} + Szyny zasilania na płytce 830 ({p['NAME']})",
        mcu=mcu,
        summary_pl=f"Podstawowe zasilenie płytki stykowej 830 pól z płytki {p['NAME']} ({p['VCC_LOGIC']} na szynę '+' oraz {p['GND']} na szynę '-') + dioda kontrolna.",
        spoken_intro_pl=(
            f"O, spoko! Rozpoznałem element: {spec.name_pl}. Wyświetlam o nim wszystkie informacje! "
            f"Poniżej rozrysowałem bazowe przygotowanie płytki stykowej z {p['NAME']} — napisz co dokładnie chcesz zbudować, a dodam kolejne czujniki i moduły!"
        ),
        placements=[
            ComponentPlacement("led_green", "Dioda kontrolna LED", [PinPlacement("Anoda(+)", "e10"), PinPlacement("Katoda(-)", "e11")]),
            ComponentPlacement("resistor_220r", "Rezystor 220Ω", [PinPlacement("1", "f10"), PinPlacement("2", "b10")], "220Ω"),
        ],
        wires=[
            WireStep(1, p["VCC_LOGIC"], "BP+2", "red", f"Podłącz zasilanie {p['VCC_LOGIC']} do czerwonej szyny '+' na płytce stykowej (BP+2).", "power"),
            WireStep(2, p["GND"], "BP-2", "black", f"Podłącz masę {p['GND']} do niebieskiej szyny '-' na płytce stykowej (BP-2).", "gnd"),
            WireStep(3, p["PWM1"], "j10", "green", f"Podłącz pin {p['PWM1']} do rezystora 220Ω (j10) zasilającego diodę kontrolną.", "signal"),
            WireStep(4, "a11", "BP-11", "blue", "Połącz katodę diody kontrolnej (a11) z niebieską szyną masy '-'.", "gnd"),
        ],
        arduino_code=(
            f"const int PIN_TEST = {p['PWM_PIN_NUM']};\n"
            "void setup() { pinMode(PIN_TEST, OUTPUT); Serial.begin(115200); Serial.println(\"Start ukladu!\"); }\n"
            "void loop() { digitalWrite(PIN_TEST, HIGH); delay(500); digitalWrite(PIN_TEST, LOW); delay(500); }\n"
        ),
    )
    return validate_wiring_plan(plan)
