import json
from pathlib import Path


def load_config(path):
    with Path(path).open(encoding="utf-8") as stream:
        config = json.load(stream)
    if not isinstance(config, dict):
        raise ValueError("configuration must be a JSON object")
    return config
