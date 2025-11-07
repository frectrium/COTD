from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scoapseq.celllib import CellSpec, Primitive, UnknownCellError
from scoapseq.normalize import normalize_netlist
from scoapseq.verilog_parser import Netlist as ParsedNetlist
from scoapseq.verilog_parser import parse_verilog


@pytest.fixture(scope="session")
def cell_library():
    from scoapseq import celllib

    return celllib


@pytest.fixture(scope="session")
def s35932_netlist() -> ParsedNetlist:
    fixture_path = Path(__file__).parent / "test_files" / "s35932_T617.v"
    return parse_verilog(fixture_path.read_text())


def test_normalize_s35932_netlist(s35932_netlist: ParsedNetlist, cell_library) -> None:
    normalized = normalize_netlist(s35932_netlist, cell_library)

    assert normalized.assigns == ()

    buf_instances = [
        inst
        for inst in normalized.instances
        if inst.primitive is Primitive.BUF and inst.pins.get("Y") == "test_so"
    ]
    assert len(buf_instances) == 1
    assign_buf = buf_instances[0]
    assert assign_buf.pins == {"A": "CRC_OUT_1_31", "Y": "test_so"}

    expected_instance_count = len(s35932_netlist.instances) + len(s35932_netlist.assigns)
    assert len(normalized.instances) == expected_instance_count

    u1 = next(inst for inst in normalized.instances if inst.name == "U1")
    assert u1.primitive is Primitive.NOR
    assert u1.pins == {"A": "n4997", "B": "n6725", "Y": "WX9949"}

    dff = next(inst for inst in normalized.instances if inst.name == "\\DFF_1727/Q_reg")
    assert dff.primitive is Primitive.FF
    assert dff.pins == {
        "D": "WX11670",
        "Q": "CRC_OUT_1_31",
        "QN": "n6337",
        "CLK": "CK",
        "SDIN": "CRC_OUT_1_30",
        "SSEL": "test_se",
    }


def test_mux_select_inversion_inserts_inv(monkeypatch) -> None:
    netlist = ParsedNetlist(
        module_name="mux_mod",
        inputs={"d0", "d1", "s_wire"},
        outputs={"y_wire"},
        wires=set(),
        assigns=[],
        instances=[
            ("mux2_inv_s", "U1", {".I0": "d0", ".I1": "d1", ".SN": "s_wire", ".Z": "y_wire"})
        ],
    )

    class StubCellLib:
        @staticmethod
        def resolve_cell(cell_name: str, raw_pins):
            if cell_name == "mux2_inv_s":
                return CellSpec(
                    name=cell_name,
                    prim=Primitive.MUX2,
                    pinmap={"I0": "D0", "I1": "D1", "SN": "S", "Z": "Y"},
                    attrs={"select_inverted": True},
                )
            raise UnknownCellError(cell_name)

    normalized = normalize_netlist(netlist, StubCellLib())

    assert normalized.assigns == ()
    assert len(normalized.instances) == 2

    inv = next(inst for inst in normalized.instances if inst.primitive is Primitive.INV)
    mux = next(inst for inst in normalized.instances if inst.primitive is Primitive.MUX2)

    assert inv.pins["A"] == "s_wire"
    inverted_net = inv.pins["Y"]
    assert inverted_net != "s_wire"

    assert mux.name == "U1"
    assert mux.pins["D0"] == "d0"
    assert mux.pins["D1"] == "d1"
    assert mux.pins["Y"] == "y_wire"
    assert mux.pins["S"] == inverted_net

    new_wires = normalized.wires - netlist.wires
    assert inverted_net in new_wires


def test_unknown_cell_error_propagates() -> None:
    netlist = ParsedNetlist(
        module_name="bad",
        inputs=set(),
        outputs=set(),
        wires=set(),
        assigns=[],
        instances=[("mystery", "U1", {".A": "foo", ".Y": "bar"})],
    )

    class StubCellLib:
        @staticmethod
        def resolve_cell(cell_name: str, raw_pins):
            raise UnknownCellError(cell_name)

    with pytest.raises(UnknownCellError):
        normalize_netlist(netlist, StubCellLib())
