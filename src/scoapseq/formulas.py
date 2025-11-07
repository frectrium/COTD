"""SCOAP formula implementations for combinational primitives.

This module provides pure functions for calculating SCOAP controllability and
observability values for the primitive types defined in :mod:`.celllib`.
"""

from __future__ import annotations

from typing import Dict, Tuple

from .celllib import Primitive


def cc_for_gate(
    prim: Primitive, input_ccs: Dict[str, Tuple[int, int]], gate_cost: int
) -> Tuple[int, int]:
    """Calculate output controllability (CC0, CC1) for a gate.

    Args:
        prim: The gate's primitive type.
        input_ccs: Mapping from canonical input pin names to their (CC0, CC1) tuples.
        gate_cost: The base cost to add for this gate.

    Returns:
        A (CC0, CC1) tuple for the gate's output.

    Raises:
        ValueError: If the primitive type is unhandled.
    """
    costs = list(input_ccs.values())
    cc0s = [c[0] for c in costs]
    cc1s = [c[1] for c in costs]

    if prim == Primitive.BUF:
        # CC0_Y = CC0_A + cost
        # CC1_Y = CC1_A + cost
        return cc0s[0] + gate_cost, cc1s[0] + gate_cost
    if prim == Primitive.INV:
        # CC0_Y = CC1_A + cost
        # CC1_Y = CC0_A + cost
        return cc1s[0] + gate_cost, cc0s[0] + gate_cost
    if prim == Primitive.AND:
        # CC0_Y = min(all input CC0s) + cost
        # CC1_Y = sum(all input CC1s) + cost
        return min(cc0s) + gate_cost, sum(cc1s) + gate_cost
    if prim == Primitive.NAND:
        # CC0_Y = sum(all input CC1s) + cost
        # CC1_Y = min(all input CC0s) + cost
        return sum(cc1s) + gate_cost, min(cc0s) + gate_cost
    if prim == Primitive.OR:
        # CC0_Y = sum(all input CC0s) + cost
        # CC1_Y = min(all input CC1s) + cost
        return sum(cc0s) + gate_cost, min(cc1s) + gate_cost
    if prim == Primitive.NOR:
        # CC0_Y = min(all input CC1s) + cost
        # CC1_Y = sum(all input CC0s) + cost
        return min(cc1s) + gate_cost, sum(cc0s) + gate_cost
    if prim == Primitive.XOR:
        # CC0_Y = min(CC0_A + CC0_B, CC1_A + CC1_B) + cost
        # CC1_Y = min(CC0_A + CC1_B, CC1_A + CC0_B) + cost
        cc0_a, cc1_a = input_ccs["A"]
        cc0_b, cc1_b = input_ccs["B"]
        cc0 = min(cc0_a + cc0_b, cc1_a + cc1_b) + gate_cost
        cc1 = min(cc0_a + cc1_b, cc1_a + cc0_b) + gate_cost
        return cc0, cc1
    if prim == Primitive.XNOR:
        # CC0_Y = min(CC0_A + CC1_B, CC1_A + CC0_B) + cost
        # CC1_Y = min(CC0_A + CC0_B, CC1_A + CC1_B) + cost
        cc0_a, cc1_a = input_ccs["A"]
        cc0_b, cc1_b = input_ccs["B"]
        cc0 = min(cc0_a + cc1_b, cc1_a + cc0_b) + gate_cost
        cc1 = min(cc0_a + cc0_b, cc1_a + cc1_b) + gate_cost
        return cc0, cc1
    if prim == Primitive.MUX2:
        # CC0_Y = min(CC0_D0 + CC0_S, CC0_D1 + CC1_S) + cost
        # CC1_Y = min(CC1_D0 + CC0_S, CC1_D1 + CC1_S) + cost
        cc0_d0, cc1_d0 = input_ccs["D0"]
        cc0_d1, cc1_d1 = input_ccs["D1"]
        cc0_s, cc1_s = input_ccs["S"]
        cc0 = min(cc0_d0 + cc0_s, cc0_d1 + cc1_s) + gate_cost
        cc1 = min(cc1_d0 + cc0_s, cc1_d1 + cc1_s) + gate_cost
        return cc0, cc1

    raise ValueError(f"Unhandled primitive type for CC calculation: {prim}")


def co_for_inputs(
    prim: Primitive,
    output_co: int,
    input_ccs: Dict[str, Tuple[int, int]],
    gate_cost: int,
) -> Dict[str, int]:
    """Calculate input observabilities from the gate's output observability.

    Args:
        prim: The gate's primitive type.
        output_co: The observability of the gate's output pin.
        input_ccs: Mapping from canonical input pin names to their (CC0, CC1) tuples.
        gate_cost: The base cost of this gate.

    Returns:
        A dictionary mapping each canonical input pin name to its calculated CO value.

    Raises:
        ValueError: If the primitive type is unhandled.
    """
    co_values: Dict[str, int] = {}

    if prim in {Primitive.BUF, Primitive.INV}:
        # CO_A = CO_Y + cost
        co_values["A"] = output_co + gate_cost
        return co_values
    if prim in {Primitive.AND, Primitive.NAND}:
        # CO_Ai = CO_Y + (sum(all input CC1s) - CC1_Ai) + cost
        sum_cc1s = sum(c[1] for c in input_ccs.values())
        for pin, (cc0, cc1) in input_ccs.items():
            co_values[pin] = output_co + (sum_cc1s - cc1) + gate_cost
        return co_values
    if prim in {Primitive.OR, Primitive.NOR}:
        # CO_Ai = CO_Y + (sum(all input CC0s) - CC0_Ai) + cost
        sum_cc0s = sum(c[0] for c in input_ccs.values())
        for pin, (cc0, cc1) in input_ccs.items():
            co_values[pin] = output_co + (sum_cc0s - cc0) + gate_cost
        return co_values
    if prim in {Primitive.XOR, Primitive.XNOR}:
        # CO_A = CO_Y + min(CC0_B, CC1_B) + cost
        # CO_B = CO_Y + min(CC0_A, CC1_A) + cost
        cc0_a, cc1_a = input_ccs["A"]
        cc0_b, cc1_b = input_ccs["B"]
        co_values["A"] = output_co + min(cc0_b, cc1_b) + gate_cost
        co_values["B"] = output_co + min(cc0_a, cc1_a) + gate_cost
        return co_values
    if prim == Primitive.MUX2:
        # CO_D0 = CO_Y + CC0_S + cost
        # CO_D1 = CO_Y + CC1_S + cost
        # CO_S = CO_Y + min(CC0_D0 + CC1_D1, CC1_D0 + CC0_D1) + cost
        cc0_d0, cc1_d0 = input_ccs["D0"]
        cc0_d1, cc1_d1 = input_ccs["D1"]
        cc0_s, cc1_s = input_ccs["S"]
        co_values["D0"] = output_co + cc0_s + gate_cost
        co_values["D1"] = output_co + cc1_s + gate_cost
        co_values["S"] = (
            output_co + min(cc0_d0 + cc1_d1, cc1_d0 + cc0_d1) + gate_cost
        )
        return co_values

    raise ValueError(f"Unhandled primitive type for CO calculation: {prim}")