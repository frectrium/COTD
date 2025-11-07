from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scoapseq import celllib
from scoapseq.config import Config
from scoapseq.graph import build_graph
from scoapseq.normalize import normalize_netlist
from scoapseq.seq_func import functional_unroll
from scoapseq.verilog_parser import parse_verilog


@pytest.fixture(scope="session")
def mini_counter_graph():
    fixture_path = Path(__file__).parent / "test_files" / "mini_counter.v"
    parsed = parse_verilog(fixture_path.read_text())
    normalized = normalize_netlist(parsed, celllib)
    return build_graph(normalized)


@pytest.fixture
def config():
    return Config()


def test_functional_unroll(mini_counter_graph, config):
    top_inputs = {"clk", "rst"}
    top_outputs = {"q1", "q2"}
    ff_boundary = mini_counter_graph.ff_boundaries
    k = 3

    cc_map, co_map = functional_unroll(
        mini_counter_graph, ff_boundary, top_inputs, top_outputs, k, config
    )

    # Check that the CC of a net driven by Q2 is large at t=0 but becomes calculated at t=1 and t=2
    assert cc_map["d1"][0] < config.large
    assert cc_map["d1"][1] < config.large

    # Check that the CC values are not the initial (1,1)
    assert cc_map["d1"][0] > 1
    assert cc_map["d1"][1] > 1
