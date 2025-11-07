from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scoapseq import celllib
from scoapseq.config import Config
from scoapseq.graph import build_graph
from scoapseq.normalize import normalize_netlist
from scoapseq.seq_func import functional_fixed_point
from scoapseq.verilog_parser import parse_verilog


@pytest.fixture(scope="session")
def mini_seq_func_graph():
    fixture_path = Path(__file__).parent / "test_files" / "mini_seq_func.v"
    parsed = parse_verilog(fixture_path.read_text())
    normalized = normalize_netlist(parsed, celllib)
    return build_graph(normalized)


@pytest.fixture
def config():
    return Config()


def test_functional_fixed_point(mini_seq_func_graph, config):
    top_inputs = {"d"}
    top_outputs = {"q"}
    ff_boundary = mini_seq_func_graph.ff_boundaries

    cc_map, co_map = functional_fixed_point(
        mini_seq_func_graph, ff_boundary, top_inputs, top_outputs, config
    )

    # Check convergence
    assert cc_map["q"][0] < config.large
    assert cc_map["q"][1] < config.large
    assert co_map["d"] < config.large

    # Check that CC values are higher than scan mode
    assert cc_map["q"][0] > 1
    assert cc_map["q"][1] > 1

    # Check that CO values are higher than scan mode
    assert co_map["d"] > 0
