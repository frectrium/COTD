"""Runs a single forward (CC) and backward (CO) pass over a combinational graph.
"""

from __future__ import annotations



import re

from typing import Dict, Set, Tuple



import networkx as nx



from . import formulas

from .config import Config

from .graph import Graph



_LITERAL_RE = re.compile(r"\d+'[sS]?[bBdDhHoO][0-9a-fA-FxzXZ_]+|\d+")



def _is_literal(net: str) -> bool:

    return bool(_LITERAL_RE.fullmatch(net))



def forward_cc(

    g: Graph | nx.DiGraph, sources: Set[str], config: Config, initial_cc_map: Dict[str, Tuple[int, int]] = None

) -> Dict[str, Tuple[int, int]]:

    """Performs a forward topological traversal to calculate controllabilities.



    Args:

        g: The graph to traverse.

        sources: The set of primary input nets.

        config: The configuration object.

        initial_cc_map: An initial map of controllabilities.



    Returns:

        A mapping from each net name to its (CC0, CC1) tuple.

    """

    cc_map: Dict[str, Tuple[int, int]] = initial_cc_map or {}

    for pi in sources:

        if pi not in cc_map:

            cc_map[pi] = (config.default_pi_cost, config.default_pi_cost)



    all_nets = set(g.nodes)

    for net in all_nets:

        if _is_literal(net):

            if net == "1'b0":

                cc_map[net] = (0, config.large)

            elif net == "1'b1":

                cc_map[net] = (config.large, 0)



    if isinstance(g, Graph):

        order = g.topo_order(g.nodes)

    else:
        order = list(nx.topological_sort(g))

    for net in order:
        if net in sources:
            continue

        if isinstance(g, Graph):
            gate = g.fanin(net)
            if not gate:
                continue
            input_ccs = {pin: cc_map[input_net] for pin, input_net in gate.inputs.items()}
            prim = gate.primitive
            output = gate.output

            cc0, cc1 = formulas.cc_for_gate(
                prim=prim,
                input_ccs=input_ccs,
                gate_cost=config.gate_cost,
            )

            cc_map[output] = (cc0, cc1)
        else:
            if not g.in_degree(net) > 0:
                continue
            for pred in g.predecessors(net):
                gate_node = g.nodes[pred]
                if not gate_node:
                    continue
                input_pins = {g.edges[u, pred]["pin"]: u for u in g.predecessors(pred)}
                input_ccs = {pin: cc_map[input_net] for pin, input_net in input_pins.items()}
                prim = gate_node.get("primitive")
                if not prim:
                    continue
                output = net

                cc0, cc1 = formulas.cc_for_gate(
                    prim=prim,
                    input_ccs=input_ccs,
                    gate_cost=config.gate_cost,
                )

                cc_map[output] = (cc0, cc1)
    return cc_map


def backward_co(
    g: Graph | nx.DiGraph,
    sinks: Set[str],
    cc_map: Dict[str, Tuple[int, int]],
    config: Config,
    initial_co_map: Dict[str, int] = None,
) -> Dict[str, int]:
    """Performs a reverse topological traversal to calculate observabilities.

    Args:
        g: The graph to traverse.
        sinks: The set of primary output nets.
        cc_map: A map of controllabilities for each net.
        config: The configuration object.
        initial_co_map: An initial map of observabilities.

    Returns:
        A mapping from each net name to its CO value.
    """
    co_map: Dict[str, int] = initial_co_map or {}
    for po in sinks:
        if po not in co_map:
            co_map[po] = 0

    if isinstance(g, Graph):
        order = g.topo_order(g.nodes)
    else:
        order = list(nx.topological_sort(g))

    for net in reversed(order):
        if isinstance(g, Graph):
            gate = g.fanin(net)
            if not gate:
                if net in sinks and net not in co_map:
                    co_map[net] = 0
                continue
            output_net = gate.output
            input_pins = gate.inputs
            prim = gate.primitive

            if output_net not in co_map:
                continue

            output_co = co_map[output_net]
            input_ccs = {pin: cc_map[input_net] for pin, input_net in input_pins.items()}

            co_values = formulas.co_for_inputs(
                prim=prim,
                output_co=output_co,
                input_ccs=input_ccs,
                gate_cost=config.gate_cost,
            )

            for pin, net in input_pins.items():
                if pin in co_values:
                    co_map[net] = co_values[pin]
        else:
            if not g.in_degree(net) > 0:
                if net in sinks and net not in co_map:
                    co_map[net] = 0
                continue

            for pred in g.predecessors(net):
                gate_node = g.nodes[pred]
                if not gate_node:
                    continue
                output_net = net
                input_pins = {g.edges[u, pred]["pin"]: u for u in g.predecessors(pred)}
                prim = gate_node.get("primitive")
                if not prim:
                    continue

                if output_net not in co_map:
                    continue

                output_co = co_map[output_net]
                input_ccs = {pin: cc_map[input_net] for pin, input_net in input_pins.items()}

                co_values = formulas.co_for_inputs(
                    prim=prim,
                    output_co=output_co,
                    input_ccs=input_ccs,
                    gate_cost=config.gate_cost,
                )

                for pin, net in input_pins.items():
                    if pin in co_values:
                        co_map[net] = co_values[pin]
    return co_map
