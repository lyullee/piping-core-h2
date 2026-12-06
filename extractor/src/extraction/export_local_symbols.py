"""Extract clause-scoped symbol definitions with positioned word evidence."""

from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path


APPENDIX_B = _piping_reference('extraction.export_local_symbols:9:13')
APPENDIX_F = _piping_reference('extraction.export_local_symbols:17:13')
SECTIONS = (("B", "B-3", _piping_reference('extraction.export_local_symbols:33:25'), APPENDIX_B), ("F", "F-1", _piping_reference('extraction.export_local_symbols:33:56'), APPENDIX_F))
PRINTED_EXPRESSIONS = {
    ("B-3", "S_a"): (_piping_reference('extraction.export_local_symbols:35:21'), ("i_a", "F_a", "A_p"), set(range(_piping_reference('extraction.export_local_symbols:35:73'), _piping_reference('extraction.export_local_symbols:35:78')))),
    ("F-1", "L"): _piping_reference('extraction.export_local_symbols:36:18'),
    ("F-1", "r_1"): _piping_reference('extraction.export_local_symbols:37:20'),
}


def extract_section(db, appendix, clause, page, definitions):
    lines = [line for line in appendix["lines"] if line["clause_label"] == clause and line["pdf_page"] == page]
    word_positions = {ordinal: index for index, line in enumerate(lines)
                      for ordinal in line["word_ordinals"]}
    words = dict(db.execute("""SELECT ordinal,json_extract(content_json,'$.text')
                               FROM geometry WHERE pdf_page=? AND kind='word'""", (page,)))
    for symbol, ordinals, end, definition in definitions:
        if "_".join(words[ordinal] for ordinal in ordinals) != symbol:
            raise ValueError(f"{clause}: positioned words do not match {symbol}")
        positions = [word_positions[ordinal] for ordinal in (*ordinals, end)]
        source = lines[min(positions):max(positions) + 1]
        entry = {
            "symbol": symbol, "clause_id": clause, "pdf_page": page, "definition": definition,
            "status": "extracted_candidate", "symbol_word_ordinals": ordinals,
            "source_lines": [{key: line[key] for key in ("bbox", "word_ordinals", "search_text")}
                             for line in source],
        }
        if (clause, symbol) in PRINTED_EXPRESSIONS:
            expression, inputs, anchors = PRINTED_EXPRESSIONS[clause, symbol]
            formula_lines = [line for line in entry["source_lines"] if anchors.intersection(line["word_ordinals"])]
            if not anchors.issubset(ordinal for line in formula_lines for ordinal in line["word_ordinals"]):
                raise ValueError(f"{clause}: incomplete formula evidence for {symbol}")
            entry["printed_expression"] = {
                "expression": expression, "input_symbols": inputs, "source_lines": formula_lines,
            }
        yield entry


def export(folder):
    with (folder / "supplement_spans.jsonl").open(encoding="utf-8-sig") as stream:
        appendices = {row["section"]: row for row in map(json.loads, stream) if row["section"] in {"B", "F"}}
    uri = (folder / "staging.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        entries = [entry for section, clause, page, definitions in SECTIONS
                   for entry in extract_section(db, appendices[section], clause, page, definitions)]
    with (folder / "local_symbols.jsonl").open("w", encoding="utf8", newline="\n") as output:
        for entry in entries:
            output.write(json.dumps(entry, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
