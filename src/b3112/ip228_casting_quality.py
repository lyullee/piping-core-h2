"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def review_casting_surface_exam(method, *, all_surfaces_examined=None, method_complies=None, reference_comparison_passed=None, magnetic_material=None):
    """Review Note (2) evidence for one casting."""
    methods = _piping_reference('b3112.ip228_casting_quality:10:14')
    code, note, standard = methods[method]
    checks = {'all_surfaces_examined': all_surfaces_examined, f'method_complies_with_{standard}': method_complies, 'mss_sp53_acceptance_with_astm_e125_reference': reference_comparison_passed}
    if method == 'MT':
        checks['magnetic_material'] = magnetic_material
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, value in checks.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        findings.append(Finding(field, f'Table IP-2.2.8-1 Note {note}', statuses[value], 93))
    met = False if False in checks.values() else None if None in checks.values() else True
    return {'status': statuses[met], f'note_{code}_met': met, 'findings': tuple(findings)}

def review_casting_surface_finish(*, all_surfaces_machined=None, method_complies=None, maximum_ra=None, unit=None):
    """Review the maximum measured roughness under Table IP-2.2.8-1 Note (1)."""
    thresholds = {'um': Fraction(_piping_reference_rc3('rc3:b3112.ip228_casting_quality:34:33')), 'uin': Fraction(_piping_reference_rc3('rc3:b3112.ip228_casting_quality:34:57'))}
    within_limit = None
    if maximum_ra is not None:
        if unit not in thresholds:
            raise ValueError('Specify um or uin for surface roughness')
        within_limit = _dimension(maximum_ra, 'maximum Ra', allow_zero=True) <= thresholds[unit]
    checks = {'all_surfaces_machined': all_surfaces_machined, 'method_complies_with_asme_b46_1': method_complies, 'maximum_ra_within_limit': within_limit}
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, value in checks.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        findings.append(Finding(field, 'Table IP-2.2.8-1 Note (1)', statuses[value], 93))
    met = False if False in checks.values() else None if None in checks.values() else True
    return {'status': statuses[met], 'note_1_met': met, 'findings': tuple(findings)}

def review_casting_ut_report(*, full_coverage=None, method_complies=None, indications=None):
    """Review ASTM E114 coverage and defect-depth measurements under Note (3)(a).

    Supply (depth, local wall thickness) pairs in consistent units. An empty
    sequence documents no detected defects. None indicates missing measurements.
    """
    ratios = None if indications is None else tuple((_dimension(depth, 'defect depth', allow_zero=True) / _dimension(wall, 'local wall thickness') for depth, wall in indications))
    checks = {'full_coverage': full_coverage, 'method_complies_with_astm_e114': method_complies, 'defect_depth_at_most_five_percent': None if ratios is None else all((ratio <= Fraction(_piping_reference_rc3('rc3:b3112.ip228_casting_quality:68:30'), _piping_reference_rc3('rc3:b3112.ip228_casting_quality:68:33')) for ratio in ratios))}
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, value in checks.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        findings.append(Finding(field, 'Table IP-2.2.8-1 Note (3)(a)', statuses[value], 93))
    met = False if False in checks.values() else None if None in checks.values() else True
    return {'status': statuses[met], 'note_3a_met': met, 'depth_ratios': ratios, 'findings': tuple(findings)}

def _review_casting_rt_report(row, *, standard=None, criteria_level=None, full_coverage=None, method_complies=None, reference_comparison_passed=None, report_record=None):
    """Check the criteria identified by a report and its ASTM comparison outcome."""
    from .casting_rt import RTReportInput, resolve_report, own_row
    from .provenance import provenance_sha256
    row = own_row(row)
    inputs = RTReportInput(standard, criteria_level, full_coverage, method_complies, reference_comparison_passed)
    _, _, _, inputs = resolve_report(material=row['material'], thickness=None, unit=None, report=inputs, record=report_record)
    standard, criteria_level = (inputs.standard, inputs.criteria_level)
    full_coverage, method_complies, reference_comparison_passed = (inputs.full_coverage, inputs.method_complies, inputs.reference_comparison_passed)
    checks = {'reference_standard_matches': None if standard is None else standard == row['standard'], 'full_coverage': full_coverage, 'method_complies_with_astm_e142': method_complies, 'reference_comparison_passed': reference_comparison_passed}
    if row['level_or_class'] is not None:
        checks['report_criteria_level_matches'] = None if criteria_level is None else criteria_level == row['level_or_class']
    if report_record is not None:
        bounds = row['thickness_' + report_record.unit] if report_record.unit is not None else row['thickness_mm']
        selected_thickness = None if report_record.thickness is None else True if bounds is None else (bounds[0] is None or Fraction(bounds[_piping_reference_rc3('rc3:b3112.ip228_casting_quality:104:50')]) < report_record.thickness) and report_record.thickness <= Fraction(bounds[_piping_reference_rc3('rc3:b3112.ip228_casting_quality:104:124')])
        checks['record_thickness_selects_criterion'] = True if bounds is None else selected_thickness
        checks['casting_geometry_reference_declared'] = bool(report_record.geometry) or None
        checks['declared_reference_standard_edition_present'] = bool(report_record.standard_edition) or None
        checks['report_record_reference_declared'] = bool(report_record.record_refs) or None
        checks['discontinuity_inventory_complete'] = report_record.discontinuity_inventory_complete
        empty_complete = not report_record.discontinuity_codes and report_record.discontinuity_inventory_complete is True
        checks['discontinuity_kind_matches'] = True if empty_complete else None if report_record.discontinuity_kind is None else report_record.discontinuity_kind == row['discontinuity_kind']
        checks['discontinuity_codes_match'] = all((code in row['discontinuity_codes'] for code in report_record.discontinuity_codes)) if report_record.discontinuity_codes or empty_complete else None
    findings = []
    for field, value in checks.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        clause = 'Table IP-2.2.8-1 Note (3)(b)' if field in {'full_coverage', 'method_complies_with_astm_e142'} else row['table_label']
        findings.append(Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], row['pdf_page']))
    statuses = {finding.status for finding in findings}
    status = 'not_met' if 'not_met' in statuses else 'needs_evidence' if 'needs_evidence' in statuses else 'met'
    return {'status': status, 'note_3b_met': {'met': True, 'not_met': False, 'needs_evidence': None}[status], 'findings': tuple(findings), 'source_row': row, 'source_row_sha256': provenance_sha256(row), 'report_inputs': inputs, 'report_record': report_record, 'report_evaluation': 'evaluated_against_selected_criterion', 'unused_report_fields': ('criteria_level',) if row['level_or_class'] is None and inputs.criteria_level is not None else (), 'source_validation': 'caller_supplied_unverified', 'film_interpretation': 'caller_declaration_not_performed', 'record_authenticity': 'not_authenticated', 'engineering_approval': 'not_evaluated'}

def review_casting_rt_report(row, *, standard=None, criteria_level=None, full_coverage=None, method_complies=None, reference_comparison_passed=None, report_record=None):
    """Check the criteria identified by a report and its ASTM comparison outcome."""
    return _review_casting_rt_report(**locals())

def review_basic_casting_factor(rows, *, temper=None, material_family_raw=None, listed_rating=None, specification_met=None, visual_exam_met=None, supplementary_exam_met=None):
    """Resolve a listed IX-2 factor and review the applicable supporting evidence."""
    for value in (listed_rating, specification_met, visual_exam_met, supplementary_exam_met):
        if value is not None and type(value) is not bool:
            raise ValueError('Casting evidence must be boolean or unknown')
    candidates = [row for row in rows if (temper is None or row['temper'] == temper.strip().upper()) and (material_family_raw is None or row['material_family_raw'].casefold() == ''.join(material_family_raw.casefold().split()))]
    result = {'factor': None, 'candidates': candidates, 'findings': ()}
    if listed_rating is True:
        return {**result, 'status': 'listed_rating_applies'}
    if len(candidates) != 1:
        return {**result, 'status': 'ambiguous' if candidates else 'no_match'}
    row, = candidates
    checks = [('listed_pressure_temperature_rating_absent', 'IP-2.2.8(a)', _piping_reference_rc3('rc3:b3112.ip228_casting_quality:158:69'), None if listed_rating is None else not listed_rating), ('specification_met', 'IP-2.2.8(b)', _piping_reference_rc3('rc3:b3112.ip228_casting_quality:160:45'), specification_met), ('visual_exam_met', 'IP-2.2.8(b)', _piping_reference_rc3('rc3:b3112.ip228_casting_quality:161:43'), visual_exam_met)]
    if row['temper'] is not None and temper is None:
        checks.append(('temper', 'Table IX-2', row['pdf_page'], None))
    if '4' in row['note_labels']:
        checks.append(('supplementary_exam_met', 'Table IX-2 Note (4)', row['pdf_page'], supplementary_exam_met))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = tuple((Finding(field, clause, statuses[value], page) for field, clause, page, value in checks))
    status = 'not_met' if any((f.status == 'not_met' for f in findings)) else 'needs_evidence' if any((f.status == 'needs_evidence' for f in findings)) else 'met'
    return {**result, 'status': status, 'findings': findings, 'factor': Fraction(row['factor']) if status == 'met' else None}

def review_supplementary_casting_factors(rows, *, every_casting_examined=None, examinations=None):
    """Return the highest supported supplementary factor and all combination findings."""
    examinations = {} if examinations is None else examinations
    known = {code for row in rows for group in row['required_groups'] for code in group}
    if not known:
        raise ValueError('Supplementary casting factor rows are missing')
    if examinations.keys() - known:
        raise ValueError(f'Unknown examination codes: {sorted(examinations.keys() - known)}')
    for value in (every_casting_examined, *examinations.values()):
        if value is not None and type(value) is not bool:
            raise ValueError('Examination evidence must be boolean or unknown')
    combinations = []
    for row in rows:
        groups = []
        for group in row['required_groups']:
            values = [examinations.get(code) for code in group]
            met = True if True in values else None if None in values else False
            groups.append({'alternatives': tuple(group), 'met': met})
        states = [every_casting_examined, *(group['met'] for group in groups)]
        status = 'not_met' if False in states else 'needs_evidence' if None in states else 'met'
        combinations.append({'status': status, 'factor': Fraction(row['factor']), 'groups': groups, 'source_row': row})
    supported = max((item['factor'] for item in combinations if item['status'] == 'met'), default=None)
    pending = sorted({item['factor'] for item in combinations if item['status'] == 'needs_evidence' and (supported is None or item['factor'] > supported)}, reverse=True)
    return {'factor': supported, 'pending_higher_factors': pending, 'combinations': combinations, 'every_casting_examined': every_casting_examined}
