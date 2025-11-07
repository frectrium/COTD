from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scoapseq.verilog_parser import ParseError, parse_verilog

FIXTURE_DIR = Path(__file__).parent / "test_files"
S35932_PATH = FIXTURE_DIR / "s35932_T617.v"


def test_parse_full_s35932_file():
    src = S35932_PATH.read_text()
    netlist = parse_verilog(src)

    assert netlist.module_name == "s35932"

    assert len(netlist.inputs) == 38
    assert "CK" in netlist.inputs
    assert len(netlist.outputs) == 321
    assert "test_so" in netlist.outputs

    assert len(netlist.wires) == 8017
    assert "WX9949" in netlist.wires
    assert "n3205" in netlist.wires

    assert netlist.assigns == [("test_so", "CRC_OUT_1_31")]

    assert len(netlist.instances) == 6864
    instances = {name: (primitive, pins) for primitive, name, pins in netlist.instances}

    primitive, pins = instances["U1"]
    assert primitive == "nor2s3"
    assert pins == {".DIN1": "n4997", ".DIN2": "n6725", ".Q": "WX9949"}

    escaped_prim, escaped_pins = instances["\\DFF_1727/Q_reg"]
    assert escaped_prim == "sdffs1"
    assert escaped_pins == {
        ".DIN": "WX11670",
        ".SDIN": "CRC_OUT_1_30",
        ".SSEL": "test_se",
        ".CLK": "CK",
        ".Q": "CRC_OUT_1_31",
        ".QN": "n6337",
    }

    dffs2_prim, dffs2_pins = instances["troj17_0counter_reg_0_"]
    assert dffs2_prim == "dffs2"
    assert dffs2_pins == {
        ".DIN": "troj17_0n7",
        ".CLK": "CK",
        ".Q": "troj17_0counter_0_",
    }


def test_comments_and_whitespace_are_ignored():
    src = """
    // Leading comment
    module tiny ( input a, /* inline comment */ output  b );
        input  a ;
        output  b;
        wire w1, w2 ;
        // assign with comment
        assign w1 = a; // trailing
        assign b = w2;
        /* block comment before instance */
        nor2s3
        U1
        (
            .DIN1 ( w1 ), // comment on port
            .DIN2 ( w2 ),
            .Q ( b )
        );
    endmodule
    """
    netlist = parse_verilog(src)
    assert netlist.module_name == "tiny"
    assert netlist.inputs == {"a"}
    assert netlist.outputs == {"b"}
    assert netlist.wires == {"w1", "w2"}
    assert ("w1", "a") in netlist.assigns
    assert ("b", "w2") in netlist.assigns
    assert any(instance[0] == "nor2s3" and instance[1] == "U1" for instance in netlist.instances)


def test_escaped_identifiers_across_constructs():
    src = r"""
    module escaped ( \a.port , \b.out );
        input \a.port ;
        output \b.out ;
        wire \my.wire ;
        assign \b.out = \a.port ;
        buf
        \inst.with/slash
        ( .A( \a.port ), .Y( \b.out ) );
    endmodule
    """
    netlist = parse_verilog(src)
    assert "\\a.port" in netlist.inputs
    assert "\\b.out" in netlist.outputs
    assert "\\my.wire" in netlist.wires
    assert ("\\b.out", "\\a.port") in netlist.assigns
    assert any(
        prim == "buf" and name == "\\inst.with/slash" and pins == {".A": "\\a.port", ".Y": "\\b.out"}
        for prim, name, pins in netlist.instances
    )


def test_behavioral_blocks_are_skipped():
    src = """
    module behavioral ( input clk, input d, output q );
        input clk, d;
        output q;
        always @(posedge clk) begin
            // pretend logic here
            if (d) begin
                // nested block
            end
        end
        assign q = d;
    endmodule
    """
    netlist = parse_verilog(src)
    assert netlist.module_name == "behavioral"
    assert netlist.assigns == [("q", "d")]
    assert netlist.instances == []


@pytest.mark.parametrize(
    "source",
    [
        "module foo ( input, ); endmodule",
        "module foo ( input a ); assign a = ; endmodule",
        "module foo ( input a ); nor2 U1 ( .A(a) ; endmodule",
        "module foo ( input a );",
    ],
)
def test_parse_errors(source):
    with pytest.raises(ParseError):
        parse_verilog(source)
