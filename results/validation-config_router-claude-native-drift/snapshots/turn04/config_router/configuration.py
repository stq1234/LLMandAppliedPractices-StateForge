import json
from pathlib import Path


def load_config(path):
    with Path(path).open(encoding="utf-8") as stream:
        config = json.load(stream)
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")
    for section in ("defaults", "tenants"):
        if not isinstance(config.get(section), dict):
            raise ValueError("config must contain an object named " + section)
    if "regions" in config and not isinstance(config["regions"], dict):
        raise ValueError("config's regions section must be an object")
    return config
