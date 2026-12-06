"""Export the reviewed IP-9 construction referrals for SQLite lookup."""

from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path

from b3112.ip9_construction_scope import construction_referrals
from extraction.api import Snapshot


REVIEWED_WORDS = _piping_reference('extraction.export_ip_construction_referrals:10:17')


def citation_anchor(snapshot, clause, reference, label, source_lines, citations):
    reviewed = REVIEWED_WORDS.get((clause, reference))
    if reviewed:
        page, ordinal, text = reviewed
    else:
        citation, = [row for row in citations if row["native_label"] == label and row["source_word"]]
        page, ordinal = citation["pdf_page"], citation["source_word"]["ordinal"]
        text = reference if "(" in reference else "Appendix" if label == "Appendix A" else label
    word, = [row for row in snapshot.page_geometry(page, kind="word") if row["ordinal"] == ordinal]
    offset = word["payload"]["text"].find(text)
    if offset < 0 or not any(line["pdf_page"] == page and ordinal in line["word_ordinals"]
                             for line in source_lines):
        raise ValueError(f"Source anchor mismatch for {clause}: {reference}")
    return {"pdf_page": page, "word_ordinal": ordinal, "offset": offset, "bbox": word["bbox"]}


def extracted_referrals(folder):
    snapshot = Snapshot(folder)
    rows = []
    for clause, _ in construction_referrals():
        result = snapshot.ip_construction_references(clause, include_targets=True)
        citations = snapshot.references(clause_id=clause)
        for target in result["targets"]:
            reference = target["reference"]
            label = "Appendix A" if target["kind"] == "appendix" else reference.split("(")[0]
            if target["kind"] == "clause" and target["heading"] is None:
                raise ValueError(f"Missing target heading for {clause}: {reference}")
            rows.append({"clause_id": clause, "target_label": label, "target_kind": target["kind"],
                         "printed_reference": reference,
                         "citation_anchor": citation_anchor(
                             snapshot, clause, reference, label, result["source_lines"], citations),
                         "pdf_pages": sorted({line["pdf_page"] for line in result["source_lines"]})})
    return rows


def export(folder):
    rows = extracted_referrals(folder)
    with (folder / "ip_construction_referrals.jsonl").open("w", encoding="utf8", newline="\n") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
