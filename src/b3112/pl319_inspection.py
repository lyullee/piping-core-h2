"""Daily weld sampling and individual examination checks under PL-3.19."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from math import ceil
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class DailyWeldPlan:
    random_sample_minimum: int | None
    all_unproof_tested_tie_ins_required: bool | None
    findings: tuple[Finding, ...]
    applied_sample_percent: Fraction | None = None
    special_site_absolute_minimum: int | None = None
    operating_hoop_stress_fraction_of_smys: Fraction | None = None

def _check(field, clause, value, page):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def review_connection_examination(*, kind: str, visually_examined: bool | None=None, engineering_requires_weld_nde: bool | None=None, specified_weld_nde_performed: bool | None=None, brazement_examination_selected_per_design: bool | None=None) -> tuple[Finding, ...]:
    """Check the common connection examination requirements under PL-3.19."""
    if type(kind) is not str or kind not in ('welded', 'brazed'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl319_inspection:39:25'))
    for value in (visually_examined, engineering_requires_weld_nde, specified_weld_nde_performed, brazement_examination_selected_per_design):
        if value is not None and type(value) is not bool:
            raise ValueError('Connection examination evidence must be bool or None')
    visual = _check('connection_visually_examined', 'PL-3.19(a)', visually_examined, 166)
    if kind == 'brazed':
        return (visual, _check('brazement_examination_selected_per_design', 'PL-3.19(d)', brazement_examination_selected_per_design, _piping_reference_rc3('rc3:b3112.pl319_inspection:47:73')))
    if engineering_requires_weld_nde is False:
        return (visual, Finding('specified_weld_nde_performed', 'PL-3.19(b)', 'not_applicable', _piping_reference_rc3('rc3:b3112.pl319_inspection:49:95')))
    return (visual, _check('specified_weld_nde_performed', 'PL-3.19(b)', specified_weld_nde_performed if engineering_requires_weld_nde else None, _piping_reference_rc3('rc3:b3112.pl319_inspection:51:99')))

def _validate_special_site_percentages(values):
    if not isinstance(values, (tuple, list)) or len(values) != 2:
        raise ValueError('Special-site sample percentages require two rates')
    full, floor = values
    if type(full) is not int or type(floor) is not int or (not 0 < floor <= full <= 100):
        raise ValueError('Invalid special-site sample percentages')
    return (full, floor)

def review_daily_sample(*, operating_hoop_stress, smys, location_class: int, field_butt_welds: int, special_site: bool=False, full_examination_practical: bool | None=None, engineering_sample_percent=None, randomly_selected_and_examined_full_circumference: int | None=None, all_unproof_tested_tie_ins_examined: bool | None=None, special_site_sample_percentages: tuple[int, int]=_piping_reference('b3112.pl319_inspection:66:55')) -> DailyWeldPlan:
    """See the public API and extraction documentation."""
    if type(location_class) is not int or not 1 <= location_class <= 4:
        raise ValueError('location_class must be 1 through 4')
    if type(field_butt_welds) is not int or field_butt_welds < 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl319_inspection:78:25'))
    count = randomly_selected_and_examined_full_circumference
    if count is not None and (type(count) is not int or not 0 <= count <= field_butt_welds):
        raise ValueError('Examined count must be an integer within the daily population')
    if type(special_site) is not bool or (full_examination_practical is not None and type(full_examination_practical) is not bool):
        raise ValueError('Invalid site or practicality evidence')
    if all_unproof_tested_tie_ins_examined is not None and type(all_unproof_tested_tie_ins_examined) is not bool:
        raise ValueError('Tie-in examination evidence must be bool or None')
    override = None if engineering_sample_percent is None else _dimension(engineering_sample_percent, 'design sample percent', allow_zero=True)
    if override is not None and override > 100:
        raise ValueError('Sample percentage cannot exceed 100')
    if special_site_sample_percentages is not None:
        _validate_special_site_percentages(special_site_sample_percentages)
    hoop = _dimension(operating_hoop_stress, _piping_reference_rc3('rc3:b3112.pl319_inspection:94:45'), allow_zero=True)
    strength = _dimension(smys, 'SMYS')
    hoop_fraction = hoop / strength
    if hoop_fraction < Fraction(_piping_reference_rc3('rc3:b3112.pl319_inspection:97:32'), _piping_reference_rc3('rc3:b3112.pl319_inspection:97:35')):
        return DailyWeldPlan(None, None, (Finding('daily_sampling', 'PL-3.19(c)', 'not_applicable', _piping_reference_rc3('rc3:b3112.pl319_inspection:99:83')),), operating_hoop_stress_fraction_of_smys=hoop_fraction)
    absolute_minimum = None
    if special_site:
        clause = 'PL-3.19(c)(5)'
        full_percent, floor_percent = _validate_special_site_percentages(special_site_sample_percentages)
        percent = floor_percent if full_examination_practical is False else full_percent
        absolute_minimum = ceil(field_butt_welds * Fraction(floor_percent, _piping_reference_rc3('rc3:b3112.pl319_inspection:107:75')))
    else:
        clause = f'PL-3.19(c)({location_class})'
        percent = _piping_reference('b3112.pl319_inspection:108:18')[location_class - 1] if override is None else override
    minimum = ceil(field_butt_welds * Fraction(percent) / 100)
    sample_ok = None if count is None else count >= minimum
    if special_site and full_examination_practical is None and (sample_ok is False):
        if count >= absolute_minimum:
            sample_ok = None
    return DailyWeldPlan(minimum, True, (_check('daily_random_full_circumference_examination_count', clause, sample_ok, _piping_reference_rc3('rc3:b3112.pl319_inspection:117:87')), _check('all_unproof_tested_tie_ins_examined', 'PL-3.19(c)(5)', all_unproof_tested_tie_ins_examined, _piping_reference_rc3('rc3:b3112.pl319_inspection:118:108'))), applied_sample_percent=Fraction(percent), special_site_absolute_minimum=absolute_minimum, operating_hoop_stress_fraction_of_smys=hoop_fraction)

def review_weld_examination(*, kind: str, nde_personnel_per_gr4: bool | None=None, visual_examined: bool | None=None, method: str | None=None, comparable_method_accepted: bool | None=None, entire_circumference_examined: bool | None=None, circumferential_weld_in_bend: bool | None=None, pwht_performed: bool | None=None, nde_after_applicable_procedures: bool | None=None, nde_after_bending: bool | None=None, nde_after_pwht: bool | None=None) -> tuple[Finding, ...]:
    """Check one weld under PL-3.19.2. Method-specific requirements also apply."""
    if type(kind) is not str or kind not in ('butt', 'fillet', 'socket', 'other'):
        raise ValueError('Unknown weld kind')
    if method is not None and (type(method) is not str or method not in ('rt', 'ut', 'mt', 'other')):
        raise ValueError('Unknown NDE method')
    triggers = (circumferential_weld_in_bend, pwht_performed)
    timing = (nde_after_bending, nde_after_pwht)
    if any((value is not None and type(value) is not bool for value in (*triggers, *timing, nde_after_applicable_procedures, comparable_method_accepted))):
        raise ValueError('Invalid NDE timing evidence')
    findings = [_check('nde_personnel_per_gr4', 'PL-3.19.2', nde_personnel_per_gr4, _piping_reference_rc3('rc3:b3112.pl319_inspection:142:76')), _check('visually_examined', 'PL-3.19.2(a)', visual_examined, _piping_reference_rc3('rc3:b3112.pl319_inspection:143:69'))]
    butt_method_ok = None if method is None else method in ('rt', 'ut')
    fillet_or_socket_method_ok = None if method is None else True if method == 'mt' else comparable_method_accepted
    for field, applies, value in (('butt_weld_rt_or_ut_used', kind == 'butt', butt_method_ok), ('fillet_or_socket_weld_mt_or_comparable_used', kind in ('fillet', 'socket'), fillet_or_socket_method_ok)):
        finding = _check(field, 'PL-3.19.2(b)', value, 167) if applies else Finding(field, 'PL-3.19.2(b)', 'not_applicable', 167)
        findings.append(finding)
        if applies:
            findings.append(_check('required_nde_method_used', finding.clause, value, finding.pdf_page))
    findings.append(_check('entire_circumference_examined', 'PL-3.19.2(b)', entire_circumference_examined, 167))
    if triggers == (False, False):
        findings.append(Finding('nde_after_bending_or_pwht', 'PL-3.19.2(c)', 'not_applicable', 167))
    else:
        required_timing = [(nde_after_applicable_procedures if value is None else value) if applies else None for applies, value in zip(triggers, timing) if applies is not False]
        timing_ok = False if False in required_timing else None if None in required_timing else True
        findings.append(_check('nde_after_bending_or_pwht', 'PL-3.19.2(c)', timing_ok, 167))
    return tuple(findings)
