"""Production weld hardness survey checks under IP-10.4.5.7."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
from .ip1043_acceptance import HardnessScale, ProductionHardnessReview, review_production_hardness

@owned_record
@dataclass(frozen=True)
class Location:
    id: str
    weld: Decimal | None = None
    haz_left: Decimal | None = None
    haz_right: Decimal | None = None

@owned_record
@dataclass(frozen=True)
class SurveyResult:
    minimum_locations: int
    findings: tuple[Finding, ...]
    hardness: ProductionHardnessReview

    def evaluate_survey(self, *, target_id='declared_weld'):
        """See the public API and extraction documentation."""
        from .evaluation import Evaluation, CheckResult
        if type(self.minimum_locations) is not int or self.minimum_locations < 1 or type(self.hardness) is not ProductionHardnessReview or (not isinstance(self.findings, (tuple, list))) or any((type(f) is not Finding for f in self.findings)):
            raise ValueError('Survey evaluation requires native parent/child findings')
        checks = []
        for index, f in enumerate(self.findings):
            status = 'met' if f.status == 'applicable' else f.status
            checks.append(CheckResult(target_id, str(index) + ':' + f.field, status, 'Declared survey condition ' + f.clause))
        present = {f.field for f in self.findings}
        required = {'permitted_test_technique', 'minimum_locations', 'weld_and_both_haz_readings_recorded', 'as_welded_hardness_testing_requirement'}
        if self.minimum_locations > 1:
            required.add('equally_spaced')
        if any((f.field == 'as_welded_hardness_testing_requirement' and f.status == 'applicable' for f in self.findings)):
            required.add('design_method_and_area_met')
        if self.hardness.status == 'not_met':
            required.add('disposition')
        for name in sorted(required - present):
            checks.append(CheckResult(target_id, 'required:' + name, 'needs_evidence', 'Required parent survey condition is absent'))
        status = _piping_reference('b3112.ip10457_survey:50:15').get(self.hardness.status)
        if status is None:
            raise ValueError('Survey child has an unknown hardness status')
        checks.append(CheckResult(target_id, 'hardness_comparison', status, 'Numeric hardness comparison only; actual source authority remains external'))
        return Evaluation('IP-10.4.5.7 declared survey', (target_id,), tuple(checks))

def survey_assessment(review):
    from .provenance import SourceSnapshot
    if type(review) is not SurveyResult:
        raise ValueError('Survey assessment requires native SurveyResult')
    evaluation = review.evaluate_survey()
    pending = tuple((c.check_id for c in evaluation.unresolved_checks))
    return SourceSnapshot(dict(schema='b3112.production-hardness-survey-assessment/1', evaluation=evaluation, pending=(*pending, 'actual_survey_positions_spacing_and_readings', 'material_method_calibration_and_design_authority', 'independent_engineering_approval'), engineering_approval='not_evaluated'))

def survey_pending(result):
    from collections.abc import Mapping
    review = result.get('review') if isinstance(result, Mapping) else result
    if type(review) is not SurveyResult:
        return ()
    return tuple(survey_assessment(review)['pending'])

def review_survey(*, group: str, scale: HardnessScale, locations: tuple[Location, ...], nps: Decimal | None=None, longitudinal_length_ft: Decimal | None=None, equally_spaced: bool | None=None, portable_test_astm_met: bool | None=None, alternate_technique_specified_and_followed: bool | None=None, as_welded: bool, p1_carbon_steel_saw_or_fcaw: bool | None=None, carbon_steel_filler_with_minimum_1_6_percent_mn: bool | None=None, design_method_and_area_met: bool | None=None, engineering_limit: Decimal | None=None, engineering_limit_source: str | None=None, removed_and_replaced: bool | None=None, corrective_heat_treatment_wps_pqr_and_approval: bool | None=None) -> SurveyResult:
    """Review one selected weld or longitudinal survey interval."""
    if type(as_welded) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip10457_survey:90:25'))
    locations = _validated_locations(locations, {'equally_spaced': equally_spaced, 'portable_test_astm_met': portable_test_astm_met, 'alternate_technique_specified_and_followed': alternate_technique_specified_and_followed, 'p1_carbon_steel_saw_or_fcaw': p1_carbon_steel_saw_or_fcaw, 'carbon_steel_filler_with_minimum_1_6_percent_mn': carbon_steel_filler_with_minimum_1_6_percent_mn, 'design_method_and_area_met': design_method_and_area_met, 'removed_and_replaced': removed_and_replaced, 'corrective_heat_treatment_wps_pqr_and_approval': corrective_heat_treatment_wps_pqr_and_approval})
    if (nps is None) == (longitudinal_length_ft is None):
        raise ValueError('Provide exactly one of nps and longitudinal_length_ft')
    size = nps if nps is not None else longitudinal_length_ft
    if type(size) is not Decimal or not size.is_finite() or size <= 0:
        raise ValueError('Survey size must be a positive finite Decimal')
    if nps is None:
        intervals = Fraction(size) / 20
        minimum = -(-intervals.numerator // intervals.denominator)
        location_clause = '(b)(5)'
    else:
        minimum = 1 if nps <= 6 else 2 if nps <= 12 else 3
        location_clause = f'(b)({minimum})'
    checks = []

    def add(name, item, value):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
        checks.append(Finding(name, 'IP-10.4.5.7' + item, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 133))

    def either(*flags):
        if any((flag is not None and type(flag) is not bool for flag in flags)):
            raise ValueError('Evidence flags must be bool or None')
        return True if True in flags else None if None in flags else False
    add('permitted_test_technique', '(a)', either(portable_test_astm_met, alternate_technique_specified_and_followed))
    add('minimum_locations', location_clause, len(locations) >= minimum)
    zones_clause = '(b)(5)' if nps is None else '(b)(4)'
    if len(locations) > 1:
        add('equally_spaced', zones_clause, equally_spaced)
    ids = {location.id for location in locations}
    if len(ids) != len(locations) or any((not key.strip() for key in ids)):
        raise ValueError('Locations need unique nonempty IDs')
    readings = {}
    for location in locations:
        for zone in ('weld', 'haz_left', 'haz_right'):
            value = getattr(location, zone)
            name = f'{location.id}:{zone}'
            if value is None:
                add(name, zones_clause, None)
            else:
                readings[name] = value
    add('weld_and_both_haz_readings_recorded', zones_clause, None if not locations else len(readings) == 3 * len(locations))
    design_required = either(p1_carbon_steel_saw_or_fcaw, carbon_steel_filler_with_minimum_1_6_percent_mn) if as_welded else False
    applicability = {True: 'applicable', False: 'not_applicable', None: 'needs_evidence'}
    checks.append(Finding('as_welded_hardness_testing_requirement', 'IP-10.4.5.7(c)', applicability[design_required], 133))
    if design_required is True:
        add('design_method_and_area_met', '(c)', design_method_and_area_met)
    elif design_required is None:
        add('as_welded_design_limit_applicability', '(c)', None)
    hardness = review_production_hardness(group, scale, readings, engineering_limit=engineering_limit, engineering_limit_source=engineering_limit_source, design_limit_required=design_required is True)
    if hardness.status == 'not_met':
        add('disposition', '(d)', either(removed_and_replaced, corrective_heat_treatment_wps_pqr_and_approval))
    return SurveyResult(minimum, tuple(checks), hardness)

def _validated_locations(locations, flags):
    if not isinstance(locations, (tuple, list)):
        raise ValueError('Survey locations require an ordered sequence of native Location records')
    locations = tuple(locations)
    for name, value in flags.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    for location in locations:
        if type(location) is not Location:
            raise ValueError('Provide native survey Location records')
        if not isinstance(location.id, str) or isinstance(location.id, Enum) or (not location.id.strip()):
            raise ValueError('Survey location ID requires a nonempty native string role')
        for name in ('weld', 'haz_left', 'haz_right'):
            value = getattr(location, name)
            if value is not None and (type(value) is not Decimal or not value.is_finite() or value < 0):
                raise ValueError(f'{name} requires a finite nonnegative Decimal or None')
    return locations

def validate_context(wrapper, inputs, args, unit_basis):
    """Check an explicit length context against the native longitudinal feet field."""
    if wrapper != 'review_ip_production_hardness_survey':
        return
    if inputs.get('longitudinal_length_ft') is not None and unit_basis.get('length') not in (None, 'ft'):
        raise ValueError('Longitudinal survey length is in ft and conflicts with the evaluation length basis')

def validate_stored_case(case):
    """Recompute the full survey, all parent findings and the hardness child."""
    if case.get('wrapper') != 'review_ip_production_hardness_survey':
        return
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or args or case.get('provider_bindings') or (case.get('clause_id') != 'IP-10.4.5.7') or (not isinstance(payload, Mapping)) or (type(payload.get('review')) is not SurveyResult):
        raise ValueError('Stored survey requires native input/source/result roles')
    values = dict(inputs)
    try:
        signature(review_survey).bind(**values)
    except TypeError as exc:
        raise ValueError('Stored survey inputs do not match the callable') from exc
    expected = review_survey(**values)
    codec = native_codec()
    if codec.dumps(payload['review']) != codec.dumps(expected) or codec.dumps(payload.get('findings')) != codec.dumps(expected.findings):
        raise ValueError('Stored survey parent/child fields contradict declared inputs')
    if 'survey_assessment' in payload and codec.dumps(payload['survey_assessment']) != codec.dumps(survey_assessment(expected)):
        raise ValueError('Stored survey assessment contradicts parent/child conditions')
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping):
        raise ValueError('Stored survey lacks applicable sources')
    for clause, page in _piping_reference('b3112.ip10457_survey:208:23'):
        lines = sources.get(clause)
        if not isinstance(lines, (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == page) for line in lines)):
            raise ValueError('Stored survey lacks an applicable source page')
