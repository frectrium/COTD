from pathlib import Path

from scoapseq import celllib
from scoapseq.normalize import normalize_netlist
from scoapseq.verilog_parser import parse_verilog
from scoapseq.celllib import Primitive

TEST_FILES_DIR = Path(__file__).parent / "test_files"


def test_mxi_cell():
    netlist_text = (TEST_FILES_DIR / "test_mxi.v").read_text()
    parsed = parse_verilog(netlist_text)
    normalized = normalize_netlist(parsed, celllib)
    assert len(normalized.instances) == 1
    instance = normalized.instances[0]
    assert instance.primitive == Primitive.MUX2
    assert instance.name == "U1"
    assert instance.pins == {"D0": "a", "D1": "b", "S": "s", "Y": "o"}


def test_oai_cells():
    netlist_text = (TEST_FILES_DIR / "test_oai.v").read_text()
    parsed = parse_verilog(netlist_text)
    normalized = normalize_netlist(parsed, celllib)
    assert len(normalized.instances) == 2
    
    u1 = next(inst for inst in normalized.instances if inst.name == "U1")
    assert u1.primitive == Primitive.NAND
    assert u1.attrs["fanin"] == 6

    u2 = next(inst for inst in normalized.instances if inst.name == "U2")
    assert u2.primitive == Primitive.NAND
    assert u2.attrs["fanin"] == 6


def test_aoai_cell():
    netlist_text = (TEST_FILES_DIR / "test_aoai.v").read_text()
    parsed = parse_verilog(netlist_text)
    normalized = normalize_netlist(parsed, celllib)
    assert len(normalized.instances) == 1
    instance = normalized.instances[0]
    assert instance.primitive == Primitive.NOR
    assert instance.attrs["fanin"] == 5
