"""Index Appendix F clause links to the Python wrapper API."""
import argparse
import json
from pathlib import Path


def export(folder):
    with (folder / "appendix_review_index.jsonl").open(encoding="utf-8-sig") as source:
        clauses = {row["clause_id"]: row for row in map(json.loads, source) if row["section"] == "F"}
    links = [("F-1", "review_appendix_f_extruded_contour", {})]
    for example in ("F-2.1", "F-2.2"):
        for clause in clauses:
            if clause == example or clause.startswith(example + "."):
                links.append((clause, "replay_branch_example", {"example": example}))
        links.extend((example, wrapper, {"example": example}) for wrapper in (
            "branch_example_factor_evidence", "compare_appendix_f_design_factors",
        ))
    with (folder / "appendix_f_api_links.jsonl").open("w", encoding="utf8", newline="\n") as output:
        for clause, wrapper, inputs in links:
            source = clauses[clause]
            row = {"clause_id": clause, "pdf_page": source["pdf_page"], "pdf_pages": source["pdf_pages"],
                   "wrapper": wrapper, "wrapper_inputs": inputs}
            output.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
