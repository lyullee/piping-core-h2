"""Extract the pressure, duration and medium criteria from PL-3.10.2."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path

def export(folder):
    candidate_id = 'b6a62044d0ebc5ba2887ecbd'
    hoop_id = '1fa243b375fcf871c9ea8a7d'
    pressure_id = '211857796a0be3ec2e89d612'
    pipe_id = 'bb97e34dc7fc58d7d76d9999'
    leak_id = _piping_reference_rc3('rc3:extraction.export_pl310_strength_test:15:14')
    personnel_id = '35ac521eacc20b9c8df2d0da'
    scope_id = 'd5422641458c59a6e30d7701'
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidates = {row['id']: row for row in map(json.loads, source) if row['id'] in (candidate_id, hoop_id, pressure_id, pipe_id, leak_id, personnel_id, scope_id)}
    scope = candidates[scope_id]
    normalized = re.sub(_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:22:24'), '', scope['raw_text'])
    reference = re.search(_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:23:26'), normalized)
    if scope['clause_id'] != 'PL-3.10.1' or reference is None or _piping_reference('extraction.export_pl310_strength_test:23:15') not in normalized or (_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:26:15') not in normalized):
        raise ValueError('Unexpected PL-3.10.1 post-construction test scope')
    scope_rule = {'clause_id': scope['clause_id'], 'candidate_id': scope_id, 'raw_text': scope['raw_text'], 'pdf_pages': sorted({source['pdf_page'] for source in scope['sources']}), 'postconstruction_test_required': True, 'pretest_eligible_kinds': ['fabricated_assembly', 'tie_in_section'], 'tie_in_connection_exempt': True, 'untested_welded_tie_in_requires_circumferential_weld_examination': True, 'examination_methods': ['radiographic', 'ultrasonic', 'other_nondestructive'], 'examination_reference_clause': reference[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:36:50')]}
    (folder / 'pl310_test_scope_rules.jsonl').write_text(json.dumps(scope_rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    candidate = candidates[candidate_id]
    text = candidate['raw_text']
    criteria = re.search(_piping_reference('extraction.export_pl310_strength_test:41:25'), text)
    if criteria is None or candidate['clause_id'] != 'PL-3.10.2':
        raise ValueError('Unexpected PL-3.10.2 strength test criteria')
    rule = {'clause_id': candidate['clause_id'], 'candidate_id': candidate_id, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': text, 'minimum_test_pressure_percent_of_maop': int(criteria[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:50:62')]), 'minimum_hold_hours': int(criteria[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:51:43')]), 'preferred_medium': criteria[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:52:37')].lower()}
    (folder / 'pl310_strength_test_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    hoop_text = candidates[hoop_id]['raw_text'].replace('mini- mum', 'minimum')
    caps = re.findall(_piping_reference('extraction.export_pl310_strength_test:56:22'), hoop_text)
    pressure = re.search(_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:59:25'), candidates[pressure_id]['raw_text'])
    if [location for _, location in caps] != _piping_reference('extraction.export_pl310_strength_test:58:45') or pressure is None:
        raise ValueError('Unexpected PL-3.10.5 pneumatic test limits')
    pipe_text = candidates[pipe_id]['raw_text']
    factor = re.search(_piping_reference('extraction.export_pl310_strength_test:61:23'), pipe_text)
    if factor is None:
        raise ValueError('Unexpected PL-3.10.5(c) new-pipe or joint factor requirement')
    basis_rows = ((hoop_id, '(a)', {'maximum_hoop_stress_percent_of_smys_by_class': {location: int(percent) for percent, location in caps}, 'operator': '<'}), (pressure_id, '(b)', {'maximum_operating_pressure_percent_of_field_test_pressure': int(pressure[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:69:104')]), 'operator': '<='}), (pipe_id, '(c)', {'new_pipe_required': True, 'joint_factor_table': factor[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:71:82')], 'required_longitudinal_joint_factor': factor[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:72:71')], 'operator': '=='}))
    with (folder / 'pl310_pneumatic_test_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for identifier, suffix, limits in basis_rows:
            candidate = candidates[identifier]
            if candidate['clause_id'] != 'PL-3.10.5':
                raise ValueError(f'Unexpected clause for pneumatic test requirement {identifier}')
            output.write(json.dumps({'clause_id': candidate['clause_id'] + suffix, 'candidate_id': identifier, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': candidate['raw_text'], **limits}, ensure_ascii=False) + '\n')
    leak = candidates[leak_id]
    text = leak['raw_text']
    timed = re.search(_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:88:22'), text)
    trigger = re.search(_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:89:24'), text)
    detector = re.search(_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:90:25'), text)
    if not all((timed, trigger, detector)) or leak['clause_id'] != 'PL-3.10.7':
        raise ValueError('Unexpected PL-3.10.7(c) leak test criteria')
    rule = {'clause_id': 'PL-3.10.7(c)', 'candidate_id': leak_id, 'raw_text': text, 'pdf_pages': sorted({source['pdf_page'] for source in leak['sources']}), 'strength_test_minimum_hoop_stress_percent_of_smys': int(trigger[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:96:73')]), 'minimum_leak_test_minutes': int(timed[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:97:47')]), 'minimum_leak_test_pressure_psi': int(timed[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:98:52')]), 'maximum_leak_test_pressure_hoop_stress_percent_of_smys': int(timed[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:99:76')]), 'detector_exam_approximate_hoop_stress_percent_of_smys': int(detector[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:100:78')])}
    (folder / 'pl310_leak_test_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    personnel = candidates[personnel_id]
    text = personnel['raw_text']
    onset = re.search(_piping_reference('extraction.export_pl310_strength_test:105:22'), text)
    if onset is None or personnel['clause_id'] != 'PL-3.10.7' or _piping_reference('extraction.export_pl310_strength_test:107:15') not in text or (_piping_reference('extraction.export_pl310_strength_test:108:15') not in text):
        raise ValueError('Unexpected PL-3.10.7(d) test area exclusion rules')
    rule = {'clause_id': 'PL-3.10.7(d)', 'candidate_id': personnel_id, 'raw_text': text, 'pdf_pages': sorted({source['pdf_page'] for source in personnel['sources']}), 'employee_and_public_safety_required_for_all_tests': True, 'test_media': ['air', 'inert_gas'], 'exclusion_starts_at_first_rise_from_hoop_stress_percent_of_smys': int(onset[_piping_reference_rc3('rc3:extraction.export_pl310_strength_test:117:85')]), 'exclusion_ends_when_reduced_to': 'maximum_operating_pressure'}
    (folder / 'pl310_test_area_safety_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
