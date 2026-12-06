"""IP-9.13 alignment and flanged assembly checks."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from .ip34_design_evidence import Finding

def review_assembly_basis(*, ip6_requirements_applied=None, ip913_requirements_applied=None):
    """See the public API and extraction documentation."""
    return (_check('ip6_requirements_applied', 'IP-9.13', ip6_requirements_applied), _check('ip913_requirements_applied', 'IP-9.13', ip913_requirements_applied))

@owned_record
@dataclass(frozen=True)
class FlangeAssembly:
    length_unit: str
    face_deviation: Decimal | None = None
    measurement_span: Decimal | None = None
    bolt_hole_offset: Decimal | None = None
    gasket_count: int | None = None
    max_unengaged_threads: Decimal | None = None
    seating_surface_ready: bool | None = None
    gasket_uniformly_loaded: bool | None = None
    facing_suitable: bool | None = None
    widely_different_mechanical_properties: bool | None = None
    special_assembly_care_used: bool | None = None
    predetermined_torque_used: bool | None = None
    ip53_requirements_met: bool | None = None
    pcc1_used_as_assembly_guide: bool | None = None

def _check(name, clause, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{name} must be bool or None')
    return Finding(name, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 126)

def review_flange_assembly(evidence: FlangeAssembly) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    _validate_evidence(evidence)
    if evidence.length_unit not in ('mm', 'in'):
        raise ValueError('length_unit must be mm or in')
    for name in ('face_deviation', 'measurement_span', 'bolt_hole_offset', 'max_unengaged_threads'):
        value = getattr(evidence, name)
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (name == 'measurement_span' and value == 0)):
            raise ValueError(f'Invalid {name}')
    count = evidence.gasket_count
    if count is not None and (type(count) is not int or count < 0):
        raise ValueError('gasket_count must be a nonnegative integer')
    mm = evidence.length_unit == 'mm'
    deviation, span = (evidence.face_deviation, evidence.measurement_span)
    aligned = None if deviation is None or span is None else Fraction(deviation) * (200 if mm else 192) <= Fraction(span)
    offset, threads = (evidence.bolt_hole_offset, evidence.max_unengaged_threads)
    results = [_check('face_alignment', 'IP-9.13.1(c)', aligned), _check('bolt_hole_alignment', 'IP-9.13.1(c)', None if offset is None else offset <= Decimal(_piping_reference_rc3('rc3:b3112.ip913_assembly:71:33') if mm else _piping_reference_rc3('rc3:b3112.ip913_assembly:71:48'))), _check('seating_surface_ready', 'IP-9.13.2(a)', evidence.seating_surface_ready), _check('gasket_uniformly_loaded', 'IP-9.13.2(b)(1)', evidence.gasket_uniformly_loaded), _check('bolt_engagement', 'IP-9.13.2(c)', None if threads is None else threads <= _piping_reference_rc3('rc3:b3112.ip913_assembly:74:90')), _check('gasket_count', 'IP-9.13.2(d)', None if count is None else count <= _piping_reference_rc3('rc3:b3112.ip913_assembly:75:83')), _check('facing_suitable', 'IP-9.13.2(e)', evidence.facing_suitable)]
    if threads is not None and 0 < threads <= 1:
        results.append(Finding('bolts_preferably_extend_through_nuts', 'IP-9.13.2(c)', 'recommendation', 126))
    if evidence.widely_different_mechanical_properties is True:
        results.append(_check('special_assembly_care_used', 'IP-9.13.2(b)(2)', evidence.special_assembly_care_used))
        if evidence.predetermined_torque_used is not True:
            results.append(Finding('predetermined_torque', 'IP-9.13.2(b)(2)', 'recommendation', 126))
    elif evidence.widely_different_mechanical_properties is not False:
        results.append(_check('widely_different_mechanical_properties', 'IP-9.13.2(b)(2)', evidence.widely_different_mechanical_properties))
    results.append(_check('ip53_requirements_met', 'IP-9.13.2', evidence.ip53_requirements_met))
    if evidence.pcc1_used_as_assembly_guide is not None:
        if type(evidence.pcc1_used_as_assembly_guide) is not bool:
            raise ValueError('pcc1_used_as_assembly_guide must be bool or None')
        status = 'permitted' if evidence.pcc1_used_as_assembly_guide else 'not_applicable'
        results.append(Finding('pcc1_assembly_guidance', 'IP-9.13.2(b)(3)', status, 126))
    return tuple(results)

def _validate_evidence(evidence):
    if type(evidence) is not FlangeAssembly:
        raise ValueError('Provide a native FlangeAssembly')
    if type(evidence.length_unit) is not str or evidence.length_unit not in ('mm', 'in'):
        raise ValueError('Flange assembly length_unit requires native mm or in')
    for name in ('face_deviation', 'measurement_span', 'bolt_hole_offset', 'max_unengaged_threads'):
        value = getattr(evidence, name)
        if value is not None and type(value) is not Decimal:
            raise ValueError(f'{name} requires Decimal or None')
    for name in _piping_reference('b3112.ip913_assembly:103:16'):
        value = getattr(evidence, name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')

def validate_context(wrapper, inputs, args, unit_system, unit_basis):
    """Bind explicit native assembly lengths after request references are resolved."""
    if wrapper != 'review_ip_flange_assembly':
        return
    evidence = args[0] if args else inputs.get('evidence')
    _validate_evidence(evidence)
    expected = 'mm' if unit_system == 'SI' else 'in'
    if evidence.length_unit != expected or unit_basis.get('length') not in (None, evidence.length_unit):
        raise ValueError('Flange assembly length unit conflicts with evaluation unit context')

def validate_stored_case(case):
    """Recompute local assembly findings without granting engineering approval."""
    if case.get('wrapper') != 'review_ip_flange_assembly':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 1 or (args and 'evidence' in inputs) or set(inputs) - {'evidence'} or case.get('provider_bindings') or (case.get('clause_id') not in {'IP-9.13.1', 'IP-9.13.2'}) or (not isinstance(payload, Mapping)):
        raise ValueError('Stored flange assembly input/source/result shape is invalid')
    evidence = args[0] if args else inputs.get('evidence')
    expected = review_flange_assembly(evidence)
    if native_codec().dumps(payload.get('findings')) != native_codec().dumps(expected):
        raise ValueError('Stored flange assembly findings contradict declared inputs')
    sources = payload.get('source_lines')
    needed = {f.clause.split('(')[0] for f in expected}
    if not isinstance(sources, Mapping) or any((not sources.get(k) for k in needed)) or (not isinstance(payload.get('rule_evidence'), (tuple, list))):
        raise ValueError('Stored flange assembly result lacks applicable source evidence')

def review_alignment(*, detrimental_strain_avoided: bool | None=None, cold_spring: bool, supports_examined: bool | None=None, gap_checked_and_corrected: bool | None=None, plastic_deformation_heating_avoided: bool | None=None) -> tuple[Finding, ...]:
    if type(cold_spring) is not bool:
        raise ValueError('cold_spring must be bool')
    results = [_check('detrimental_strain_avoided', 'IP-9.13.1(a)', detrimental_strain_avoided)]
    if cold_spring:
        results.extend((_check(name, 'IP-9.13.1(b)', value) for name, value in (('supports_examined', supports_examined), ('gap_checked_and_corrected', gap_checked_and_corrected), ('plastic_deformation_heating_avoided', plastic_deformation_heating_avoided))))
    return tuple(results)
