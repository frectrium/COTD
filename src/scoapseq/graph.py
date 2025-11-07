"""Graph construction utilities over canonical SCOAP netlists."""

from __future__ import annotations

import re
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Sequence, Set, Tuple

from .celllib import Primitive
from .normalize import CanonicalInstance, NormalizedNetlist

__all__ = [
    "Gate",
    "FFBoundary",
    "Graph",
    "build_graph",
]

_LITERAL_RE = re.compile(r"\d+'[sS]?[bBdDhHoO][0-9a-fA-FxzXZ_]+|\d+")


@dataclass(frozen=True)
class Gate:
    """Combinational gate represented as an edge in the net graph."""

    primitive: Primitive
    name: str
    inputs: Mapping[str, str]
    output: str
    attrs: Mapping[str, object]


@dataclass(frozen=True)
class FFBoundary:
    """Describe a flip-flop boundary in the netlist."""

    name: str
    d: str
    q: str | None
    qn: str | None
    sdin: str | None
    ssel: str | None
    clk: str | None


class Graph:
    """Directed graph spanning combinational connectivity between nets."""

    def __init__(
        self,
        *,
        nodes: Set[str],
        drivers: Dict[str, Gate],
        fanout: Dict[str, List[Gate]],
        ff_boundaries: List[FFBoundary],
    ) -> None:
        self._nodes = nodes
        self._drivers = drivers
        self._fanout = fanout
        self._ff_boundaries = ff_boundaries

    @property
    def nodes(self) -> Set[str]:
        """Return all known nets."""
        return set(self._nodes)

    @property
    def ff_boundaries(self) -> Sequence[FFBoundary]:
        """Return all detected flip-flop boundaries."""
        return tuple(self._ff_boundaries)

    def fanin(self, net: str) -> Gate | None:
        """Return the gate that drives ``net``, if any."""
        return self._drivers.get(net)

    def fanout(self, net: str) -> Sequence[Gate]:
        """Return combinational gates fed by ``net``."""
        return tuple(self._fanout.get(net, ()))

    def topo_order(self, cone_nodes: Iterable[str]) -> List[str]:
        """Topologically sort the supplied cone ignoring sequential edges."""
        cone = set(cone_nodes)
        indegree: Dict[str, int] = {net: 0 for net in cone}

        for net in cone:
            gate = self._drivers.get(net)
            if not gate:
                continue
            indegree[net] = sum(
                1
                for input_net in gate.inputs.values()
                if input_net in cone and not _is_literal(input_net)
            )

        queue = deque(net for net, deg in indegree.items() if deg == 0)
        order: List[str] = []

        while queue:
            net = queue.popleft()
            if net not in cone:
                continue
            order.append(net)
            for gate in self._fanout.get(net, []):
                out = gate.output
                if out not in cone:
                    continue
                indegree[out] -= 1
                if indegree[out] == 0:
                    queue.append(out)

        if len(order) != len(cone):
            missing = cone - set(order)
            raise ValueError(f"Cycle detected within cone: {sorted(missing)}")

        return order

    def slice_combinational_cone(
        self,
        sources: Iterable[str],
        sinks: Iterable[str],
    ) -> Tuple[List[Gate], List[str]]:
        """Extract the combinational cone between ``sources`` and ``sinks``."""
        source_set = set(sources)
        cone: Set[str] = set()
        stack = list(sinks)

        while stack:
            net = stack.pop()
            if net in cone:
                continue
            cone.add(net)
            if net in source_set:
                continue
            driver = self._drivers.get(net)
            if not driver:
                continue
            for input_net in driver.inputs.values():
                if _is_literal(input_net):
                    continue
                stack.append(input_net)

        topo = self.topo_order(cone)
        ordered_gates: List[Gate] = []
        seen_gate_names: Set[str] = set()
        for net in topo:
            gate = self._drivers.get(net)
            if not gate:
                continue
            if gate.name in seen_gate_names:
                continue
            ordered_gates.append(gate)
            seen_gate_names.add(gate.name)

        return ordered_gates, topo


def build_graph(netlist: NormalizedNetlist) -> Graph:
    """Build a combinational graph from a normalised netlist."""

    nodes: Set[str] = set(netlist.inputs) | set(netlist.outputs) | set(netlist.wires)
    drivers: Dict[str, Gate] = {}
    fanout: Dict[str, List[Gate]] = defaultdict(list)
    ff_boundaries: List[FFBoundary] = []

    for inst in netlist.instances:
        if inst.primitive is Primitive.FF:
            pins = inst.pins
            d_net = pins.get("D")
            if not d_net:
                raise ValueError(f"Flip-flop '{inst.name}' missing D pin")
            ff_boundaries.append(
                FFBoundary(
                    name=inst.name,
                    d=d_net,
                    q=pins.get("Q"),
                    qn=pins.get("QN"),
                    sdin=pins.get("SDIN"),
                    ssel=pins.get("SSEL"),
                    clk=pins.get("CLK"),
                )
            )
            for net in pins.values():
                if net:
                    nodes.add(net)
            continue

        gate = _gate_from_instance(inst)
        output_net = gate.output
        if output_net in drivers:
            raise ValueError(f"Multiple drivers detected for net '{output_net}'")
        drivers[output_net] = gate
        nodes.add(output_net)

        for input_net in gate.inputs.values():
            nodes.add(input_net)
            fanout[input_net].append(gate)

    return Graph(nodes=nodes, drivers=drivers, fanout=fanout, ff_boundaries=ff_boundaries)


def _gate_from_instance(instance: CanonicalInstance) -> Gate:
    pins = dict(instance.pins)
    try:
        output = pins.pop("Y")
    except KeyError as exc:
        raise ValueError(f"Instance '{instance.name}' lacks canonical output 'Y'") from exc
    inputs = {pin: net for pin, net in sorted(pins.items())}
    attrs = dict(instance.attrs or {})
    return Gate(
        primitive=instance.primitive,
        name=instance.name,
        inputs=inputs,
        output=output,
        attrs=attrs,
    )


def _is_literal(net: str) -> bool:
    return bool(net) and bool(_LITERAL_RE.fullmatch(net))