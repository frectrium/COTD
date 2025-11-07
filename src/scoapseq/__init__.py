"""A tool for sequential SCOAP + COTD analysis."""

from __future__ import annotations

from typing import Dict

from . import celllib, cotd, report, seq_func, seq_scan
from .config import Config
from .graph import build_graph
from .normalize import normalize_netlist
from .verilog_parser import parse_verilog


def run_cotd_analysis(
    verilog_file: str, mode: str = "scan", k: int = 5
) -> Dict:
    """Run the full COTD analysis pipeline."""
    config = Config()

    parsed = parse_verilog(verilog_file)
    normalized = normalize_netlist(parsed, celllib)
    g = build_graph(normalized)

    top_inputs = set(normalized.inputs)
    top_outputs = set(normalized.outputs)
    ff_boundary = g.ff_boundaries

    if mode == "scan":
        cc_map, co_map = seq_scan.scan_mode_testability(
            g, ff_boundary, top_inputs, top_outputs, config
        )
    elif mode == "func-fixed":
        cc_map, co_map = seq_func.functional_fixed_point(
            g, ff_boundary, top_inputs, top_outputs, config
        )
    elif mode == "func-unroll":
        cc_map, co_map = seq_func.functional_unroll(
            g, ff_boundary, top_inputs, top_outputs, k, config
        )

    features, net_names = cotd.prepare_cotd_features(cc_map, co_map, config)
    cluster_results = cotd.find_clusters(features, net_names)
    trojan_gates = cotd.identify_trojan_gates(g, cluster_results)
    merged_results = report.merge_results(cc_map, co_map, cluster_results)

    return {"merged_report": merged_results, "trojan_gates": trojan_gates}
