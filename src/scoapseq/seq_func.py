"""Functional sequential testability calculations."""

from __future__ import annotations

from typing import Dict, Set, Tuple

import networkx as nx

from . import comb_pass, formulas
from .config import Config
from .graph import FFBoundary, Graph


def functional_fixed_point(
    g: Graph, ff_boundary: list[FFBoundary], top_inputs: Set[str], top_outputs: Set[str], config: Config
) -> Tuple[Dict[str, Tuple[int, int]], Dict[str, int]]:
    """Iteratively calculate sequential testability values until they converge."""
    cc_map: Dict[str, Tuple[int, int]] = {net: (config.large, config.large) for net in g.nodes}
    co_map: Dict[str, int] = {net: config.large for net in g.nodes}

    for net in top_inputs:
        cc_map[net] = (1, 1)
    for net in top_outputs:
        co_map[net] = 0
    for ff in ff_boundary:
        if ff.q:
            cc_map[ff.q] = (config.large, config.large)
        if ff.d:
            co_map[ff.d] = config.large

    for i in range(config.max_iter):
        prev_cc_map = cc_map.copy()
        prev_co_map = co_map.copy()

        # Forward pass
        q_nets = {ff.q for ff in ff_boundary if ff.q}
        sources = top_inputs.union(q_nets)
        cc_map = comb_pass.forward_cc(g, sources, config, initial_cc_map=cc_map)

        # Update sequential CCs
        for ff in ff_boundary:
            if ff.d and ff.q and ff.d in cc_map and ff.q in cc_map:
                cc0_d, cc1_d = cc_map[ff.d]
                cc0_q, cc1_q = cc_map[ff.q]
                cc_map[ff.q] = (min(cc0_q, cc0_d + 1), min(cc1_q, cc1_d + 1))

        # Backward pass
        sinks = top_outputs.union(q_nets)
        co_map = comb_pass.backward_co(g, sinks, cc_map, config, initial_co_map=co_map)

        # Update sequential COs
        for ff in ff_boundary:
            if ff.d and ff.q and ff.d in co_map and ff.q in co_map:
                co_d = co_map[ff.d]
                co_q = co_map[ff.q]
                co_map[ff.d] = min(co_d, co_q + 1)

        if cc_map == prev_cc_map and co_map == prev_co_map:
            break

    return cc_map, co_map

def functional_unroll(
    g: Graph, ff_boundary: list[FFBoundary], top_inputs: Set[str], top_outputs: Set[str], k: int, config: Config
) -> Tuple[Dict[str, Tuple[int, int]], Dict[str, int]]:
    """Unroll the circuit k times to calculate sequential testability."""
    unrolled_g = nx.DiGraph()
    
    # Unroll graph
    for t in range(k):
        # Add nodes
        for node in g.nodes:
            unrolled_g.add_node(f"{node}@{t}")

        # Add combinational gates
        for net in g.nodes:
            gate = g.fanin(net)
            if gate:
                unrolled_g.add_node(f"{gate.name}@{t}", primitive=gate.primitive)
                for pin, input_net in gate.inputs.items():
                    unrolled_g.add_edge(f"{input_net}@{t}", f"{gate.name}@{t}", pin=pin)
                unrolled_g.add_edge(f"{gate.name}@{t}", f"{gate.output}@{t}")

    # Stitch frames
    for t in range(k - 1):
        for ff in ff_boundary:
            if ff.d and ff.q:
                unrolled_g.add_node(f"ff_{ff.name}@{t}", primitive=formulas.Primitive.BUF)
                unrolled_g.add_edge(f"{ff.d}@{t}", f"ff_{ff.name}@{t}", pin="A")
                unrolled_g.add_edge(f"ff_{ff.name}@{t}", f"{ff.q}@{t+1}")

    # Run CC and CO passes
    sources = {f"{net}@{t}" for net in top_inputs for t in range(k)} | \
              {f"{ff.q}@0" for ff in ff_boundary if ff.q}
    sinks = {f"{net}@{t}" for net in top_outputs for t in range(k)}

    cc_map = comb_pass.forward_cc(unrolled_g, sources, config)
    co_map = comb_pass.backward_co(unrolled_g, sinks, cc_map, config)

    # Aggregate results
    agg_cc_map: Dict[str, Tuple[int, int]] = {}
    agg_co_map: Dict[str, int] = {}

    for net in g.nodes:
        cc0_vals = [cc_map.get(f"{net}@{t}", (config.large, config.large))[0] for t in range(k)]
        cc1_vals = [cc_map.get(f"{net}@{t}", (config.large, config.large))[1] for t in range(k)]
        co_vals = [co_map.get(f"{net}@{t}", config.large) for t in range(k)]
        agg_cc_map[net] = (min(cc0_vals), min(cc1_vals))
        agg_co_map[net] = min(co_vals)

    return agg_cc_map, agg_co_map
