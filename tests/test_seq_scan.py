from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scoapseq import celllib
from scoapseq.graph import build_graph
from scoapseq.normalize import normalize_netlist
from scoapseq.verilog_parser import parse_verilog
from scoapseq.seq_scan import scan_mode_testability
from scoapseq.config import Config


@pytest.fixture
def mini_seq_scan_netlist():
    verilog_file = Path(__file__).parent / "test_files" / "mini_seq_scan.v"
    return verilog_file.read_text()


def test_scan_mode(mini_seq_scan_netlist):
    config = Config()
    parsed = parse_verilog(mini_seq_scan_netlist)
    normalized = normalize_netlist(parsed, celllib)
    g = build_graph(normalized)

    top_inputs = set(normalized.inputs)
    top_outputs = set(normalized.outputs)
    ff_boundary = g.ff_boundaries

    cc_map, co_map = scan_mode_testability(
        g, ff_boundary, top_inputs, top_outputs, config
    )

    assert co_map["q_out"] == 0
    assert cc_map["d_in"] == (1, 1)
