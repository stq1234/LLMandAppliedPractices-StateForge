import json
from pathlib import Path


def load_config(path):
    try:
        with Path(path).open(encoding="utf-8") as stream:
            config = json.load(stream)
    except json.JSONDecodeError as error:
        raise ValueError("invalid JSON in {0}: {1}".format(path, error)) from error
    if not isinstance(config, dict):
        raise ValueError("configuration must be a JSON object")
    return config
