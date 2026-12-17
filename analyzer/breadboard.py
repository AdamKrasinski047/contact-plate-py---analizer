"""830-tie-point breadboard coordinate geometry, Union-Find netlist & Electrical DRC validator.

Models physical electrical connectivity on an MB-102 830-point breadboard plus
Arduino Uno R3 and ESP32 DevKit V1 headers so every wiring plan shown to the user
is verified against short circuits, same-row pin collisions, 3.3V overvoltage,
and missing LED current-limiting resistors.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

UPPER_COLS = ("a", "b", "c", "d", "e")
LOWER_COLS = ("f", "g", "h", "i", "j")
ALL_COLS = UPPER_COLS + LOWER_COLS
MAX_ROW = 63

UNO_PINS: dict[str, str] = {
    "5V": "power_5v",
    "3.3V": "power_3v3",
    "3V3": "power_3v3",
    "GND": "gnd",
    "GND1": "gnd",
    "GND2": "gnd",
    "GND3": "gnd",
    "VIN": "power_vin",
    **{f"D{i}": "gpio_5v" for i in range(14)},
    **{f"A{i}": "adc_5v" for i in range(6)},
}

ESP32_PINS: dict[str, str] = {
    "3V3": "power_3v3",
    "3.3V": "power_3v3",
    "VIN": "power_5v",
    "5V": "power_5v",
    "GND": "gnd",
    "GND1": "gnd",
    "GND2": "gnd",
    **{
        f"GPIO{i}": ("input_only_3v3" if i in (34, 35, 36, 39) else "gpio_3v3")
        for i in (0, 2, 4, 5, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33, 34, 35, 36, 39)
    },
}

_HOLE_RE = re.compile(r"^([a-jA-J])(\d{1,2})$")
_RAIL_RE = re.compile(r"^(TP|BP|TOP|BOT|L|R)?([+-])(\d{1,2})?$", re.IGNORECASE)


@dataclass
class PinPlacement:
    pin: str
    at: str  # e.g. "e12", "f12", "BP+10", "MOD:RC522:SDA"


@dataclass
class ComponentPlacement:
    component_id: str
    label: str
    pins: list[PinPlacement]
    value: str = ""  # e.g. "220Ω", "10kΩ"


@dataclass
class WireStep:
    step: int
    from_point: str
    to_point: str
    color: str
    instruction_pl: str
    net_role: str = "signal"  # power | gnd | signal


@dataclass
class DrcIssue:
    severity: str  # "error" | "warning" | "info"
    code: str
    message_pl: str


@dataclass
class WiringPlan:
    title_pl: str
    mcu: str  # "arduino_uno_r3" | "esp32_devkit_v1"
    summary_pl: str
    spoken_intro_pl: str
    placements: list[ComponentPlacement] = field(default_factory=list)
    wires: list[WireStep] = field(default_factory=list)
    arduino_code: str = ""
    notes_pl: list[str] = field(default_factory=list)
    drc_issues: list[DrcIssue] = field(default_factory=list)
    drc_passed: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_point(point: str, default_mcu: str = "arduino_uno_r3") -> str:
    """Normalize human or LLM pin coordinates into canonical endpoints."""
    raw = point.strip().replace(" ", "")
    if not raw:
        return raw

    upper = raw.upper()
    # MCU pins: UNO:D9, ARDUINO:5V, ESP32:GPIO4, or bare D9/A0/5V/GND/3.3V/GPIO4
    if ":" in upper:
        prefix, rest = upper.split(":", 1)
        if prefix in ("UNO", "ARDUINO", "ARDUINO_UNO_R3"):
            if rest in ("GND1", "GND2", "GND3"):
                return "UNO:GND"
            if rest == "3V3":
                return "UNO:3.3V"
            return f"UNO:{rest}"
        if prefix in ("ESP32", "ESP", "ESP32_DEVKIT_V1"):
            if rest in ("GND1", "GND2"):
                return "ESP32:GND"
            if rest == "3.3V":
                return "ESP32:3V3"
            if rest.isdigit():
                return f"ESP32:GPIO{rest}"
            return f"ESP32:{rest}"
        if prefix == "MOD":
            return f"MOD:{rest}"

    # Breadboard terminal hole when written in lowercase a1..j63 (or rows 14..63 in any case)
    m_hole = _HOLE_RE.match(raw)
    if m_hole:
        letter_raw = m_hole.group(1)
        col = letter_raw.lower()
        row = int(m_hole.group(2))
        is_uppercase_uno_pin = (
            (letter_raw == "D" and 0 <= row <= 13)
            or (letter_raw == "A" and 0 <= row <= 5)
        )
        if 1 <= row <= MAX_ROW and not is_uppercase_uno_pin:
            return f"{col}{row}"

    # Bare MCU pins (uppercase D0..D13, A0..A5, 5V, GND, 3.3V, GPIO*)
    mcu_prefix = "ESP32" if default_mcu == "esp32_devkit_v1" else "UNO"
    if upper in ("5V", "GND", "VIN"):
        return f"{mcu_prefix}:{upper}"
    if upper in ("3.3V", "3V3"):
        return f"{mcu_prefix}:{'3V3' if mcu_prefix == 'ESP32' else '3.3V'}"
    if re.match(r"^D([0-9]|1[0-3])$", raw) or re.match(r"^A[0-5]$", raw):
        return f"UNO:{upper}"
    if re.match(r"^GPIO\d{1,2}$", upper):
        return f"ESP32:{upper}"

    # Breadboard power rail TP+1..63, BP-1..63, +10, -10
    m_rail = _RAIL_RE.match(raw)
    if m_rail:
        side_raw = (m_rail.group(1) or "BP").upper()
        sign = m_rail.group(2)
        idx = int(m_rail.group(3) or "1")
        idx = max(1, min(MAX_ROW, idx))
        side = "TP" if side_raw in ("TP", "TOP", "L") else "BP"
        return f"{side}{sign}{idx}"

    return upper


def breadboard_strip_of(canonical_point: str) -> str:
    """Map a physical hole to its underlying shared electrical copper strip."""
    m_hole = _HOLE_RE.match(canonical_point)
    if m_hole:
        col = m_hole.group(1).lower()
        row = int(m_hole.group(2))
        bank = "ABCDE" if col in UPPER_COLS else "FGHIJ"
        return f"STRIP:{bank}:{row}"

    m_rail = re.match(r"^(TP|BP)([+-])(\d{1,2})$", canonical_point)
    if m_rail:
        return f"RAIL:{m_rail.group(1)}{m_rail.group(2)}"

    if canonical_point in ("UNO:GND", "UNO:GND1", "UNO:GND2"):
        return "MCU:UNO:GND"
    if canonical_point in ("ESP32:GND", "ESP32:GND1", "ESP32:GND2"):
        return "MCU:ESP32:GND"
    if canonical_point.startswith(("UNO:", "ESP32:")):
        return f"MCU:{canonical_point}"
    return canonical_point


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        if x not in self.parent:
            self.parent[x] = x
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def validate_wiring_plan(plan: WiringPlan) -> WiringPlan:
    """Run electrical netlist extraction and DRC checks on a WiringPlan."""
    issues: list[DrcIssue] = []
    uf = _UnionFind()

    # Normalize wire points in-place and union connected copper strips
    for w in plan.wires:
        w.from_point = normalize_point(w.from_point, plan.mcu)
        w.to_point = normalize_point(w.to_point, plan.mcu)
        s_from = breadboard_strip_of(w.from_point)
        s_to = breadboard_strip_of(w.to_point)
        uf.union(s_from, s_to)

    # Normalize component pin placements and check for same-strip pin collisions
    resistor_bridges: list[tuple[str, str]] = []
    led_placements: list[ComponentPlacement] = []

    for comp in plan.placements:
        seen_strips: dict[str, str] = {}
        comp_strips: list[str] = []
        for p in comp.pins:
            p.at = normalize_point(p.at, plan.mcu)
            strip = breadboard_strip_of(p.at)
            uf.find(strip)
            comp_strips.append(strip)
            # Tact switch intentionally has internal pairs, but distinct functional pins of 2/3/4-pin parts must not collide
            if strip in seen_strips and comp.component_id != "tact_switch":
                issues.append(
                    DrcIssue(
                        severity="error",
                        code="PIN_SELF_SHORT",
                        message_pl=(
                            f"Zwarcie wyprowadzeń w elemencie '{comp.label}': piny '{seen_strips[strip]}' oraz "
                            f"'{p.pin}' trafiły na tę samą piątkę stykową ({p.at} -> {strip})!"
                        ),
                    )
                )
            seen_strips[strip] = p.pin

        if comp.component_id.startswith("resistor_") and len(comp_strips) == 2:
            resistor_bridges.append((comp_strips[0], comp_strips[1]))
        if comp.component_id in ("led_red", "led_yellow", "led_green"):
            led_placements.append(comp)
        if comp.component_id == "stepper_28byj48":
            has_driver = any(c.component_id == "driver_uln2003" for c in plan.placements)
            if not has_driver:
                issues.append(
                    DrcIssue(
                        severity="error",
                        code="STEPPER_WITHOUT_DRIVER",
                        message_pl="Silnik krokowy 28BYJ-48 wymaga modułu sterownika ULN2003 — nie wolno podłączać go bezpośrednio do pinów MCU!",
                    )
                )

    # Identify key power & ground nets
    nets_5v: set[str] = set()
    nets_3v3: set[str] = set()
    nets_gnd: set[str] = set()
    nets_mcu_drive: set[str] = set()

    for node in list(uf.parent.keys()):
        root = uf.find(node)
        if node in ("MCU:UNO:5V", "MCU:ESP32:5V", "MCU:ESP32:VIN"):
            nets_5v.add(root)
            nets_mcu_drive.add(root)
        elif node in ("MCU:UNO:3.3V", "MCU:ESP32:3V3"):
            nets_3v3.add(root)
            nets_mcu_drive.add(root)
        elif node in ("MCU:UNO:GND", "MCU:ESP32:GND"):
            nets_gnd.add(root)
        elif node.startswith(("MCU:UNO:D", "MCU:UNO:A", "MCU:ESP32:GPIO")):
            nets_mcu_drive.add(root)

    # 1. Check 5V/3.3V to GND short circuits
    if nets_5v & nets_gnd:
        issues.append(
            DrcIssue(
                severity="error",
                code="SHORT_5V_GND",
                message_pl="KRYTYCZNE ZWARCIE: Linia zasilania 5V jest połączona bezpośrednio z masą GND!",
            )
        )
    if nets_3v3 & nets_gnd:
        issues.append(
            DrcIssue(
                severity="error",
                code="SHORT_3V3_GND",
                message_pl="KRYTYCZNE ZWARCIE: Linia zasilania 3.3V jest połączona bezpośrednio z masą GND!",
            )
        )
    if nets_5v & nets_3v3:
        issues.append(
            DrcIssue(
                severity="error",
                code="SHORT_5V_3V3",
                message_pl="KRYTYCZNE ZWARCIE: Zasilanie 5V jest zwarte ze stabilizatorem 3.3V!",
            )
        )

    # 2. Check 3.3V-only modules (RFID RC522) & ESP32 GPIO 5V overvoltage
    for comp in plan.placements:
        if comp.component_id == "rfid_rc522":
            for p in comp.pins:
                if "3.3" in p.pin or "VCC" in p.pin.upper():
                    net = uf.find(breadboard_strip_of(p.at))
                    if net in nets_5v:
                        issues.append(
                            DrcIssue(
                                severity="error",
                                code="RC522_OVERVOLTAGE_5V",
                                message_pl="NIEBEZPIECZEŃSTWO USZKODZENIA: Czytnik RFID RC522 ma pin zasilania podłączony do 5V zamiast 3.3V!",
                            )
                        )

    if plan.mcu == "esp32_devkit_v1":
        for node in list(uf.parent.keys()):
            if node.startswith("MCU:ESP32:GPIO"):
                gpio_name = node.split(":")[-1]
                net = uf.find(node)
                if net in nets_5v:
                    issues.append(
                        DrcIssue(
                            severity="error",
                            code="ESP32_GPIO_5V",
                            message_pl=f"PRZEPIĘCIE 5V NA ESP32: Pin {gpio_name} toleruje maks. 3.3V, a jest podłączony do sieci 5V!",
                        )
                    )

    # 3. Check LEDs for current-limiting resistor
    resistor_net_pairs = {(uf.find(a), uf.find(b)) for a, b in resistor_bridges} | {
        (uf.find(b), uf.find(a)) for a, b in resistor_bridges
    }
    for led in led_placements:
        if len(led.pins) >= 2:
            n0 = uf.find(breadboard_strip_of(led.pins[0].at))
            n1 = uf.find(breadboard_strip_of(led.pins[1].at))
            direct_drive_to_gnd = (n0 in nets_mcu_drive and n1 in nets_gnd) or (n1 in nets_mcu_drive and n0 in nets_gnd)
            if direct_drive_to_gnd:
                issues.append(
                    DrcIssue(
                        severity="error",
                        code="LED_MISSING_RESISTOR",
                        message_pl=(
                            f"Brak rezystora ochronnego przy '{led.label}'! Dioda jest wpięta bezpośrednio między pin zasilający/cyfrowy a GND — dodaj szeregowo rezystor 220Ω."
                        ),
                    )
                )
            else:
                # Verify at least one leg touches a resistor net if any wires exist
                touches_resistor = any(n0 in pair or n1 in pair for pair in resistor_net_pairs)
                if plan.wires and not touches_resistor:
                    issues.append(
                        DrcIssue(
                            severity="warning",
                            code="LED_UNVERIFIED_RESISTOR",
                            message_pl=f"Upewnij się, że w obwodzie diody '{led.label}' znajduje się szeregowo rezystor 220Ω–1kΩ.",
                        )
                    )

    # 4. Check ungrounded "-" power rails if used
    for rail_id in ("RAIL:TP-", "RAIL:BP-"):
        if rail_id in uf.parent and nets_gnd and uf.find(rail_id) not in nets_gnd:
            issues.append(
                DrcIssue(
                    severity="warning",
                    code="UNCONNECTED_GND_RAIL",
                    message_pl=f"Używasz szyny masy ({rail_id.replace('RAIL:', '')}), ale nie jest ona jeszcze połączona przewodem z pinem GND mikrokontrolera!",
                )
            )

    plan.drc_issues = issues
    plan.drc_passed = not any(i.severity == "error" for i in issues)
    return plan
