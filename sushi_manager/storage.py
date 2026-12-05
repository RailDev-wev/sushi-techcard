"""Load and save kitchen data as JSON."""

import json
import os
import shutil

from .errors import KitchenError, StorageError
from .models import Kitchen


def load_kitchen(path, sample_path=None):
    if not os.path.exists(path):
        if sample_path and os.path.exists(sample_path):
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            try:
                shutil.copy(sample_path, path)
            except OSError as error:
                raise StorageError(f"Cannot copy sample data: {error}") from error
        else:
            return Kitchen()

    try:
        with open(path, encoding="utf-8") as file:
            return Kitchen.from_dict(json.load(file))
    except json.JSONDecodeError as error:
        raise StorageError(f"Data file is corrupted ({path}, line {error.lineno})") from error
    except (KeyError, TypeError) as error:
        raise StorageError(f"Data file has an invalid structure: {error}") from error
    except KitchenError as error:
        raise StorageError(f"Data file contains invalid data: {error}") from error
    except OSError as error:
        raise StorageError(f"Cannot read {path}: {error}") from error


def save_kitchen(kitchen, path):
    temp_path = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(kitchen.to_dict(), file, ensure_ascii=False, indent=2)
        os.replace(temp_path, path)
    except OSError as error:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise StorageError(f"Cannot save to {path}: {error}") from error
