"""Open the full local Snapshot through a pinned release identity."""

import json
from pathlib import Path

from b3112._reference_data import ReferenceDataError, configure_reference_data


def open_snapshot(folder, *, reference_pack, identity_path):
    """Open the installed Snapshot against verified, separately supplied release files."""
    identity = json.loads(Path(identity_path).read_bytes())
    values = identity.get("release", identity)
    configure_reference_data(reference_pack)
    from b3112.api import open_release

    return open_release(
        folder,
        edition=values["edition"],
        document_sha256=values["document_sha256"],
        catalog_sha256=values["catalog_sha256"],
        staging_sha256=values["staging_sha256"],
    )
