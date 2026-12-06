"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, field
from fractions import Fraction
from enum import Enum
from collections.abc import Mapping
from .pipeline_scope_basis import PipelineScopeBasis
from .provenance import SourceSnapshot
from .evaluation import Evaluation
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class PipelineScopeInput:
    """Assess one pipeline system or work package, using the stated source units."""
    hydrogen_transmission_distribution_or_service_line: bool | None = None
    production_facility_to_final_use_service: bool | None = None
    bpvc_pressure_vessel_design_or_manufacture: bool | None = None
    minimum_temperature_f: Fraction | None = None
    maximum_temperature_f: Fraction | None = None
    maximum_gage_pressure_psig: Fraction | None = None
    maximum_moisture_ppm: Fraction | None = None
    minimum_hydrogen_volume_percent: Fraction | None = None
    basis: PipelineScopeBasis | None = None

    def __post_init__(self):
        for name in ('hydrogen_transmission_distribution_or_service_line', 'production_facility_to_final_use_service', 'bpvc_pressure_vessel_design_or_manufacture'):
            if getattr(self, name) is not None and type(getattr(self, name)) is not bool:
                raise ValueError('Scope evidence must be bool or None')
        for name in _piping_reference('b3112.pl1_scope:33:20'):
            bounds = _piping_reference('b3112.pl1_scope:34:19') if name == 'maximum_moisture_ppm' else _piping_reference('b3112.pl1_scope:34:70') if name == 'minimum_hydrogen_volume_percent' else (Fraction(-_piping_reference_rc3('rc3:b3112.pl1_scope:36:201'), _piping_reference_rc3('rc3:b3112.pl1_scope:36:207')), None) if name in ('minimum_temperature_f', 'maximum_temperature_f') else (None, None)
            object.__setattr__(self, name, _measurement(getattr(self, name), name, *bounds))
        if self.minimum_temperature_f is not None and self.maximum_temperature_f is not None and (self.minimum_temperature_f > self.maximum_temperature_f):
            raise ValueError('minimum temperature exceeds maximum temperature')
        if self.basis is not None:
            if not isinstance(self.basis, PipelineScopeBasis):
                raise ValueError('basis must be PipelineScopeBasis')
            if any((getattr(self, name) is not None for name in _piping_reference('b3112.pl1_scope:39:62'))):
                raise ValueError('Use declared condition records or legacy aggregate extrema, not both')

@owned_record
@dataclass(frozen=True)
class PipelineScopeReview:
    applicable: bool | None
    findings: tuple[Finding, ...]
    basis: PipelineScopeBasis | None = None
    condition_reviews: Mapping = field(default_factory=dict)
    scope_coverage: Evaluation | None = None
    lifecycle_coverage: Evaluation | None = None
    assessment_mode: str = 'legacy_numeric_input'
    dewpoint_conversion_performed: bool = False
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        if self.applicable is not None and type(self.applicable) is not bool:
            raise ValueError('Scope applicability must be bool or None')
        if type(self.assessment_mode) is not str or self.assessment_mode not in ('legacy_numeric_input', 'declared_system_conditions') or self.dewpoint_conversion_performed is not False or (type(self.engineering_approval) is not str) or (self.engineering_approval != 'not_evaluated'):
            raise ValueError('Scope review cannot infer dewpoint conversion or engineering approval')
        object.__setattr__(self, 'findings', tuple(self.findings))
        object.__setattr__(self, 'condition_reviews', SourceSnapshot(self.condition_reviews))

def _measurement(value, field, minimum=None, maximum=None):
    if value is None:
        return None
    if isinstance(value, (bool, str, float, Enum)):
        raise ValueError(f'{field} requires an exact numeric value')
    try:
        result = Fraction(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f'{field} requires a finite numeric value') from error
    if minimum is not None and result < minimum or (maximum is not None and result > maximum):
        raise ValueError(f'{field} is outside its valid range')
    return result

def review_pipeline_scope(scope: PipelineScopeInput) -> PipelineScopeReview:
    """A confirmed exclusion determines scope even when other evidence is missing."""
    if not isinstance(scope, PipelineScopeInput):
        raise ValueError('scope must be PipelineScopeInput')
    if scope.basis is not None:
        from .pipeline_scope_basis import assess_basis
        return assess_basis(scope)
    lower = _measurement(scope.minimum_temperature_f, _piping_reference_rc3('rc3:b3112.pl1_scope:83:54'))
    upper = _measurement(scope.maximum_temperature_f, _piping_reference_rc3('rc3:b3112.pl1_scope:84:54'))
    if lower is not None and upper is not None and (lower > upper):
        raise ValueError('minimum temperature exceeds maximum temperature')
    temperature_ok = None
    if lower is not None and lower < -80 or (upper is not None and upper > 450):
        temperature_ok = False
    elif lower is not None and upper is not None:
        temperature_ok = True
    pressure = _measurement(scope.maximum_gage_pressure_psig, 'maximum gauge pressure')
    moisture = _measurement(scope.maximum_moisture_ppm, 'maximum moisture', 0, 1000000)
    hydrogen = _measurement(scope.minimum_hydrogen_volume_percent, 'minimum hydrogen', 0, 100)
    vessel = scope.bpvc_pressure_vessel_design_or_manufacture
    line = scope.hydrogen_transmission_distribution_or_service_line
    transport = scope.production_facility_to_final_use_service
    if any((value is not None and type(value) is not bool for value in (vessel, line, transport))):
        raise ValueError('Scope evidence must be bool or None')
    checks = (('hydrogen_transmission_distribution_or_service_line', 'PL-1.1', line), ('production_facility_to_final_use_service', 'PL-1.1', transport), ('outside_bpvc_vessel_design_or_manufacture_exclusion', 'PL-1.3(a)', None if vessel is None else not vessel), ('temperature_within_part_pl_range', 'PL-1.3(b)', temperature_ok), ('pressure_within_part_pl_limit', 'PL-1.3(c)', None if pressure is None else pressure <= _piping_reference_rc3('rc3:b3112.pl1_scope:105:97')), ('moisture_within_part_pl_limit', 'PL-1.3(d)', None if moisture is None else moisture <= _piping_reference_rc3('rc3:b3112.pl1_scope:106:97')), ('hydrogen_at_or_above_part_pl_minimum', 'PL-1.3(e)', None if hydrogen is None else hydrogen >= _piping_reference_rc3('rc3:b3112.pl1_scope:107:104')))
    findings = tuple((Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 137) for field, clause, value in checks))
    values = tuple((value for _, _, value in checks))
    applicable = False if False in values else None if None in values else True
    return PipelineScopeReview(applicable, findings)
