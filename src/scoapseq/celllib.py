"""Cell library helpers for normalising technology-specific cells.

The module exposes a small registry of regex-driven factory functions capable of
recognising common combinational and sequential primitives (AND, MUX, FF, ...).
Each factory produces a :class:`CellSpec` describing the primitive type and a
mapping from raw pin names to canonical pin identifiers so downstream passes can
operate on a technology-independent view of the cell.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    Mapping,
    MutableMapping,
    Optional,
    Pattern,
    Tuple,
)


class CellLibError(Exception):
    """Base error raised by cell library helpers."""


class UnknownCellError(CellLibError):
    """Raised when a cell name cannot be matched to a primitive."""


class PinMappingError(CellLibError):
    """Raised when the pin mapping for a recognised cell is invalid or incomplete."""


def _normalize_pin_name(name: str) -> str:
    """Return an uppercase alphanumeric representation for fuzzy comparisons."""
    return re.sub(r"[^A-Z0-9]", "", name.upper())


SUPPLY_PIN_NAMES: set[str] = {
    "VDD",
    "VDDA",
    "VSSA",
    "VSS",
    "VCC",
    "GND",
    "VPWR",
    "VGND",
    "VNB",
    "VPB",
    "PWR",
}
_SUPPLY_PIN_NORMALIZED: set[str] = {_normalize_pin_name(name) for name in SUPPLY_PIN_NAMES}


class Primitive(str, Enum):
    """Primitive logic type supported by the cell library."""

    AND = "AND"
    OR = "OR"
    NAND = "NAND"
    NOR = "NOR"
    XOR = "XOR"
    XNOR = "XNOR"
    INV = "INV"
    BUF = "BUF"
    MUX2 = "MUX2"
    MUX4 = "MUX4"
    FF = "FF"


@dataclass(frozen=True)
class CellSpec:
    """Describe a resolved cell instance.

    Attributes:
        name: Original cell name provided by the technology library.
        prim: Primitive this cell name resolves to.
        pinmap: Mapping from raw pin names to canonical pin identifiers.
        attrs: Optional metadata such as fan-in counts or polarity flags.
    """

    name: str
    prim: Primitive
    pinmap: dict[str, str]
    attrs: dict[str, Any] | None = None


CellFactory = Callable[[re.Match[str], Mapping[str, str]], CellSpec]

OUTPUT_PREFERENCE: Tuple[str, ...] = ("Y", "ZN", "Z", "Q", "OUT", "F")


def _is_supply_pin(name: str) -> bool:
    """Return True if name corresponds to a known supply pin."""
    return _normalize_pin_name(name) in _SUPPLY_PIN_NORMALIZED


def _filter_functional_pins(raw_pins: Mapping[str, str]) -> MutableMapping[str, str]:
    """Drop supply pins and return a mutable copy of the remaining pin mapping."""
    return {pin: raw_pins[pin] for pin in raw_pins if not _is_supply_pin(pin)}


def _find_pin_by_candidate(pins: Mapping[str, str], candidate: str) -> Optional[str]:
    """Locate a pin whose normalised name matches the normalised candidate."""
    target = _normalize_pin_name(candidate)
    for raw in pins:
        if _normalize_pin_name(raw) == target:
            return raw
    return None


def _extract_output_pin(pins: Mapping[str, str], preferred: Iterable[str] = OUTPUT_PREFERENCE) -> Optional[str]:
    """Pick a likely output pin from the provided dictionary."""
    for candidate in preferred:
        match = _find_pin_by_candidate(pins, candidate)
        if match:
            return match
    for raw in pins:
        norm = _normalize_pin_name(raw)
        if norm.startswith("Q") and not norm.startswith("QN"):
            return raw
    return next(iter(pins)) if pins else None


def _logic_input_index(name: str) -> Optional[int]:
    """Return a zero-based input index inferred from a raw pin name."""
    norm = _normalize_pin_name(name)
    if not norm:
        return None
    if norm in {"A", "B", "C", "D", "E", "F"}:
        return ord(norm) - ord("A")
    match = re.match(r"^A(\d+)$", norm)
    if match:
        return max(int(match.group(1)) - 1, 0)
    match = re.match(r"^IN(\d+)$", norm)
    if match:
        value = int(match.group(1))
        return value - 1 if value else value
    match = re.match(r"^DIN(\d+)$", norm)
    if match:
        value = int(match.group(1))
        return value - 1 if value else value
    match = re.match(r"^I(\d+)$", norm)
    if match:
        return int(match.group(1))
    return None


def _order_logic_inputs(pins: Mapping[str, str]) -> list[str]:
    """Produce input pins sorted by inferred index, then lexicographically."""
    indexed: list[Tuple[int, str]] = []
    leftovers: list[str] = []
    for pin in pins:
        idx = _logic_input_index(pin)
        if idx is None:
            leftovers.append(pin)
        else:
            indexed.append((idx, pin))
    indexed.sort(key=lambda item: item[0])
    ordered = [pin for _, pin in indexed]
    ordered.extend(sorted(leftovers))
    return ordered


def _infer_input_count(raw_pins: Mapping[str, str]) -> int:
    """Infer fan-in by counting functional pins and subtracting the output."""
    pins = _filter_functional_pins(raw_pins)
    if not pins:
        return 0
    output_pin = _extract_output_pin(pins)
    return max(len(pins) - (1 if output_pin else 0), 0)


def _build_logic_pinmap(raw_pins: Mapping[str, str], fanin: int, primitive: Primitive) -> Tuple[dict[str, str], dict[str, Any]]:
    """Construct a pin map for logic gates with a single output."""
    pins = _filter_functional_pins(raw_pins)
    pinmap: dict[str, str] = {}
    attrs: dict[str, Any] = {}
    output_pin = _extract_output_pin(pins)
    if not output_pin:
        raise PinMappingError(f"Unable to locate output pin for {primitive.value} gate")
    pinmap[output_pin] = "Y"
    pins.pop(output_pin, None)
    ordered_inputs = _order_logic_inputs(pins)
    selected_inputs = ordered_inputs[:fanin]
    if len(selected_inputs) < fanin:
        raise PinMappingError(
            f"{primitive.value} gate expected {fanin} inputs, found {len(selected_inputs)}"
        )
    for idx, raw in enumerate(selected_inputs):
        canonical = chr(ord("A") + idx)
        pinmap[raw] = canonical
    return pinmap, attrs


def _extract_gate_fanin(match: re.Match[str], raw_pins: Mapping[str, str], default: int = 2) -> int:
    """Extract fan-in from a regex match group or fall back to inference."""
    group = match.groupdict().get("fanin")
    if group:
        try:
            value = int(group)
            if value > 0:
                return value
        except ValueError:
            pass
    inferred = _infer_input_count(raw_pins)
    return inferred if inferred else default


def _logic_gate_factory(primitive: Primitive, default_fanin: int = 2) -> CellFactory:
    """Create a factory for standard combinational gates."""

    def factory(match: re.Match[str], raw_pins: Mapping[str, str]) -> CellSpec:
        fanin = _extract_gate_fanin(match, raw_pins, default=default_fanin)
        if fanin <= 0:
            raise PinMappingError(f"{primitive.value} gate must have at least one input")
        pinmap, attrs = _build_logic_pinmap(raw_pins, fanin, primitive)
        attrs["fanin"] = fanin
        return CellSpec(name=match.string, prim=primitive, pinmap=pinmap, attrs=attrs or None)

    return factory


def _unary_gate_factory(primitive: Primitive) -> CellFactory:
    """Create a factory for unary combinational gates such as INV and BUF."""

    def factory(match: re.Match[str], raw_pins: Mapping[str, str]) -> CellSpec:
        pinmap, attrs = _build_logic_pinmap(raw_pins, fanin=1, primitive=primitive)
        return CellSpec(name=match.string, prim=primitive, pinmap=pinmap, attrs=attrs or None)

    return factory


def _strip_inversion_suffix(raw_name: str) -> Tuple[str, bool]:
    """Strip standard active-low suffixes and return base name alongside polarity."""
    norm = _normalize_pin_name(raw_name)
    if norm == "SIN":
        return norm, False
    for suffix in ("BAR", "B_", "N_", "L_", "B", "N"):
        if norm.endswith(suffix):
            return norm[: -len(suffix)], True
    return norm, False


def _looks_like_select(name: str) -> bool:
    """Heuristic: return True if pin resembles a selector input."""
    norm = _normalize_pin_name(name)
    return norm.startswith("S") and not norm.startswith(("SDIN", "SET"))


def _infer_mux_data_index(name: str) -> Optional[int]:
    """Derive an index for multiplexer data inputs."""
    norm = _normalize_pin_name(name)
    if not norm:
        return None
    if norm in {"A", "B", "C", "D"}:
        return ord(norm) - ord("A")
    match = re.match(r"^(?:D|I)(\d+)$", norm)
    if match:
        return int(match.group(1))
    match = re.match(r"^DATA(\d+)$", norm)
    if match:
        return int(match.group(1))
    match = re.match(r"^DIN(\d+)$", norm)
    if match:
        value = int(match.group(1))
        return value - 1 if value else value
    match = re.match(r"^IN(\d+)$", norm)
    if match:
        value = int(match.group(1))
        return value - 1 if value else value
    return None


def _collect_mux_data_pins(pins: MutableMapping[str, str], count: int) -> list[str]:
    """Collect and remove data input pins for a multiplexer."""
    candidates: list[Tuple[int, str]] = []
    for pin in pins:
        idx = _infer_mux_data_index(pin)
        if idx is not None:
            candidates.append((idx, pin))
    candidates.sort(key=lambda item: item[0])

    result: list[Tuple[int, str]] = []
    used_raw: set[str] = set()
    used_idx: set[int] = set()
    for idx, raw in candidates:
        if idx in used_idx or idx >= count:
            continue
        result.append((idx, raw))
        used_idx.add(idx)
        used_raw.add(raw)
        if len(result) == count:
            break

    if len(result) < count:
        for pin in pins:
            if pin in used_raw or _looks_like_select(pin):
                continue
            idx = len(result)
            result.append((idx, pin))
            used_raw.add(pin)
            if len(result) == count:
                break

    result.sort(key=lambda item: item[0])
    for _, raw in result:
        pins.pop(raw, None)
    return [raw for _, raw in result]


def _infer_select_index(base_name: str, count: int) -> Optional[int]:
    """Convert a normalised select base name into a zero-based index."""
    if base_name in {"S", "SEL"}:
        return 0
    match = re.match(r"^S(\d+)$", base_name)
    if match:
        return int(match.group(1))
    match = re.match(r"^SEL(\d+)$", base_name)
    if match:
        return int(match.group(1))
    if count == 1 and base_name.startswith("S"):
        return 0
    return None


def _collect_mux_select_pins(pins: MutableMapping[str, str], count: int) -> list[Tuple[int, str, bool]]:
    """Collect select pins along with their inferred indices and polarity."""
    candidates: list[Tuple[int, str, bool]] = []
    for pin in pins:
        base, inverted = _strip_inversion_suffix(pin)
        idx = _infer_select_index(base, count)
        if idx is not None:
            candidates.append((idx, pin, inverted))
    candidates.sort(key=lambda item: item[0])

    result: list[Tuple[int, str, bool]] = []
    used_idx: set[int] = set()
    used_raw: set[str] = set()
    for idx, raw, inverted in candidates:
        if idx in used_idx or idx >= count:
            continue
        result.append((idx, raw, inverted))
        used_idx.add(idx)
        used_raw.add(raw)
        if len(result) == count:
            break

    if len(result) < count:
        for pin in pins:
            if pin in used_raw:
                continue
            base, inverted = _strip_inversion_suffix(pin)
            if not _looks_like_select(base):
                continue
            idx = len(result)
            result.append((idx, pin, inverted))
            used_raw.add(pin)
            if len(result) == count:
                break

    result.sort(key=lambda item: item[0])
    for _, raw, _ in result:
        pins.pop(raw, None)
    return result


def _build_mux_pinmap(raw_pins: Mapping[str, str], data_count: int, select_count: int) -> Tuple[dict[str, str], dict[str, Any]]:
    """Construct canonical pin mapping for multiplexers."""
    pins = _filter_functional_pins(raw_pins)
    pinmap: dict[str, str] = {}
    attrs: dict[str, Any] = {"data_inputs": data_count}

    output_pin = _extract_output_pin(pins)
    if not output_pin:
        raise PinMappingError("Multiplexer is missing an output pin")
    pinmap[output_pin] = "Y"
    pins.pop(output_pin, None)

    data_pins = _collect_mux_data_pins(pins, data_count)
    if len(data_pins) < data_count:
        raise PinMappingError(f"Multiplexer expected {data_count} data inputs, found {len(data_pins)}")
    for idx, raw in enumerate(data_pins):
        pinmap[raw] = f"D{idx}"

    select_info = _collect_mux_select_pins(pins, select_count)
    if len(select_info) < select_count:
        raise PinMappingError(
            f"Multiplexer expected {select_count} select inputs, found {len(select_info)}"
        )
    select_inversion: dict[str, bool] = {}
    for idx, raw, inverted in select_info:
        canonical = "S" if select_count == 1 else f"S{idx}"
        pinmap[raw] = canonical
        if inverted:
            select_inversion[canonical] = True

    if select_inversion:
        if select_count == 1 and len(select_inversion) == 1:
            attrs["select_inverted"] = True
        else:
            attrs["select_inverted"] = select_inversion

    return pinmap, attrs


def _mux_factory(primitive: Primitive, data_count: int, select_count: int) -> CellFactory:
    """Create a factory for multiplexers."""

    def factory(match: re.Match[str], raw_pins: Mapping[str, str]) -> CellSpec:
        pinmap, attrs = _build_mux_pinmap(raw_pins, data_count=data_count, select_count=select_count)
        return CellSpec(name=match.string, prim=primitive, pinmap=pinmap, attrs=attrs or None)

    return factory


def _pop_pin(pins: MutableMapping[str, str], candidates: Iterable[str]) -> Optional[str]:
    """Remove and return the first pin that matches one of the candidate names."""
    for candidate in candidates:
        match = _find_pin_by_candidate(pins, candidate)
        if match:
            pins.pop(match, None)
            return match
    return None


def _pop_clock_pin(pins: MutableMapping[str, str]) -> Tuple[Optional[str], bool]:
    """Remove and return the clock pin alongside its polarity."""
    for pin in list(pins):
        base, inverted = _strip_inversion_suffix(pin)
        if base in {"CLK", "CK", "CP"}:
            pins.pop(pin, None)
            return pin, inverted
    return None, False


def _pop_scan_enable_pin(pins: MutableMapping[str, str]) -> Tuple[Optional[str], bool]:
    """Remove and return the scan enable pin if present."""
    for pin in list(pins):
        base, inverted = _strip_inversion_suffix(pin)
        if base in {"SSEL", "SE", "SCE", "SCANEN", "SCANENABLE", "SCANENABLE0"}:
            pins.pop(pin, None)
            return pin, inverted
    return None, False


def _ff_factory(match: re.Match[str], raw_pins: Mapping[str, str]) -> CellSpec:
    """Factory for flip-flops with optional scan pins."""
    pins = _filter_functional_pins(raw_pins)
    pinmap: dict[str, str] = {}
    attrs: dict[str, Any] = {}
    select_inverted: dict[str, bool] = {}

    d_pin = _pop_pin(pins, ("D", "DI", "DATA", "DIN"))
    if d_pin:
        pinmap[d_pin] = "D"
    q_pin = _pop_pin(pins, ("Q",))
    if q_pin:
        pinmap[q_pin] = "Q"
    qn_pin = _pop_pin(pins, ("QN", "QB", "QNOUT"))
    if qn_pin:
        pinmap[qn_pin] = "QN"

    clk_pin, clk_inverted = _pop_clock_pin(pins)
    if clk_pin:
        pinmap[clk_pin] = "CLK"
        if clk_inverted:
            attrs["clock_inverted"] = True

    sdin_pin = _pop_pin(pins, ("SDIN", "SDI", "SIN", "SI", "SCANIN", "SCD"))
    if sdin_pin:
        pinmap[sdin_pin] = "SDIN"

    ssel_pin, ssel_inverted = _pop_scan_enable_pin(pins)
    if ssel_pin:
        pinmap[ssel_pin] = "SSEL"
        if ssel_inverted:
            select_inverted["SSEL"] = True

    present = set(pinmap.values())
    if "D" not in present or "CLK" not in present:
        missing = sorted({"D", "CLK"} - present)
        raise PinMappingError(f"Flip-flop '{match.string}' is missing required pins: {missing}")
    if "Q" not in present and "QN" not in present:
        raise PinMappingError(f"Flip-flop '{match.string}' must provide at least one of Q or QN")

    if select_inverted:
        attrs["select_inverted"] = (
            True if len(select_inverted) == 1 else select_inverted
        )

    return CellSpec(name=match.string, prim=Primitive.FF, pinmap=pinmap, attrs=attrs or None)


CELL_FACTORY_REGISTRY: Dict[Pattern[str], CellFactory] = {
    re.compile(r"\bnand(?P<fanin>\d+)?", re.IGNORECASE): _logic_gate_factory(Primitive.NAND),
    re.compile(r"\bnnd(?P<fanin>\d+)?", re.IGNORECASE): _logic_gate_factory(Primitive.NAND),
    re.compile(r"\bnor(?P<fanin>\d+)?", re.IGNORECASE): _logic_gate_factory(Primitive.NOR),
    re.compile(r"\band(?P<fanin>\d+)?", re.IGNORECASE): _logic_gate_factory(Primitive.AND),
    re.compile(r"\bor(?P<fanin>\d+)?", re.IGNORECASE): _logic_gate_factory(Primitive.OR),
    re.compile(r"\bxnor(?P<fanin>\d+)?", re.IGNORECASE): _logic_gate_factory(Primitive.XNOR, default_fanin=2),
    re.compile(r"\bxnr(?P<fanin>\d+)?", re.IGNORECASE): _logic_gate_factory(Primitive.XNOR, default_fanin=2),
    re.compile(r"\bxor(?P<fanin>\d+)?", re.IGNORECASE): _logic_gate_factory(Primitive.XOR, default_fanin=2),
    re.compile(r"\binv[a-z0-9_]*", re.IGNORECASE): _unary_gate_factory(Primitive.INV),
    re.compile(r"\bbuf[a-z0-9_]*", re.IGNORECASE): _unary_gate_factory(Primitive.BUF),
    re.compile(r"\bhi\d+[a-z0-9_]*", re.IGNORECASE): _unary_gate_factory(Primitive.BUF),
    re.compile(r"\bi\d+[a-z0-9_]*", re.IGNORECASE): _unary_gate_factory(Primitive.BUF),
    re.compile(r"\bib\d+[a-z0-9_]*", re.IGNORECASE): _unary_gate_factory(Primitive.INV),
    re.compile(r"\bmux2", re.IGNORECASE): _mux_factory(Primitive.MUX2, data_count=2, select_count=1),
    re.compile(r"\bmx2", re.IGNORECASE): _mux_factory(Primitive.MUX2, data_count=2, select_count=1),
    re.compile(r"\bmux4", re.IGNORECASE): _mux_factory(Primitive.MUX4, data_count=4, select_count=2),
    re.compile(r"\bmx4", re.IGNORECASE): _mux_factory(Primitive.MUX4, data_count=4, select_count=2),
    re.compile(r"\b(?:[sd]*d)?ff[a-z0-9_]*", re.IGNORECASE): _ff_factory,
    re.compile(r"\bmxi[0-9]*s[0-9]*", re.IGNORECASE): _mux_factory(Primitive.MUX2, data_count=2, select_count=1),
    re.compile(r"\boai[0-9]*s[0-9]*", re.IGNORECASE): _logic_gate_factory(Primitive.NAND),
    re.compile(r"\baoai[0-9]*s[0-9]*", re.IGNORECASE): _logic_gate_factory(Primitive.NOR),
    re.compile(r"\baoi[0-9]*s[0-9]*", re.IGNORECASE): _logic_gate_factory(Primitive.NOR),
}


def resolve_cell(cell_name: str, raw_pins: Mapping[str, str]) -> CellSpec:
    """Resolve a technology-specific cell name into a canonical specification.

    Args:
        cell_name: Name of the library cell instance, e.g. ``"NOR2X1"``.
        raw_pins: Mapping from raw pin names to net names observed in the netlist.

    Returns:
        A :class:`CellSpec` describing the primitive and canonical pin mapping.

    Raises:
        UnknownCellError: If no registered factory recognises the supplied cell.
        PinMappingError: If a recognised cell cannot be normalised due to missing pins.
    """
    for pattern, factory in CELL_FACTORY_REGISTRY.items():
        match = pattern.search(cell_name)
        if not match:
            continue
        return factory(match, raw_pins)
    raise UnknownCellError(f"Unsupported cell '{cell_name}'")


__all__ = [
    "Primitive",
    "CellSpec",
    "CELL_FACTORY_REGISTRY",
    "resolve_cell",
    "CellLibError",
    "UnknownCellError",
    "PinMappingError",
]
