"""Export source links for the implemented Appendix III and VI reviews."""

from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path


REVIEWS = _piping_reference('extraction.export_appendix_iii_vi_api_links:7:10')

INQUIRY_SECTIONS = {"VI-2": ("revision", "addition", "case", "interpretation"),
                    "VI-3": ("revision", "addition"), "VI-5": ("interpretation",)}


def export(folder):
    with (folder / "appendix_review_index.jsonl").open(encoding="utf-8-sig") as source:
        clauses = {(row["section"], row["clause_id"]): row for row in map(json.loads, source)}
    rows = []
    for section, module, review, labels in REVIEWS:
        for label in labels:
            source = clauses[section, label]
            rows.append({
                "clause_id": label, "pdf_page": source["pdf_page"], "pdf_pages": source["pdf_pages"],
                "python_module": f"b3112.{module}", "entry_point": f"review_{review}",
                "wrapper": f"review_appendix_{section.lower()}_{review}",
            })
    for label, kinds in INQUIRY_SECTIONS.items():
        source = clauses["VI", label]
        rows.append({
            "clause_id": label, "pdf_page": source["pdf_page"], "pdf_pages": source["pdf_pages"],
            "python_module": "b3112.app_vi_inquiries", "entry_point": "review_technical_inquiry",
            "wrapper": "review_appendix_vi_technical_inquiry", "applicable_inquiry_kinds": kinds,
        })
    with (folder / "appendix_iii_vi_api_links.jsonl").open("w", encoding="utf-8", newline="\n") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
