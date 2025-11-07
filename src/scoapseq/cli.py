"""Command-line interface for the SCOAPseq tool."""

from __future__ import annotations

from pathlib import Path

import click

from . import celllib, cotd, report, seq_func, seq_scan
from .config import Config
from .graph import build_graph
from .normalize import normalize_netlist
from .verilog_parser import parse_verilog


@click.command()
@click.argument("verilog_file", type=click.Path(exists=True))
@click.option("--mode", type=click.Choice(["scan", "func-fixed", "func-unroll"]), default="func-fixed")
@click.option("--k", type=int, default=3)
@click.option("--out-csv", type=click.Path())
@click.option("--out-json", type=click.Path())
@click.option("--out-plot", type=click.Path())
@click.option("--top-limit", type=int, default=10)
def main(verilog_file, mode, k, out_csv, out_json, out_plot, top_limit):
    """Run the SCOAPseq tool."""
    config = Config()

    click.echo("Loading netlist...")
    parsed = parse_verilog(Path(verilog_file).read_text())
    normalized = normalize_netlist(parsed, celllib)
    g = build_graph(normalized)

    click.echo("Running SCOAP pass...")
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

    click.echo("Running COTD detection...")
    features, net_names = cotd.prepare_cotd_features(cc_map, co_map, config)
    cluster_results = cotd.find_clusters(features, net_names)

    click.echo("Running COTD recovery...")
    trojan_gates = cotd.identify_trojan_gates(g, cluster_results)

    click.echo("Generating report...")
    merged_results = report.merge_results(cc_map, co_map, cluster_results)
    table = report.pretty_table(merged_results, top_n=top_limit)
    click.echo(table)

    if trojan_gates:
        click.echo(f"Identified Trojan gates: {trojan_gates}")
    else:
        click.echo("No Trojan gates identified.")

    if out_csv:
        report.to_csv(merged_results, out_csv)
    if out_json:
        report.to_json(merged_results, out_json)
    if out_plot:
        report.plot_clusters(features, net_names, cluster_results, out_plot)


if __name__ == "__main__":
    main()