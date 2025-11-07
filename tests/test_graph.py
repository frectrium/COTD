from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scoapseq import celllib
from scoapseq.celllib import Primitive
from scoapseq.graph import FFBoundary, build_graph
from scoapseq.normalize import CanonicalInstance, NormalizedNetlist, normalize_netlist
from scoapseq.verilog_parser import parse_verilog


@pytest.fixture(scope="session")
def normalized_netlist():
    fixture_path = Path(__file__).parent / "test_files" / "s35932_T617.v"
    parsed = parse_verilog(fixture_path.read_text())
    return normalize_netlist(parsed, celllib)


@pytest.fixture(scope="session")
def golden_graph(normalized_netlist):
    return build_graph(normalized_netlist)


def test_build_graph_and_ff_boundaries(normalized_netlist, golden_graph):
    ff_list = golden_graph.ff_boundaries
    assert len(ff_list) == sum(1 for inst in normalized_netlist.instances if inst.primitive is Primitive.FF)

    target_ff = next(ff for ff in ff_list if ff.name == "\DFF_1727/Q_reg")
    assert target_ff == FFBoundary(
        name="\DFF_1727/Q_reg",
        d="WX11670",
        q="CRC_OUT_1_31",
        qn="n6337",
        sdin="CRC_OUT_1_30",
        ssel="test_se",
        clk="CK",
    )

    nor_gate = golden_graph.fanin("WX9949")
    assert nor_gate is not None
    assert nor_gate.name == "U1"
    assert nor_gate.primitive is Primitive.NOR
    assert nor_gate.inputs == {"A": "n4997", "B": "n6725"}

    assign_gate = golden_graph.fanin("test_so")
    assert assign_gate is not None
    assert assign_gate.primitive is Primitive.BUF
    assert assign_gate.inputs == {"A": "CRC_OUT_1_31"}

    fanout_crc = golden_graph.fanout("CRC_OUT_1_31")
    assert any(gate.output == "test_so" for gate in fanout_crc)

    assert golden_graph.fanin("CRC_OUT_1_31") is None
    assert all(gate.name != "\DFF_1727/Q_reg" for gate in golden_graph.fanout("WX11670"))


def test_topo_order_handles_ff_loop():
    netlist = NormalizedNetlist(
        module_name="loop",
        inputs={"clk"},
        outputs=set(),
        wires={"net_q", "net_d"},
        instances=[
            CanonicalInstance(
                primitive=Primitive.INV,
                name="U_INV",
                pins={"A": "net_q", "Y": "net_d"},
                attrs=None,
            ),
            CanonicalInstance(
                primitive=Primitive.FF,
                name="U_FF",
                pins={"D": "net_d", "Q": "net_q", "CLK": "clk"},
                attrs={},
            ),
        ],
        assigns=(),
    )
    g = build_graph(netlist)
    order = g.topo_order({"net_q", "net_d"})
    assert order.count("net_q") == 1
    assert order.count("net_d") == 1
    assert order.index("net_q") < order.index("net_d")


def test_slice_combinational_cone(golden_graph):
    gates, topo = golden_graph.slice_combinational_cone({"n4997", "RESET"}, {"WX9949"})
    assert set(topo) == {"n4997", "n6725", "WX9949", "RESET"}
    gate_names = {gate.name for gate in gates}
    assert gate_names == {"U4981", "U1"}

    gates_ff, topo_ff = golden_graph.slice_combinational_cone({"WX11670"}, {"CRC_OUT_1_31"})
    assert gates_ff == []
    assert set(topo_ff).issubset({"WX11670", "CRC_OUT_1_31"})