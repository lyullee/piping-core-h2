"""Load the separately managed reference data for this exact release."""

import ast
import hashlib
import json
import os
from pathlib import Path
from threading import RLock


REFERENCE_DATA_ENV = "PIPING_CORE_H2_REFERENCE_DATA"
REFERENCE_DATA_SHA256 = "3c2674f81aad16c7bdaac829c059dc98dfe3c4c260d3d9dd30ea1dfa014eaf51"
_lock = RLock()
_values = None
_scalar_cache = {}
_path = None


class ReferenceDataError(ValueError):
    """The required local reference pack is unavailable or has a different identity."""


def configure_reference_data(path):
    """Verify and bind a local reference pack before importing data-dependent modules."""
    global _values, _path
    with _lock:
        source = Path(path).resolve()
        if _values is not None and source == _path:
            return source
        try:
            data = source.read_bytes()
        except OSError as error:
            raise ReferenceDataError("Cannot read the specified local reference pack") from error
        if hashlib.sha256(data).hexdigest() != REFERENCE_DATA_SHA256:
            raise ReferenceDataError("Local reference pack SHA-256 does not match this release")
        pack = json.loads(data)
        if pack["schema"] != "b3112-reference-literals/1":
            raise ReferenceDataError("Unsupported local reference pack schema")
        _values = pack["values"]
        _path = source
        return source


def reference_data_path():
    """Return the validated location used by this process."""
    with _lock:
        if _path is None:
            configured = os.environ.get(REFERENCE_DATA_ENV)
            if not configured:
                raise ReferenceDataError(
                    f"Set {REFERENCE_DATA_ENV} or call configure_reference_data with "
                    "the verified local reference pack before using the Snapshot"
                )
            return configure_reference_data(configured)
        return _path


def reference_literal(key):
    with _lock:
        if _values is None:
            reference_data_path()
        if key in _scalar_cache:
            return _scalar_cache[key]
        value = ast.literal_eval(_values[key])
        if type(value) in (str, bytes, int, float, complex, bool, type(None)):
            _scalar_cache[key] = value
        return value
