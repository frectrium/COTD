from __future__ import annotations

from typing import Dict, Set, Tuple

from . import comb_pass
from .config import Config
from .graph import Graph, FFBoundary


def scan_mode_testability(
    g: Graph,
    ff_boundary: list[FFBoundary],
    top_inputs: Set[str],
    top_outputs: Set[str],
    config: Config,
) -> Tuple[Dict[str, Tuple[int, int]], Dict[str, int]]:
    """Calculate testability for scan mode."""
    sources = top_inputs.copy()
    sinks = top_outputs.copy()

    for ff in ff_boundary:
        if ff.d:
            sources.add(ff.d)
        if ff.q:
            sources.add(ff.q)
        if ff.qn:
            sources.add(ff.qn)

    cc_map = comb_pass.forward_cc(g, sources, config)
    co_map = comb_pass.backward_co(g, sinks, cc_map, config)

    return cc_map, co_map
