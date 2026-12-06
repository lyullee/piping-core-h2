"""Extract the storage container spacing formula from PL-3.12.3(c)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path

def export(folder):
    candidate_id = _piping_reference_rc3('rc3:extraction.export_pl312_clearance:11:19')
    relief_id = '1c3920e5de15786a9288cde3'
    installation_id = '822cab13a9962b8bcbe12170'
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidates = {row['id']: row for row in map(json.loads, source) if row['id'] in (candidate_id, relief_id, installation_id)}
    candidate = candidates[candidate_id]
    text = candidate['raw_text']
    coefficients = re.search(_piping_reference_rc3('rc3:extraction.export_pl312_clearance:19:29'), text)
    if candidate['clause_id'] != 'PL-3.12.3' or coefficients is None or _piping_reference('extraction.export_pl312_clearance:19:15') not in text or (_piping_reference_rc3('rc3:extraction.export_pl312_clearance:22:15') not in text) or (_piping_reference_rc3('rc3:extraction.export_pl312_clearance:23:15') not in text):
        raise ValueError('Unexpected PL-3.12.3(c) container clearance formula')
    rule = {'clause_id': 'PL-3.12.3(c)', 'candidate_id': candidate_id, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': text, 'numerator_multiplier': int(coefficients[_piping_reference_rc3('rc3:extraction.export_pl312_clearance:29:49')]), 'denominator': int(coefficients[_piping_reference_rc3('rc3:extraction.export_pl312_clearance:30:40')].replace(',', '')), 'variable_units': {'C': 'in', 'D': 'in', 'P': 'psig', 'F': 'dimensionless'}, 'design_factor_reference': 'PL-3.7.1(a)'}
    (folder / 'pl312_container_clearance_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    relief = candidates[relief_id]
    text = relief['raw_text']
    limit = re.search(_piping_reference_rc3('rc3:extraction.export_pl312_clearance:39:22'), text)
    if limit is None or relief['clause_id'] != 'PL-3.12.5':
        raise ValueError('Unexpected PL-3.12.5 pressure relief limit')
    rule = {'clause_id': relief['clause_id'], 'candidate_id': relief_id, 'raw_text': text, 'pdf_pages': sorted({source['pdf_page'] for source in relief['sources']}), 'holder_kinds': ['pipe', 'bottle'], 'maximum_pressure_percent_of_design_pressure': int(limit[_piping_reference_rc3('rc3:extraction.export_pl312_clearance:46:65')]), 'operator': '<='}
    (folder / 'pl312_relief_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    installation = candidates[installation_id]
    text = re.sub(_piping_reference_rc3('rc3:extraction.export_pl312_clearance:53:18'), '', installation['raw_text'])
    depth = re.search(_piping_reference('extraction.export_pl312_clearance:52:22'), text)
    water = re.search(_piping_reference_rc3('rc3:extraction.export_pl312_clearance:55:22'), text)
    reference = re.search(_piping_reference_rc3('rc3:extraction.export_pl312_clearance:56:26'), text)
    if installation['clause_id'] != 'PL-3.12.3' or not all((depth, water, reference)):
        raise ValueError('Unexpected PL-3.12.3(d) installation criteria')
    rule = {'clause_id': 'PL-3.12.3(d)', 'candidate_id': installation_id, 'raw_text': installation['raw_text'], 'pdf_pages': sorted({source['pdf_page'] for source in installation['sources']}), 'bottle_top_minimum_depth_in': int(depth[_piping_reference_rc3('rc3:extraction.export_pl312_clearance:63:49')]), 'bottle_top_frost_depth_operator': '>', 'pipe_holder_strength_test_reference': reference[_piping_reference_rc3('rc3:extraction.export_pl312_clearance:65:57')], 'water_required_at_minimum_test_hoop_stress_percent_of_smys': int(water[_piping_reference_rc3('rc3:extraction.export_pl312_clearance:66:80')])}
    (folder / 'pl312_installation_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
