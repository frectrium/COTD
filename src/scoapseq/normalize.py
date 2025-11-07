"""Utilities for canonicalising parsed netlists against the cell library."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, MutableMapping, Sequence, Set, Tuple

from .celllib import PinMappingError, Primitive, UnknownCellError


class NormalizationError(RuntimeError):
    """Raised when a netlist cannot be normalised."""


@dataclass(frozen=True)
class CanonicalInstance:
    """Represent a primitive instance with canonical pins."""

    primitive: Primitive
    name: str
    pins: Mapping[str, str]
    attrs: Mapping[str, object] | None = None


@dataclass(frozen=True)
class NormalizedNetlist:
    """Canonical netlist structure produced by :func:`normalize_netlist`."""

    module_name: str
    inputs: Set[str]
    outputs: Set[str]
    wires: Set[str]
    instances: Sequence[CanonicalInstance]
    assigns: Sequence[Tuple[str, str]] = ()


_SANITISE_RE = re.compile(r"[^A-Za-z0-9_]")
_LITERAL_RE = re.compile(r"\d+'[sS]?[bBdDhHoO][0-9a-fA-FxzXZ_]+|\d+")


class _NameAllocator:
    """Simple helper for generating unique names."""

    def __init__(self, used: Iterable[str]):
        self._used: Set[str] = set(used)
        self._counters: defaultdict[str, int] = defaultdict(int)

    def new(self, base: str) -> str:
        prefix = self._sanitise(base)
        while True:
            self._counters[prefix] += 1
            candidate = f"{prefix}_{self._counters[prefix]}"
            if candidate not in self._used:
                self._used.add(candidate)
                return candidate

    @staticmethod
    def _sanitise(base: str) -> str:
        cleaned = _SANITISE_RE.sub("_", base)
        if not cleaned:
            cleaned = "tmp"
        if cleaned[0].isdigit():
            cleaned = f"n_{cleaned}"
        return f"__norm_{cleaned}"


def normalize_netlist(netlist, celllib) -> NormalizedNetlist:
    """Convert a parsed netlist into canonical primitive instances.

    Args:
        netlist: Parsed netlist produced by :func:`parse_verilog`.
        celllib: Module exposing ``resolve_cell`` that returns :class:`CellSpec`.

    Returns:
        :class:`NormalizedNetlist` with canonical instances.
    """

    inputs = set(netlist.inputs)
    outputs = set(netlist.outputs)
    wires = set(netlist.wires)

    instances: List[CanonicalInstance] = []

    used_instance_names = {name for _, name, _ in netlist.instances}
    instance_allocator = _NameAllocator(used_instance_names)

    used_nets = set(inputs) | set(outputs) | set(wires)
    net_allocator = _NameAllocator(used_nets)

    # Replace assigns with pseudo buffer instances.
    for idx, (target, driver) in enumerate(netlist.assigns, start=1):
        inst_name = instance_allocator.new(f"assign_buf_{idx}")
        instances.append(
            CanonicalInstance(
                primitive=Primitive.BUF,
                name=inst_name,
                pins={"A": driver, "Y": target},
                attrs=None,
            )
        )

    # Normalise the declared instances.
    for cell_name, inst_name, pinmap in netlist.instances:
        try:
            canonical_instances = _canonicalise_instance(
                cell_name=cell_name,
                inst_name=inst_name,
                pinmap=pinmap,
                celllib=celllib,
                net_allocator=net_allocator,
                instance_allocator=instance_allocator,
                wires=wires,
            )
        except UnknownCellError:
            raise
        except PinMappingError as exc:
            raise NormalizationError(f"Failed to normalise instance '{inst_name}': {exc}") from exc
        instances.extend(canonical_instances)

    # Instances may introduce additional nets; ensure they are tracked.
    for inst in instances:
        for net in inst.pins.values():
            if net in inputs or net in outputs:
                continue
            if _is_literal(net):
                continue
            wires.add(net)

    return NormalizedNetlist(
        module_name=netlist.module_name,
        inputs=inputs,
        outputs=outputs,
        wires=wires,
        instances=instances,
        assigns=(),
    )


def _canonicalise_instance(
    cell_name: str,
    inst_name: str,
    pinmap: Mapping[str, str],
    *,
    celllib,
    net_allocator: _NameAllocator,
    instance_allocator: _NameAllocator,
    wires: Set[str],
) -> List[CanonicalInstance]:
    """Create canonical instance(s) for a single cell."""

    raw_pins = {pin.lstrip("."): net for pin, net in pinmap.items()}
    cell_spec = celllib.resolve_cell(cell_name, raw_pins)

    canonical_pinmap: Dict[str, str] = {}
    for raw_name, canonical_name in cell_spec.pinmap.items():
        try:
            canonical_pinmap[canonical_name] = raw_pins[raw_name]
        except KeyError as exc:
            raise NormalizationError(
                f"Instance '{inst_name}' missing connection for pin '{raw_name}'"
            ) from exc

    supplemental_instances: List[CanonicalInstance] = []
    supplemental_instances.extend(
        _normalise_mux_selects(
            inst_name=inst_name,
            primitive=cell_spec.prim,
            canonical_pins=canonical_pinmap,
            attrs=cell_spec.attrs or {},
            net_allocator=net_allocator,
            instance_allocator=instance_allocator,
            wires=wires,
        )
    )

    current_instance = CanonicalInstance(
        primitive=cell_spec.prim,
        name=inst_name,
        pins=canonical_pinmap,
        attrs=cell_spec.attrs or {},
    )
    supplemental_instances.append(current_instance)
    return supplemental_instances


def _normalise_mux_selects(
    *,
    inst_name: str,
    primitive: Primitive,
    canonical_pins: MutableMapping[str, str],
    attrs: Mapping[str, object],
    net_allocator: _NameAllocator,
    instance_allocator: _NameAllocator,
    wires: Set[str],
) -> List[CanonicalInstance]:
    """Add inverters for active-low select pins so selects are active-high."""

    if primitive not in {Primitive.MUX2, Primitive.MUX4}:
        return []

    select_info = attrs.get("select_inverted")
    if not select_info:
        return []

    inverted_selects: List[str] = []
    if isinstance(select_info, bool):
        if select_info:
            inverted_selects.append("S")
    elif isinstance(select_info, Mapping):
        inverted_selects.extend([sel for sel, flag in select_info.items() if flag])

    supplemental_instances: List[CanonicalInstance] = []
    for select_pin in inverted_selects:
        if select_pin not in canonical_pins:
            raise NormalizationError(
                f"Instance '{inst_name}' missing canonical select pin '{select_pin}'"
            )
        original_net = canonical_pins[select_pin]
        inverted_net = net_allocator.new(f"{inst_name}_{select_pin}_sel")
        wires.add(inverted_net)
        inv_name = instance_allocator.new(f"{inst_name}_{select_pin}_inv")
        supplemental_instances.append(
            CanonicalInstance(
                primitive=Primitive.INV,
                name=inv_name,
                pins={"A": original_net, "Y": inverted_net},
                attrs=None,
            )
        )
        canonical_pins[select_pin] = inverted_net

    return supplemental_instances


def _is_literal(net: str) -> bool:
    return bool(_LITERAL_RE.fullmatch(net))
