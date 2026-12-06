"""IP-3.2.2 external-pressure design inputs for a BPVC calculation engine."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from typing import Protocol
from fractions import Fraction
from .exact import decimal_exact
from .ip32_coefficient import TemperatureUnit

@owned_record
@dataclass(frozen=True)
class ExternalPressureInput:
    """Use consistent length units and consistent pressure/stress units."""
    external_design_pressure: Decimal
    outside_diameter: Decimal
    trial_wall_t: Decimal
    centerline_length_between_stiffened_sections: Decimal
    design_temperature: Decimal
    temperature_unit: TemperatureUnit
    material_id: str
    bpvc_edition: str
    ix1a_allowable_stress: Decimal | None = None
    bpvc_y1_yield_strength: Decimal | None = None

@owned_record
@dataclass(frozen=True)
class BpvcRequest:
    design: ExternalPressureInput
    pa2_stress_override: Decimal | None
    wall_and_stiffening_rules: str = _piping_reference_rc3('rc3:b3112.ip32_external_pressure:38:37')
    stiffened_section_rule: str = 'UG-29'
    pa2_stress_candidates: tuple[tuple[str, Decimal], ...] = ()

@owned_record
@dataclass(frozen=True)
class BpvcResult:
    allowable_external_pressure: Decimal
    stiffening_meets: bool

class BpvcEngine(Protocol):

    def evaluate(self, request: BpvcRequest) -> BpvcResult:
        ...

@owned_record
@dataclass(frozen=True)
class ExternalPressureReview:
    status: str
    request: BpvcRequest | None
    missing: tuple[str, ...] = ()
    result: BpvcResult | None = None
    clause: str = 'IP-3.2.2'
    pdf_pages: tuple[int, int] = _piping_reference('b3112.ip32_external_pressure:60:33')

def _prepare_external_pressure_request(design):
    """Validate native input and derive only the prescribed request fields."""
    if type(design) is not ExternalPressureInput:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_external_pressure:68:25'))
    for field in _piping_reference('b3112.ip32_external_pressure:67:17'):
        value = getattr(design, field)
        if value is None and field in ('ix1a_allowable_stress', 'bpvc_y1_yield_strength'):
            continue
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError(f'{field} must be a finite Decimal')
        if field != 'design_temperature' and value <= 0 and (field != 'external_design_pressure' or value < 0):
            raise ValueError(f'Invalid magnitude for {field}')
    unit = coerce_enum(TemperatureUnit, design.temperature_unit, field='temperature_unit')
    absolute_zero = Fraction(-_piping_reference_rc3('rc3:b3112.ip32_external_pressure:80:30'), _piping_reference_rc3('rc3:b3112.ip32_external_pressure:80:37')) if unit is TemperatureUnit.CELSIUS else Fraction(-_piping_reference_rc3('rc3:b3112.ip32_external_pressure:80:92'), _piping_reference_rc3('rc3:b3112.ip32_external_pressure:80:99'))
    if Fraction(design.design_temperature) < absolute_zero:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_external_pressure:82:25'))
    for name in ('material_id', 'bpvc_edition'):
        value = getattr(design, name)
        if type(value) is not str or not value.strip():
            raise ValueError(f'{name} must be a nonempty native string')
    override = None
    stress_candidates = ()
    with localcontext(Context(prec=34)):
        if Fraction(design.outside_diameter) < 10 * Fraction(design.trial_wall_t):
            missing = tuple((field for field in ('ix1a_allowable_stress', 'bpvc_y1_yield_strength') if getattr(design, field) is None))
            if missing:
                return (None, missing)
            stress_candidates = (('IX-1A', decimal_exact(Fraction(_piping_reference_rc3('rc3:b3112.ip32_external_pressure:96:49'), _piping_reference_rc3('rc3:b3112.ip32_external_pressure:96:51')) * Fraction(design.ix1a_allowable_stress))), ('BPVC II-D Y-1', decimal_exact(Fraction(_piping_reference_rc3('rc3:b3112.ip32_external_pressure:97:57'), _piping_reference_rc3('rc3:b3112.ip32_external_pressure:97:59')) * Fraction(design.bpvc_y1_yield_strength))))
            override = min((value for _, value in stress_candidates))
    return (BpvcRequest(design, override, pa2_stress_candidates=stress_candidates), ())

def _validate_bpvc_request(request):
    """See the public API and extraction documentation."""
    if type(request) is not BpvcRequest:
        raise ValueError('request must be native BpvcRequest')
    expected, missing = _prepare_external_pressure_request(request.design)
    if missing:
        raise ValueError('BPVC request lacks required material data: ' + ', '.join(missing))
    if request.wall_and_stiffening_rules != expected.wall_and_stiffening_rules or request.stiffened_section_rule != expected.stiffened_section_rule:
        raise ValueError('BPVC request wall/stiffening rules differ from IP-3.2.2')
    override = request.pa2_stress_override
    if override is not None and (not isinstance(override, Decimal) or not override.is_finite() or override <= 0):
        raise ValueError('BPVC stress override must be a finite positive Decimal or None')
    if override != expected.pa2_stress_override:
        raise ValueError('BPVC stress override differs from the exact required candidates')
    candidates = request.pa2_stress_candidates
    if not isinstance(candidates, (tuple, list)):
        raise ValueError('BPVC stress candidates require an explicit sequence')
    rows = []
    for pair in candidates:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2 or type(pair[0]) is not str or (not isinstance(pair[1], Decimal)) or (not pair[1].is_finite()) or (pair[1] <= 0):
            raise ValueError('BPVC stress candidates require source labels and positive Decimals')
        rows.append(tuple(pair))
    if tuple(rows) != expected.pa2_stress_candidates:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_external_pressure:134:25'))

def review_external_pressure(design: ExternalPressureInput, engine: BpvcEngine | None=None) -> ExternalPressureReview:
    request, missing = _prepare_external_pressure_request(design)
    if engine is not None and (not callable(getattr(engine, 'evaluate', None))):
        raise ValueError('engine must implement callable evaluate(request)')
    if missing:
        return ExternalPressureReview('needs_material_data', None, missing)
    if engine is None:
        return ExternalPressureReview('external_calculation_required', request)
    result = engine.evaluate(request)
    if type(result) is not BpvcResult:
        raise ValueError('BPVC engine must return native BpvcResult')
    pressure = result.allowable_external_pressure
    if not isinstance(pressure, Decimal) or not pressure.is_finite() or pressure < 0:
        raise ValueError('BPVC allowable pressure must be a finite nonnegative Decimal')
    if type(result.stiffening_meets) is not bool:
        raise ValueError('BPVC stiffening result must be bool')
    meets = pressure >= design.external_design_pressure and result.stiffening_meets
    return ExternalPressureReview('trial_meets' if meets else 'trial_below', request, result=result)

def validate_stored_case(case, release=None, project_id=None):
    """Recheck declared input/request/result consistency without invoking an engine.

    Recorded provider results remain unqualified evidence; this only prevents a
    changed local review or input from contradicting that recorded calculation.
    """
    wrappers = {'review_ip_external_pressure', 'review_ip_curved_external_pressure'}
    if case.get('wrapper') not in wrappers:
        return
    from collections.abc import Mapping
    from dataclasses import replace
    from .codec import native_codec
    from .providers import ProviderRef, validate_stored_binding, _validate_result
    from .ip33_elbow import CurvedExternalPressureReview
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 1 or (not isinstance(payload, Mapping)) or set(inputs) - {'design', 'engine', 'ix1a_lookup', 'pressure_unit'} or (args and 'design' in inputs):
        raise ValueError('External-pressure stored case has invalid inputs/result')
    design = args[0] if args else inputs.get('design')
    preliminary, missing = _prepare_external_pressure_request(design)
    lookup = inputs.get('ix1a_lookup')
    stress = payload.get('ix1a_stress_review')
    if lookup is not None:
        if inputs.get('pressure_unit') != 'psi' or design.ix1a_allowable_stress is not None:
            raise ValueError('Stored IX-1A lookup conflicts with its input unit/stress')
        if 'ix1a_allowable_stress' in missing:
            if not isinstance(stress, Mapping) or 'allowable_stress_psi' not in stress:
                raise ValueError('Stored external-pressure lookup lacks its stress result')
            design = replace(design, ix1a_allowable_stress=stress['allowable_stress_psi'])
        elif stress is not None:
            raise ValueError('Stored external-pressure case has an unused stress lookup result')
    elif stress is not None:
        raise ValueError('Stored external-pressure stress result has no lookup request')
    request, missing = _prepare_external_pressure_request(design)
    provider = inputs.get('engine')
    calls = []
    if provider is not None:
        bindings = case.get('provider_bindings')
        if type(provider) is not ProviderRef or not isinstance(bindings, Mapping) or set(bindings) != {'engine'}:
            raise ValueError('Stored external-pressure result requires its provider binding')
        binding = bindings['engine']
        validate_stored_binding(binding, provider, case['wrapper'])
        calls = binding['calls']
    elif case.get('provider_bindings'):
        raise ValueError('Stored external-pressure case has no provider reference')
    codec = native_codec()
    if missing:
        if calls:
            raise ValueError('Stored external-pressure engine ran without required material data')
        expected = ExternalPressureReview('needs_material_data', None, missing)
    elif provider is None:
        expected = ExternalPressureReview('external_calculation_required', request)
    else:
        if len(calls) != 1 or codec.dumps(calls[0]['request']) != codec.dumps(request):
            raise ValueError('Stored external-pressure input and engine request differ')
        result = calls[0]['result']
        _validate_result('bpvc_external_pressure', result)
        meets = result.allowable_external_pressure >= design.external_design_pressure and result.stiffening_meets
        expected = ExternalPressureReview('trial_meets' if meets else 'trial_below', request, result=result)
    if case['wrapper'] == 'review_ip_curved_external_pressure':
        expected = CurvedExternalPressureReview(expected)
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored external-pressure review contradicts its inputs/provider result')
    if 'external_pressure_evidence' in payload:
        from .branch_binding import capture_external_pressure
        packet = payload['external_pressure_evidence']
        bare = dict(wrapper=case['wrapper'], inputs=inputs, args=args, result={k: v for k, v in payload.items() if k != 'external_pressure_evidence'}, **{'provider_bindings': case['provider_bindings']} if case.get('provider_bindings') else {})
        if not isinstance(packet, Mapping):
            raise ValueError('Invalid external-pressure capture')
        if project_id is not None and packet.get('project_id') != project_id:
            raise ValueError('External pressure capture belongs to another project')
        regenerated = capture_external_pressure(bare, project_id=packet.get('project_id'), release=release)
        if codec.dumps(packet) != codec.dumps(regenerated):
            raise ValueError('Stored external-pressure capture contradicts the original call')
