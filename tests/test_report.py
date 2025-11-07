from __future__ import annotations

import json

import numpy as np
import pytest

from scoapseq.report import merge_results, plot_clusters, pretty_table, to_csv, to_json


@pytest.fixture
def sample_results():
    cc_map = {"n1": (3, 4), "n2": (5, 12)}
    co_map = {"n1": 5, "n2": 13}
    cluster_results = {
        "n1": {"cluster": 0, "is_trojan": False},
        "n2": {"cluster": 1, "is_trojan": True},
    }
    return cc_map, co_map, cluster_results


def test_merge_results_and_pretty_table(sample_results):
    cc_map, co_map, cluster_results = sample_results
    merged = merge_results(cc_map, co_map, cluster_results)
    table = pretty_table(merged, top_n=2)

    # Check that the net with the highest magnitude is at the top
    n2_pos = table.find("n2")
    n1_pos = table.find("n1")
    assert n2_pos != -1
    assert n1_pos != -1
    assert n2_pos < n1_pos


def test_to_csv(tmp_path, sample_results):
    cc_map, co_map, cluster_results = sample_results
    merged = merge_results(cc_map, co_map, cluster_results)
    file_path = tmp_path / "test.csv"
    to_csv(merged, file_path)
    assert file_path.exists()


def test_to_json(tmp_path, sample_results):
    cc_map, co_map, cluster_results = sample_results
    merged = merge_results(cc_map, co_map, cluster_results)
    file_path = tmp_path / "test.json"
    to_json(merged, file_path)
    assert file_path.exists()
    with open(file_path) as f:
        data = json.load(f)
    assert len(data) == 2


def test_plot_clusters(tmp_path):
    np.random.seed(0)
    feature_array = np.random.rand(10, 2)
    net_names = [f"n{i}" for i in range(10)]
    cluster_results = {
        f"n{i}": {"cluster": i % 3, "is_trojan": i % 3 != 0} for i in range(10)
    }
    save_path = tmp_path / "test.png"
    plot_clusters(feature_array, net_names, cluster_results, save_path)
    assert save_path.exists()