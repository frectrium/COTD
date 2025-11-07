from __future__ import annotations

from scoapseq.celllib import Primitive
from scoapseq.formulas import cc_for_gate, co_for_inputs


def test_and2():
    """Test a 2-input AND gate."""
    prim = Primitive.AND
    input_ccs = {"A": (2, 3), "B": (5, 1)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = min(CC0_A, CC0_B) + cost
    # CC1_Y = CC1_A + CC1_B + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == min(2, 5) + cost
    assert cc1_y == 3 + 1 + cost

    # Observability
    # CO_A = CO_Y + CC1_B + cost
    # CO_B = CO_Y + CC1_A + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["A"] == output_co + 1 + cost
    assert co["B"] == output_co + 3 + cost


def test_inv():
    """Test an INV gate."""
    prim = Primitive.INV
    input_ccs = {"A": (10, 20)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = CC1_A + cost
    # CC1_Y = CC0_A + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == 20 + cost
    assert cc1_y == 10 + cost

    # Observability
    # CO_A = CO_Y + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["A"] == output_co + cost


def test_buf():
    """Test a BUF gate."""
    prim = Primitive.BUF
    input_ccs = {"A": (10, 20)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = CC0_A + cost
    # CC1_Y = CC1_A + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == 10 + cost
    assert cc1_y == 20 + cost

    # Observability
    # CO_A = CO_Y + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["A"] == output_co + cost


def test_or2():
    """Test a 2-input OR gate."""
    prim = Primitive.OR
    input_ccs = {"A": (2, 3), "B": (5, 1)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = CC0_A + CC0_B + cost
    # CC1_Y = min(CC1_A, CC1_B) + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == 2 + 5 + cost
    assert cc1_y == min(3, 1) + cost

    # Observability
    # CO_A = CO_Y + CC0_B + cost
    # CO_B = CO_Y + CC0_A + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["A"] == output_co + 5 + cost
    assert co["B"] == output_co + 2 + cost


def test_nand2():
    """Test a 2-input NAND gate."""
    prim = Primitive.NAND
    input_ccs = {"A": (2, 3), "B": (5, 1)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = sum(all input CC1s) + cost
    # CC1_Y = min(all input CC0s) + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == 3 + 1 + cost
    assert cc1_y == min(2, 5) + cost

    # Observability
    # CO_A = CO_Y + CC1_B + cost
    # CO_B = CO_Y + CC1_A + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["A"] == output_co + 1 + cost
    assert co["B"] == output_co + 3 + cost


def test_nor2():
    """Test a 2-input NOR gate."""
    prim = Primitive.NOR
    input_ccs = {"A": (2, 3), "B": (5, 1)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = min(all input CC1s) + cost
    # CC1_Y = sum(all input CC0s) + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == min(3, 1) + cost
    assert cc1_y == 2 + 5 + cost

    # Observability
    # CO_A = CO_Y + CC0_B + cost
    # CO_B = CO_Y + CC0_A + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["A"] == output_co + 5 + cost
    assert co["B"] == output_co + 2 + cost


def test_xor2():
    """Test a 2-input XOR gate."""
    prim = Primitive.XOR
    input_ccs = {"A": (10, 20), "B": (15, 25)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = min(CC0_A + CC0_B, CC1_A + CC1_B) + cost
    # CC1_Y = min(CC0_A + CC1_B, CC1_A + CC0_B) + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == min(10 + 15, 20 + 25) + cost
    assert cc1_y == min(10 + 25, 20 + 15) + cost

    # Observability
    # CO_A = CO_Y + min(CC0_B, CC1_B) + cost
    # CO_B = CO_Y + min(CC0_A, CC1_A) + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["A"] == output_co + min(15, 25) + cost
    assert co["B"] == output_co + min(10, 20) + cost


def test_xnor2():
    """Test a 2-input XNOR gate."""
    prim = Primitive.XNOR
    input_ccs = {"A": (10, 20), "B": (15, 25)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = min(CC0_A + CC1_B, CC1_A + CC0_B) + cost
    # CC1_Y = min(CC0_A + CC0_B, CC1_A + CC1_B) + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == min(10 + 25, 20 + 15) + cost
    assert cc1_y == min(10 + 15, 20 + 25) + cost

    # Observability
    # CO_A = CO_Y + min(CC0_B, CC1_B) + cost
    # CO_B = CO_Y + min(CC0_A, CC1_A) + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["A"] == output_co + min(15, 25) + cost
    assert co["B"] == output_co + min(10, 20) + cost


def test_mux2():
    """Test a 2-input MUX."""
    prim = Primitive.MUX2
    input_ccs = {"D0": (10, 20), "D1": (12, 22), "S": (5, 6)}
    cost = 1
    output_co = 0

    # Controllability
    # CC0_Y = min(CC0_D0 + CC0_S, CC0_D1 + CC1_S) + cost
    # CC1_Y = min(CC1_D0 + CC0_S, CC1_D1 + CC1_S) + cost
    cc0_y, cc1_y = cc_for_gate(prim, input_ccs, cost)
    assert cc0_y == min(10 + 5, 12 + 6) + cost
    assert cc1_y == min(20 + 5, 22 + 6) + cost

    # Observability
    # CO_D0 = CO_Y + CC0_S + cost
    # CO_D1 = CO_Y + CC1_S + cost
    # CO_S = CO_Y + min(CC0_D0 + CC1_D1, CC1_D0 + CC0_D1) + cost
    co = co_for_inputs(prim, output_co, input_ccs, cost)
    assert co["D0"] == output_co + 5 + cost
    assert co["D1"] == output_co + 6 + cost
    assert co["S"] == output_co + min(10 + 22, 20 + 12) + cost
