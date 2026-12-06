"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
FILLER_STANDARDS = frozenset({'AWS A5.4', 'AWS A5.9', 'AWS A5.11', 'AWS A5.14', 'AWS A5.22'})
CARBON_LIMIT = Decimal(_piping_reference_rc3('rc3:b3112.gr21_weld_impact:11:23'))

@owned_record
@dataclass(frozen=True)
class WeldImpactReview:
    status: str
    clause_id: str
    minimum_temperature: Decimal | None
    temperature_unit: str
    pdf_page: int = _piping_reference_rc3('rc3:b3112.gr21_weld_impact:21:20')

def review_austenitic_weld_impact(*, filler_used: bool, austenitic: bool | None, carbon_percent: Decimal | None, design_minimum: Decimal, temperature_unit: str, filler_standard: str | None=None) -> WeldImpactReview:
    """See the public API and extraction documentation."""
    if type(filler_used) is not bool or (austenitic is not None and type(austenitic) is not bool):
        raise ValueError('filler_used must be bool and austenitic must be bool or None')
    if type(temperature_unit) is not str or temperature_unit not in {'C', 'F'}:
        raise ValueError('Use C or F')
    if not isinstance(design_minimum, Decimal) or not design_minimum.is_finite():
        raise ValueError('design_minimum must be a finite Decimal')
    if carbon_percent is not None and (not isinstance(carbon_percent, Decimal) or not carbon_percent.is_finite() or (not 0 <= carbon_percent <= 100)):
        raise ValueError('carbon_percent must be a finite Decimal from 0 to 100 or None')
    if filler_standard is not None and (type(filler_standard) is not str or not filler_standard.strip()):
        raise ValueError('filler_standard must be a nonempty AWS designation or None')
    if not filler_used and filler_standard is not None:
        raise ValueError('filler_standard requires filler_used=True')
    clause = 'GR-2.1.2(b)(6)' + ('(-b)' if filler_used else '(-a)')
    if austenitic is False:
        return WeldImpactReview('outside_material_scope', clause, None, temperature_unit)
    if austenitic is None or carbon_percent is None or (filler_used and filler_standard is None):
        return WeldImpactReview('evidence_required', clause, None, temperature_unit)
    high_carbon = carbon_percent > CARBON_LIMIT
    if filler_used:
        clause += '(-2)' if high_carbon else '(-1)'
        if ' '.join(filler_standard.upper().split()) not in FILLER_STANDARDS:
            return WeldImpactReview('exemption_conditions_not_met', clause, None, temperature_unit)
    elif high_carbon:
        return WeldImpactReview('exemption_conditions_not_met', clause, None, temperature_unit)
    celsius, fahrenheit = _piping_reference('b3112.gr21_weld_impact:61:26') if high_carbon else _piping_reference('b3112.gr21_weld_impact:61:57')
    threshold = Decimal(celsius if temperature_unit == 'C' else fahrenheit)
    status = 'exemption_conditions_met' if design_minimum >= threshold else 'exemption_conditions_not_met'
    return WeldImpactReview(status, clause, threshold, temperature_unit)

def validate_weld_impact_stored_result(case):
    """Replay all native fields and the rule/scope source projection from original inputs."""
    if case.get('wrapper') != 'review_austenitic_weld_impact':
        return
    from collections.abc import Mapping
    from inspect import signature
    from .material_profile import PROFILE
    from .material_runtime import MaterialAssessment, MaterialNativeCall, call_frame
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    if not isinstance(payload, Mapping) or not isinstance(payload.get('material_assessment'), MaterialAssessment):
        raise ValueError('Stored weld-impact review requires native material assessment')
    arguments = call_frame(case['wrapper'], case['args'], case['inputs'])[0]
    bound = signature(review_austenitic_weld_impact).bind(**dict(arguments['inputs']))
    bound.apply_defaults()
    calls = payload.get('native_calls')
    if not isinstance(calls, tuple) or len(calls) != 1 or type(calls[0]) is not MaterialNativeCall or (calls[0].name != 'review_austenitic_weld_impact') or (sha(calls[0].arguments) != sha(bound.arguments)):
        raise ValueError('Stored weld-impact native inventory or inputs differ from original invocation')
    if payload.get('completed_subreviews') != ():
        raise ValueError('Weld-impact review cannot contain unrelated subreviews')
    expected = review_austenitic_weld_impact(**bound.arguments)
    if sha(calls[0].result) != sha(expected) or sha(payload.get('review')) != sha(expected):
        raise ValueError('Stored weld-impact fields contradict original inputs')
    rules = [row for row in PROFILE['datasets']['gr_weld_impact_rules'] if row['clause_id'] == expected.clause_id or row['clause_id'].startswith(expected.clause_id + '(')]
    if sha(payload.get('rule_evidence')) != sha(rules):
        raise ValueError('Stored weld-impact structured source selection differs')
    heading = payload.get('exemption_scope_source_lines')
    text = _piping_reference('b3112.gr21_weld_impact:96:11')
    if not isinstance(heading, (list, tuple)) or len(heading) != 3 or any((not isinstance(line, Mapping) for line in heading)) or (tuple((line.get('search_text') for line in heading)) != text) or any((sha(line) not in PROFILE['clause_line_sha256']['GR-2.1.2'] for line in heading)):
        raise ValueError('Stored weld-impact exemption scope heading differs from positioned source')
