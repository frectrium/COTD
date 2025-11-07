from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scoapseq import celllib
from scoapseq.comb_pass import backward_co, forward_cc
from scoapseq.config import Config
from scoapseq.graph import build_graph
from scoapseq.normalize import normalize_netlist
from scoapseq.verilog_parser import parse_verilog


@pytest.fixture(scope="session")
def mini_and_graph():
    fixture_path = Path(__file__).parent / "test_files" / "mini_and.v"
    parsed = parse_verilog(fixture_path.read_text())
    normalized = normalize_netlist(parsed, celllib)
    return build_graph(normalized)


@pytest.fixture(scope="session")
def mini_mux_graph():
    fixture_path = Path(__file__).parent / "test_files" / "mini_mux.v"
    parsed = parse_verilog(fixture_path.read_text())
    normalized = normalize_netlist(parsed, celllib)
    return build_graph(normalized)


@pytest.fixture
def config():
    return Config()


def test_forward_cc_and(mini_and_graph, config):
    sources = {"a", "b"}
    cc_map = forward_cc(mini_and_graph, sources, config)

    assert cc_map["a"] == (config.default_pi_cost, config.default_pi_cost)
    assert cc_map["b"] == (config.default_pi_cost, config.default_pi_cost)

    # AND gate
    # CC0_Y = min(CC0_A, CC0_B) + cost
    # CC1_Y = CC1_A + CC1_B + cost
    cost = config.gate_cost
    expected_cc0_y = min(config.default_pi_cost, config.default_pi_cost) + cost
    expected_cc1_y = config.default_pi_cost + config.default_pi_cost + cost
    assert cc_map["y"] == (expected_cc0_y, expected_cc1_y)


def test_backward_co_and(mini_and_graph, config):
    sources = {"a", "b"}
    sinks = {"y"}
    cc_map = forward_cc(mini_and_graph, sources, config)
    co_map = backward_co(mini_and_graph, sinks, cc_map, config)

    assert co_map["y"] == 0

    # AND gate
    # CO_A = CO_Y + CC1_B + cost
    # CO_B = CO_Y + CC1_A + cost
    cost = config.gate_cost
    expected_co_a = 0 + cc_map["b"][1] + cost
    expected_co_b = 0 + cc_map["a"][1] + cost
    assert co_map["a"] == expected_co_a
    assert co_map["b"] == expected_co_b


def test_forward_cc_mux(mini_mux_graph, config):
    sources = {"d0", "d1", "s"}
    cc_map = forward_cc(mini_mux_graph, sources, config)

    assert cc_map["d0"] == (config.default_pi_cost, config.default_pi_cost)
    assert cc_map["d1"] == (config.default_pi_cost, config.default_pi_cost)
    assert cc_map["s"] == (config.default_pi_cost, config.default_pi_cost)

    # MUX2 gate
    # CC0_Y = min(CC0_D0 + CC0_S, CC0_D1 + CC1_S) + cost
    # CC1_Y = min(CC1_D0 + CC0_S, CC1_D1 + CC1_S) + cost
    cost = config.gate_cost
    cc0_d0, cc1_d0 = cc_map["d0"]
    cc0_d1, cc1_d1 = cc_map["d1"]
    cc0_s, cc1_s = cc_map["s"]

    expected_cc0_y = min(cc0_d0 + cc0_s, cc0_d1 + cc1_s) + cost
    expected_cc1_y = min(cc1_d0 + cc0_s, cc1_d1 + cc1_s) + cost
    assert cc_map["y"] == (expected_cc0_y, expected_cc1_y)


def test_backward_co_mux(mini_mux_graph, config):
    sources = {"d0", "d1", "s"}
    sinks = {"y"}
    cc_map = forward_cc(mini_mux_graph, sources, config)
    co_map = backward_co(mini_mux_graph, sinks, cc_map, config)

    assert co_map["y"] == 0

    # MUX2 gate
    # CO_D0 = CO_Y + CC0_S + cost
    # CO_D1 = CO_Y + CC1_S + cost
    # CO_S = CO_Y + min(CC0_D0 + CC1_D1, CC1_D0 + CC0_D1) + cost
    cost = config.gate_cost
    cc0_d0, cc1_d0 = cc_map["d0"]
    cc0_d1, cc1_d1 = cc_map["d1"]
    cc0_s, cc1_s = cc_map["s"]

    expected_co_d0 = 0 + cc0_s + cost
    expected_co_d1 = 0 + cc1_s + cost
    expected_co_s = 0 + min(cc0_d0 + cc1_d1, cc1_d0 + cc0_d1) + cost

    assert co_map["d0"] == expected_co_d0
    assert co_map["d1"] == expected_co_d1
    assert co_map["s"] == expected_co_s