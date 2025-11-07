import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scoapseq.celllib import (
    PinMappingError,
    Primitive,
    UnknownCellError,
    resolve_cell,
)


def canonical_pinmap(spec, raw_pins):
    """Translate the resolved raw-to-canonical mapping into canonical-to-net."""
    return {canonical: raw_pins[raw] for raw, canonical in spec.pinmap.items()}


@pytest.mark.parametrize(
    ("cell_name", "raw_pins", "primitive", "expected_map", "expected_attrs"),
    [
        (
            "and3x1",
            {"A1": "a0", "A2": "a1", "A3": "a2", "Z": "out"},
            Primitive.AND,
            {"A": "a0", "B": "a1", "C": "a2", "Y": "out"},
            {"fanin": 3},
        ),
        (
            "or4x2",
            {"I0": "i0", "I1": "i1", "I2": "i2", "I3": "i3", "Y": "out"},
            Primitive.OR,
            {"A": "i0", "B": "i1", "C": "i2", "D": "i3", "Y": "out"},
            {"fanin": 4},
        ),
        (
            "nand2_s1",
            {"A": "a", "B": "b", "ZN": "out"},
            Primitive.NAND,
            {"A": "a", "B": "b", "Y": "out"},
            {"fanin": 2},
        ),
        (
            "nor3_s1",
            {"DIN1": "a", "DIN2": "b", "DIN3": "c", "Q": "out"},
            Primitive.NOR,
            {"A": "a", "B": "b", "C": "c", "Y": "out"},
            {"fanin": 3},
        ),
        (
            "xor2x1",
            {"A": "a", "B": "b", "Y": "out"},
            Primitive.XOR,
            {"A": "a", "B": "b", "Y": "out"},
            {"fanin": 2},
        ),
        (
            "xnor2x1",
            {"IN1": "a", "IN2": "b", "ZN": "out"},
            Primitive.XNOR,
            {"A": "a", "B": "b", "Y": "out"},
            {"fanin": 2},
        ),
        (
            "invx1",
            {"I": "data", "ZN": "out"},
            Primitive.INV,
            {"A": "data", "Y": "out"},
            None,
        ),
        (
            "bufx2",
            {"A": "in", "Z": "out"},
            Primitive.BUF,
            {"A": "in", "Y": "out"},
            None,
        ),
        (
            "mux2x1",
            {"I0": "d0", "I1": "d1", "S": "sel", "Z": "out"},
            Primitive.MUX2,
            {"D0": "d0", "D1": "d1", "S": "sel", "Y": "out"},
            {"data_inputs": 2},
        ),
        (
            "mx4",
            {
                "D0": "d0",
                "D1": "d1",
                "D2": "d2",
                "D3": "d3",
                "S0": "s0",
                "S1": "s1",
                "Y": "out",
            },
            Primitive.MUX4,
            {
                "D0": "d0",
                "D1": "d1",
                "D2": "d2",
                "D3": "d3",
                "S0": "s0",
                "S1": "s1",
                "Y": "out",
            },
            {"data_inputs": 4},
        ),
    ],
)
def test_resolve_primitives(cell_name, raw_pins, primitive, expected_map, expected_attrs):
    spec = resolve_cell(cell_name, raw_pins)
    assert spec.prim is primitive
    assert canonical_pinmap(spec, raw_pins) == expected_map
    if expected_attrs is None:
        assert spec.attrs is None
    else:
        assert spec.attrs == expected_attrs


@pytest.mark.parametrize(
    ("cell_name", "raw_pins", "expected_map", "expected_attrs"),
    [
        (
            "nor2s3",
            {"DIN1": "a", "DIN2": "b", "Q": "y"},
            {"A": "a", "B": "b", "Y": "y"},
            {"fanin": 2},
        ),
        (
            "nand4s1",
            {"I1": "a", "I2": "b", "I3": "c", "I4": "d", "ZN": "y"},
            {"A": "a", "B": "b", "C": "c", "D": "d", "Y": "y"},
            {"fanin": 4},
        ),
        (
            "sdffs1",
            {
                "DIN": "d",
                "SDIN": "sd",
                "SSEL": "se",
                "CLK": "clk",
                "Q": "q",
                "QN": "qn",
            },
            {"D": "d", "SDIN": "sd", "SSEL": "se", "CLK": "clk", "Q": "q", "QN": "qn"},
            None,
        ),
    ],
)
def test_realistic_pin_mappings(cell_name, raw_pins, expected_map, expected_attrs):
    spec = resolve_cell(cell_name, raw_pins)
    assert canonical_pinmap(spec, raw_pins) == expected_map
    if expected_attrs is None:
        assert spec.attrs is None
    else:
        assert spec.attrs == expected_attrs


@pytest.mark.parametrize(
    ("cell_name", "raw_pins", "expected_map"),
    [
        (
            "dffx1",
            {"D": "d", "CLK": "clk", "Q": "q"},
            {"D": "d", "CLK": "clk", "Q": "q"},
        ),
        (
            "sdffs1",
            {
                "DIN": "d",
                "CLK": "clk",
                "Q": "q",
                "QN": "qn",
                "SDIN": "sd",
                "SSEL": "se",
            },
            {"D": "d", "CLK": "clk", "Q": "q", "QN": "qn", "SDIN": "sd", "SSEL": "se"},
        ),
    ],
)
def test_flip_flop_variations(cell_name, raw_pins, expected_map):
    spec = resolve_cell(cell_name, raw_pins)
    assert spec.prim is Primitive.FF
    assert canonical_pinmap(spec, raw_pins) == expected_map


def test_mux_inverted_select_sets_attr():
    raw_pins = {"I0": "d0", "I1": "d1", "SN": "selb", "Z": "out"}
    spec = resolve_cell("mux2_selb", raw_pins)
    assert spec.prim is Primitive.MUX2
    assert canonical_pinmap(spec, raw_pins) == {"D0": "d0", "D1": "d1", "S": "selb", "Y": "out"}
    assert spec.attrs is not None
    assert spec.attrs.get("data_inputs") == 2
    assert spec.attrs.get("select_inverted") is True


def test_unknown_cell_raises():
    with pytest.raises(UnknownCellError):
        resolve_cell("custom_foo", {"A": "a", "Y": "y"})


def test_missing_pin_raises():
    with pytest.raises(PinMappingError):
        resolve_cell("nor2s3", {"DIN1": "a", "Q": "y"})
