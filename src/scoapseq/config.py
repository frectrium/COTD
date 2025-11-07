from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Config:
    gate_cost: int = 1
    large: int = 10**6
    max_iter: int = 20
    default_pi_cost: int = 1


_CONFIG: Optional[Config] = None


def get_config() -> Config:
    """Return the shared Config instance."""
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = Config()
    return _CONFIG
