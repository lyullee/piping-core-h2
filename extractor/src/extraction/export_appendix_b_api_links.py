"""Export source clause links for implemented Appendix B functions."""

from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path


LINKS = _piping_reference('extraction.export_appendix_b_api_links:7:8')

OPTIONAL_WRAPPER_INPUTS = _piping_reference('extraction.export_appendix_b_api_links:18:26')


def export(folder):
    with (folder / "appendix_review_index.jsonl").open(encoding="utf-8-sig") as source:
        clauses = {row["clause_id"]: row for row in map(json.loads, source) if row["section"] == "B"}
    rows = []
    for action, function, labels, equations in LINKS:
        for label in labels:
            clause = clauses[label]
            rows.append({
                "clause_id": label, "pdf_page": clause["pdf_page"], "pdf_pages": clause["pdf_pages"],
                "equation_labels": equations, "python_module": "b3112.app_b_operating_stress",
                "entry_point": f"{action}_{function}",
                "wrapper": "select_appendix_b_axial_sif" if action == "select" else f"{action}_appendix_b_{function}",
            })
            if (function, label) in OPTIONAL_WRAPPER_INPUTS:
                rows[-1]["optional_wrapper_inputs"] = OPTIONAL_WRAPPER_INPUTS[function, label]
    clause = clauses["B-4"]
    rows.append({
        "clause_id": "B-4", "pdf_page": clause["pdf_page"], "pdf_pages": clause["pdf_pages"],
        "equation_labels": [], "python_module": "b3112.app_b_operating_stress",
        "entry_point": "review_weld_quality", "wrapper": "calculate_appendix_b_operating_load_cases",
        "optional_wrapper_inputs": OPTIONAL_WRAPPER_INPUTS["operating_load_cases", "B-4"],
    })
    with (folder / "appendix_b_api_links.jsonl").open("w", encoding="utf8", newline="\n") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
