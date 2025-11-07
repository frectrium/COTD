"""Reporting and output generation."""

from __future__ import annotations

import csv
import json
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
from tabulate import tabulate


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.bool_):
            return bool(obj)
        return super().default(obj)


def merge_results(
    cc_map: Dict[str, Tuple[int, int]],
    co_map: Dict[str, int],
    cluster_results: Dict[str, Dict[str, bool | int]],
) -> List[Dict]:
    """Merge all results into a single list of dictionaries."""
    merged = []
    for net, (cc0, cc1) in cc_map.items():
        co = co_map.get(net, 0)
        cluster_info = cluster_results.get(net, {})
        cc = np.sqrt(cc0**2 + cc1**2)
        magnitude = np.sqrt(cc**2 + co**2)
        merged.append(
            {
                "net_name": net,
                "CC0": cc0,
                "CC1": cc1,
                "CO": co,
                "CC": cc,
                "|<CC,CO>|": magnitude,
                "cluster": cluster_info.get("cluster"),
                "is_trojan": cluster_info.get("is_trojan"),
            }
        )
    return merged


def pretty_table(merged_results: List[Dict], top_n: int = 10) -> str:
    """Create a pretty table of the top N nets."""
    sorted_results = sorted(merged_results, key=lambda x: x["|<CC,CO>|"], reverse=True)
    headers = sorted_results[0].keys() if sorted_results else []
    rows = [list(row.values()) for row in sorted_results[:top_n]]
    return tabulate(rows, headers=headers, tablefmt="grid")


def to_csv(merged_results: List[Dict], file_path: str):
    """Write the merged results to a CSV file."""
    with open(file_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=merged_results[0].keys())
        writer.writeheader()
        writer.writerows(merged_results)


def to_json(merged_results: List[Dict], file_path: str):
    """Write the merged results to a JSON file."""
    with open(file_path, "w") as f:
        json.dump(merged_results, f, indent=4, cls=NumpyEncoder)


def plot_clusters(
    feature_array: np.ndarray,
    net_names: List[str],
    cluster_results: Dict[str, Dict[str, bool | int]],
    save_path: str,
):
    """Create a scatter plot of the clusters."""
    labels = np.array([cluster_results[net]["cluster"] for net in net_names])
    plt.figure(figsize=(10, 6))
    scatter = plt.scatter(feature_array[:, 0], feature_array[:, 1], c=labels, cmap="viridis")
    plt.xlabel("Controllability (CC)")
    plt.ylabel("Observability (CO)")
    plt.title("COTD Clusters")
    plt.legend(handles=scatter.legend_elements()[0], labels=np.unique(labels).tolist())
    plt.savefig(save_path)
    plt.close()
