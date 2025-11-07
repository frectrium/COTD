"""Core logic for the COTD paper."""

from __future__ import annotations

from typing import Dict, List, Set, Tuple

import numpy as np
from sklearn.cluster import KMeans

from .config import Config
from .graph import Graph


def prepare_cotd_features(
    cc_map: Dict[str, Tuple[int, int]], co_map: Dict[str, int], config: Config
) -> Tuple[np.ndarray, List[str]]:
    """Prepare the feature matrix for COTD clustering.

    Args:
        cc_map: A map of controllabilities for each net.
        co_map: A map of observabilities for each net.
        config: The configuration object.

    Returns:
        A tuple containing the feature matrix and the list of net names.
    """
    net_names = sorted(cc_map.keys())
    features = []
    for net in net_names:
        cc0, cc1 = cc_map[net]
        co = co_map.get(net, config.large)

        cc0 = min(cc0, config.large)
        cc1 = min(cc1, config.large)
        co = min(co, config.large)

        cc = np.sqrt(cc0**2 + cc1**2)
        features.append([cc, co])

    return np.array(features), net_names


def find_clusters(
    feature_array: np.ndarray, net_names: List[str]
) -> Dict[str, Dict[str, bool | int]]:
    """Perform KMeans clustering to find Trojan nets.

    Args:
        feature_array: The feature matrix.
        net_names: The list of net names.

    Returns:
        A dictionary mapping each net name to its cluster and whether it is a Trojan.
    """
    kmeans = KMeans(n_clusters=3, random_state=0, n_init=10).fit(feature_array)
    centroids = kmeans.cluster_centers_
    distances = np.linalg.norm(centroids, axis=1)
    genuine_cluster = np.argmin(distances)

    results = {}
    for i, net in enumerate(net_names):
        cluster = kmeans.labels_[i]
        results[net] = {
            "cluster": cluster,
            "is_trojan": cluster != genuine_cluster,
        }

    return results


def identify_trojan_gates(
    g: Graph, cluster_results: Dict[str, Dict[str, bool | int]]
) -> Set[str]:
    """Identify Trojan gates by backward traversal from Trojan nets."""
    trojan_nets = {
        net for net, result in cluster_results.items() if result["is_trojan"]
    }
    trojan_gates: Set[str] = set()
    stack = list(trojan_nets)
    visited: Set[str] = set()

    while stack:
        net = stack.pop()
        if net in visited:
            continue
        visited.add(net)

        if not cluster_results.get(net, {}).get("is_trojan", False):
            continue

        gate = g.fanin(net)
        if not gate:
            continue

        trojan_gates.add(gate.name)

        for input_net in gate.inputs.values():
            stack.append(input_net)

    return trojan_gates