"""Export source links for the Appendix D strain and measurement APIs."""

from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path


def export(folder):
    with (folder / "appendix_review_index.jsonl").open(encoding="utf-8-sig") as source:
        clauses = {row["clause_id"]: row for row in map(json.loads, source) if row["section"] == "D"}
    routes = _piping_reference('extraction.export_appendix_d_api_links:10:13')
    with (folder / "appendix_d_api_links.jsonl").open("w", encoding="utf-8", newline="\n") as output:
        for label, entry, wrapper in routes:
            clause = clauses[label]
            link = {
                "clause_id": label, "pdf_page": clause["pdf_page"], "pdf_pages": clause["pdf_pages"],
                "python_module": "b3112.dent_strain", "entry_point": entry, "wrapper": wrapper,
            }
            output.write(json.dumps(link, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
