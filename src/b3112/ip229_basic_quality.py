"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from fractions import Fraction
from .ip34_design_evidence import Finding
from .ip229_joint_quality import RadiographyEvidence, summarize_full_radiography
NOTE_CHECKS = _piping_reference('b3112.ip229_basic_quality:8:14')

def review_basic_factor(rows, *, description, designation=None, evidence=None, full_interval_records=None):
    """Match the printed manufacturing description, ignoring whitespace and case."""
    key = ''.join(description.casefold().split())
    candidates = [row for row in rows if row['description_raw'].casefold() == key]
    if designation is not None:
        designation = str(designation).strip().casefold()
        candidates = [row for row in candidates if designation in _designations(row) or not _designations(row)]
    if not candidates:
        return {'status': 'no_match', 'factor': None, 'candidates': [], 'findings': ()}
    if len(candidates) != 1:
        return {'status': 'ambiguous', 'factor': None, 'candidates': candidates, 'findings': ()}
    row, = candidates
    evidence = {} if evidence is None else evidence
    result = {}
    if full_interval_records is not None:
        if '2' not in row['note_labels']:
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip229_basic_quality:30:29'))
        if 'all_welds_including_base_material_passed_full_rt' in evidence:
            raise ValueError('Provide interval records or a Note (2) full RT summary')
        summary, gaps = summarize_full_radiography(RadiographyEvidence(), **full_interval_records)
        evidence = {**evidence, 'all_welds_including_base_material_passed_full_rt': summary.full_coverage}
        if 'radiograph' in key and 'printed_radiography_met' not in evidence:
            evidence['printed_radiography_met'] = summary.full_coverage
        result['interval_gaps'] = gaps
    checks = []
    if designation is None and _designations(row):
        checks.append(('designation', _piping_reference_rc3('rc3:b3112.ip229_basic_quality:40:38'), row['pdf_page'], None))
    if 'radiograph' in key:
        checks.append(('printed_radiography_met', _piping_reference_rc3('rc3:b3112.ip229_basic_quality:42:50'), row['pdf_page'], evidence.get('printed_radiography_met')))
    for note in row['notes']:
        label = note['label']
        summary = f'note_{label}_addressed'
        clause = f"{_piping_reference_rc3('rc3:b3112.ip229_basic_quality:47:19:f0')}{label})"
        fields = NOTE_CHECKS.get(label, ())
        fitting_details = label == '5' and bool({'mss_sp43_lightweight_fitting', 'full_penetration_welds'} & evidence.keys())
        has_details = fitting_details or any((field in evidence for field in fields))
        if fitting_details:
            applies = evidence.get('mss_sp43_lightweight_fitting')
            if applies is False:
                checks.append(('mss_sp43_condition_satisfied', clause, note['pdf_page'], True))
            elif applies is True:
                checks.append(('full_penetration_welds', clause, note['pdf_page'], evidence.get('full_penetration_welds')))
            elif applies is None:
                checks.append(('mss_sp43_lightweight_fitting', clause, note['pdf_page'], None))
            else:
                raise ValueError('mss_sp43_lightweight_fitting must be boolean or unknown')
        elif has_details:
            checks.extend(((field, clause, note['pdf_page'], evidence.get(field)) for field in fields))
        else:
            checks.append((summary, clause, note['pdf_page'], evidence.get(summary)))
        if has_details:
            summary_value = evidence.get(summary)
            if summary_value is not None and type(summary_value) is not bool:
                raise ValueError(f'{summary} must be boolean or unknown')
            if summary_value is False:
                checks.append((summary, clause, note['pdf_page'], False))
    findings = []
    for field, clause, page, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        findings.append(Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page))
    statuses = {finding.status for finding in findings}
    status = 'not_met' if 'not_met' in statuses else 'needs_evidence' if 'needs_evidence' in statuses else 'met'
    return {**result, 'status': status, 'factor': Fraction(row['factor']) if status == 'met' else None, 'candidates': candidates, 'findings': tuple(findings)}

def _designations(row):
    printed = row['class_raw']
    if printed in (None, '...'):
        return ()
    printed = printed.casefold()
    return tuple(printed.removeprefix('grade').removeprefix('type').split(','))
