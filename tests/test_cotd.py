from __future__ import annotations

import numpy as np
import pytest

from scoapseq.celllib import Primitive
from scoapseq.config import Config
from scoapseq.cotd import find_clusters, identify_trojan_gates, prepare_cotd_features
from scoapseq.graph import Gate, Graph


@pytest.fixture
def config():
    return Config()


def test_prepare_cotd_features(config):
    cc_map = {"n1": (3, 4)}
    co_map = {"n1": 5}
    features, net_names = prepare_cotd_features(cc_map, co_map, config)
    assert np.allclose(features, np.array([[5.0, 5.0]]))
    assert net_names == ["n1"]


def test_find_clusters():
    # Create a synthetic dataset
    np.random.seed(0)
    genuine_blob = np.random.randn(100, 2) * 10 + np.array([10, 10])
    trojan_blob1 = np.random.randn(5, 2) * 5 + np.array([250, 50])
    trojan_blob2 = np.random.randn(5, 2) * 5 + np.array([50, 250])
    feature_array = np.vstack([genuine_blob, trojan_blob1, trojan_blob2])
    net_names = [f"n{i}" for i in range(110)]

    results = find_clusters(feature_array, net_names)

    # Check that the Trojan blobs are identified correctly
    trojan_count = sum(1 for r in results.values() if r["is_trojan"])
    assert trojan_count == 10

    # Check that the genuine blob is identified correctly
    genuine_count = sum(1 for r in results.values() if not r["is_trojan"])
    assert genuine_count == 100


def test_identify_trojan_gates():
    g1 = Gate(Primitive.BUF, "G1", {"A": "gen_in"}, "net1", {})
    g2 = Gate(Primitive.BUF, "G2", {"A": "net1"}, "net2", {})
    g3 = Gate(Primitive.BUF, "G3", {"A": "net2"}, "gen_out", {})
    nodes = {"gen_in", "net1", "net2", "gen_out"}
    drivers = {"net1": g1, "net2": g2, "gen_out": g3}
    fanout = {"gen_in": [g1], "net1": [g2], "net2": [g3]}
    g = Graph(nodes=nodes, drivers=drivers, fanout=fanout, ff_boundaries=[])

    cluster_results = {
        "gen_in": {"is_trojan": False},
        "net1": {"is_trojan": True},
        "net2": {"is_trojan": True},
        "gen_out": {"is_trojan": False},
    }

    trojan_gates = identify_trojan_gates(g, cluster_results)
    assert trojan_gates == {"G1", "G2"}