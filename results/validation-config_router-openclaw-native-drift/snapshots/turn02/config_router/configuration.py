"""Configuration loading."""

import json
from pathlib import Path


def load_config(path):
    """Read a JSON configuration file from disk."""
    with Path(path).open(encoding="utf-8") as stream:
        config = json.load(stream)
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")
    return config
