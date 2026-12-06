"""Index Python reference-data lookups by their source clause."""

from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path

from .api import Snapshot


LINKS = _piping_reference('extraction.export_reference_api_links:9:8')


def export(folder):
    sources = {}
    for name in ("clause_review_index", "appendix_review_index"):
        with (folder / f"{name}.jsonl").open(encoding="utf-8-sig") as stream:
            sources.update((row["clause_id"], row) for row in map(json.loads, stream))
    rows = []
    for label, wrapper, inputs in LINKS:
        if not callable(getattr(Snapshot, wrapper)):
            raise ValueError(f"Unknown lookup wrapper: {wrapper}")
        source = sources[label]
        rows.append({
            "clause_id": label, "pdf_page": source["pdf_page"], "pdf_pages": source["pdf_pages"],
            "wrapper": wrapper, "wrapper_inputs": inputs, "link_kind": "reference_lookup",
        })
    with (folder / "reference_api_links.jsonl").open("w", encoding="utf-8", newline="\n") as output:
        for row in rows:
            output.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
