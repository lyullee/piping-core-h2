"""Export links from printed Appendix C clauses to implemented Python reviews."""

from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path


LINKS = _piping_reference('extraction.export_appendix_c_api_links:7:8')


def export(folder):
    with (folder / "appendix_review_index.jsonl").open(encoding="utf-8-sig") as source:
        clauses = {row["clause_id"]: row for row in map(json.loads, source) if row["section"] == "C"}
    rows = []
    for review, labels in LINKS.items():
        for label in labels:
            source = clauses[label]
            rows.append({
                "clause_id": label, "pdf_page": source["pdf_page"], "pdf_pages": source["pdf_pages"],
                "python_module": "b3112.app_c_proof_testing", "entry_point": f"review_{review}",
                "wrapper": f"review_appendix_c_{review}",
            })
    with (folder / "appendix_c_api_links.jsonl").open("w", encoding="utf8", newline="\n") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
