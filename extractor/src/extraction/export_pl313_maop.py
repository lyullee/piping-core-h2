"""Extract the PL-3.13.2(b)(2) test-pressure basis for MAOP."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path

def export(folder):
    with (folder / 'clause_spans.jsonl').open(encoding='utf8') as source:
        pressure_control, = (row for row in map(json.loads, source) if row['clause_id'] == 'PL-3.13')
    lines = [line for line in pressure_control['lines'] if line['clause_label'] == 'PL-3.13.5']
    start = next((index for index, line in enumerate(lines) if line['search_text'].startswith(_piping_reference('extraction.export_pl313_maop:13:51'))))
    end = next((index for index in range(start + 1, len(lines)) if lines[index]['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_pl313_maop:17:57'))))
    scope_lines = lines[start:end]
    target = re.search(_piping_reference_rc3('rc3:extraction.export_pl313_maop:19:23'), ' '.join((line['search_text'] for line in scope_lines)))
    if target is None:
        raise ValueError('Unexpected PL-3.13.5 applicability referral')
    scope_rule = {'clause_id': 'PL-3.13.5', 'source_lines': scope_lines, 'pdf_pages': sorted({line['pdf_page'] for line in scope_lines}), 'out_of_scope_reference_clause': target[_piping_reference_rc3('rc3:extraction.export_pl313_maop:25:48')], 'applicability_evidence_field': 'within_customer_pressure_and_demand_scope'}
    (folder / 'pl313_customer_scope_rules.jsonl').write_text(json.dumps(scope_rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    candidate_id = '7024c0814b6209ef5acc012f'
    uprating_id = 'acef1041611eb2be21ffaef4'
    regulator_id = 'd5cb3c648bd5b0c354c21018'
    secondary_id = _piping_reference_rc3('rc3:extraction.export_pl313_maop:34:19')
    outdoor_id = _piping_reference_rc3('rc3:extraction.export_pl313_maop:35:17')
    capacity_ids = ('28e48f7e5990eea3b38814d0', '4685c3e39999397107add84e', '539cbb3dfa222cda9e65fa80', '1b75110776d7ff18e1d689b7')
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidates = {row['id']: row for row in map(json.loads, source) if row['id'] in (candidate_id, regulator_id, secondary_id, outdoor_id, uprating_id, *capacity_ids)}
    candidate = candidates[candidate_id]
    uprating = candidates[uprating_id]
    ratio = re.search(_piping_reference('extraction.export_pl313_maop:43:22'), uprating['raw_text'])
    if ratio is None or uprating['clause_id'] != 'PL-3.14':
        raise ValueError('Unexpected PL-3.14(h)(4) MAOP ceiling')
    (folder / 'pl314_class1_uprating_rules.jsonl').write_text(json.dumps({'clause_id': 'PL-3.14(h)(4)(-b)', 'candidate_id': uprating_id, 'raw_text': uprating['raw_text'], 'pdf_pages': sorted({source['pdf_page'] for source in uprating['sources']}), 'maximum_percent_of_new_line_maop': int(ratio[_piping_reference_rc3('rc3:extraction.export_pl313_maop:53:58')]), 'operator': '<='}, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    raw_text = candidate['raw_text']
    divisor = re.search(_piping_reference_rc3('rc3:extraction.export_pl313_maop:57:24'), raw_text)
    if divisor is None or candidate['clause_id'] != 'PL-3.13.2':
        raise ValueError('Unexpected PL-3.13.2(b)(2) test-pressure basis')
    rule = {'clause_id': 'PL-3.13.2(b)(2)', 'candidate_id': candidate_id, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': raw_text, 'pressure_basis': 'postconstruction_test_pressure', 'pressure_divisor': divisor[_piping_reference_rc3('rc3:extraction.export_pl313_maop:66:36')]}
    (folder / 'pl313_maop_test_pressure_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    regulator = candidates[regulator_id]
    text = regulator['raw_text']
    increase = re.search(_piping_reference('extraction.export_pl313_maop:71:25'), text)
    if increase is None or regulator['clause_id'] != 'PL-3.13.5':
        raise ValueError('Unexpected PL-3.13.5(a)(5) no-flow pressure criterion')
    rule = {'clause_id': 'PL-3.13.5(a)(5)', 'candidate_id': regulator_id, 'raw_text': text, 'pdf_pages': sorted({source['pdf_page'] for source in regulator['sources']}), 'pressure_basis': 'flowing_discharge_pressure', 'maximum_increase_percent': int(increase[_piping_reference_rc3('rc3:extraction.export_pl313_maop:80:49')]), 'maximum_percent_of_flowing_pressure': _piping_reference_rc3('rc3:extraction.export_pl313_maop:81:47') + int(increase[_piping_reference_rc3('rc3:extraction.export_pl313_maop:81:66')]), 'operator': '<='}
    (folder / 'pl313_service_regulator_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    secondary, outdoor = (candidates[secondary_id], candidates[outdoor_id])
    setting = re.search(_piping_reference('extraction.export_pl313_maop:86:24'), secondary['raw_text'])
    failure = re.search(_piping_reference('extraction.export_pl313_maop:87:24'), secondary['raw_text'])
    recommendation = re.search(_piping_reference('extraction.export_pl313_maop:88:31'), outdoor['raw_text'])
    if not all((setting, failure, recommendation)) or any((row['clause_id'] != 'PL-3.13.5' for row in (secondary, outdoor))):
        raise ValueError('Unexpected PL-3.13.5 customer delivery limits')
    delivery_rules = ((secondary, '(c)(1)', 'secondary_regulator', {'maximum_secondary_setpoint_psi': int(setting[_piping_reference_rc3('rc3:extraction.export_pl313_maop:97:58')]), 'maximum_failure_inlet_pressure_psi': int(failure[_piping_reference_rc3('rc3:extraction.export_pl313_maop:98:62')])}), (outdoor, '(c)(3)', 'outdoor_relief', {'required_inlet_ceiling_basis': 'manufacturer_safe_inlet_psi', 'recommended_maximum_inlet_psi': int(recommendation[_piping_reference_rc3('rc3:extraction.export_pl313_maop:102:64')])}))
    with (folder / 'pl313_customer_delivery_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row, suffix, method, limits in delivery_rules:
            output.write(json.dumps({'clause_id': row['clause_id'] + suffix, 'candidate_id': row['id'], 'method': method, 'raw_text': row['raw_text'], 'pdf_pages': sorted({source['pdf_page'] for source in row['sources']}), **limits}, ensure_ascii=False) + '\n')
    capacity_rows = [candidates[identifier] for identifier in capacity_ids]
    general, low, remote, series = capacity_rows
    increase = re.search(_piping_reference_rc3('rc3:extraction.export_pl313_maop:114:25'), general['raw_text'])
    if increase is None or _piping_reference_rc3('rc3:extraction.export_pl313_maop:115:28') not in low['raw_text'] or _piping_reference_rc3('rc3:extraction.export_pl313_maop:116:15') not in remote['raw_text'] or (_piping_reference('extraction.export_pl313_maop:115:15') not in series['raw_text']) or (_piping_reference('extraction.export_pl313_maop:116:15') not in series['raw_text']) or any((row['clause_id'] != 'PL-3.13.6' for row in capacity_rows)):
        raise ValueError('Unexpected PL-3.13.6(h) station capacity criteria')
    criteria = ({'pressure_basis': 'maop', 'pressure_increase_percent': int(increase[_piping_reference_rc3('rc3:extraction.export_pl313_maop:122:77')])}, {'pressure_basis': 'unsafe_equipment_pressure'}, _piping_reference('extraction.export_pl313_maop:122:8'), _piping_reference('extraction.export_pl313_maop:123:8'))
    with (folder / 'pl313_station_capacity_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for number, (row, criterion) in enumerate(zip(capacity_rows, criteria, strict=True), 1):
            output.write(json.dumps({'clause_id': f'PL-3.13.6(h)({number})', 'candidate_id': row['id'], 'raw_text': row['raw_text'], 'pdf_pages': sorted({source['pdf_page'] for source in row['sources']}), **criterion}, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
