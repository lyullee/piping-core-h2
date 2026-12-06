"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Protocol
from collections.abc import Mapping
from .pl231_reinforcement import _dimension
from .provenance import SourceSnapshot, ProvenanceIdentity
from .maop_basis import MaopContext, source_release, release_values, validate_context_source

class LocationChangeSource(Protocol):

    def pl361_location_changes(self, option=None) -> list[dict]:
        ...

@owned_record
@dataclass(frozen=True)
class LocationChangeLimit(ProvenanceIdentity):
    option: str
    current_class: int
    pressure_basis: str
    test_multiplier: Fraction | None
    stress_fraction: Fraction
    allowable_hoop_stress: Fraction
    pressure_basis_limit: Fraction | None
    stress_based_pressure_limit: Fraction | None
    table_maop_limit: Fraction | None
    table_label: str
    pdf_page: int
    table_evidence: dict | None = field(default=None, compare=False, repr=False)
    context: MaopContext | None = None
    associated_test_id: str | None = None
    calculation_inputs: Mapping = field(default_factory=dict)
    source_release: Mapping = field(default_factory=dict)
    calculation_version: str = 'b3112.location_change/2'

    def __post_init__(self):
        if any((type(getattr(self, name)) is not str for name in ('option', 'pressure_basis', 'table_label', 'calculation_version'))):
            raise ValueError('Location-change identity tokens must be native text')
        if self.option not in ('A', 'B') or type(self.current_class) is not int or self.current_class not in _piping_reference('b3112.pl361_location_changes:41:108'):
            raise ValueError('Invalid location-change option/class')
        if self.pressure_basis not in ('previous_maop', 'test_pressure') or self.table_label != 'PL-3.6.1-1' or type(self.pdf_page) is not int or (self.pdf_page < _piping_reference_rc3('rc3:b3112.pl361_location_changes:44:157')):
            raise ValueError('Invalid location-change table identity/basis')
        if self.calculation_version != 'b3112.location_change/2':
            raise ValueError('Unsupported location-change calculation version')
        for name in ('stress_fraction', 'allowable_hoop_stress'):
            object.__setattr__(self, name, _dimension(getattr(self, name), name))
        if self.stress_fraction > 1:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl361_location_changes:48:51'))
        for name in ('test_multiplier', 'pressure_basis_limit', 'stress_based_pressure_limit', 'table_maop_limit'):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _dimension(value, name))
        expected = None if self.pressure_basis_limit is None or self.stress_based_pressure_limit is None else min(self.pressure_basis_limit, self.stress_based_pressure_limit)
        if self.table_maop_limit != expected:
            raise ValueError('Location-change MAOP must equal the governing table minimum')
        if (self.pressure_basis == 'previous_maop') != (self.test_multiplier is None):
            raise ValueError('Test multiplier conflicts with table pressure basis')
        if self.context is not None and (not isinstance(self.context, MaopContext)):
            raise ValueError('context must be MaopContext')
        if self.associated_test_id is not None and (type(self.associated_test_id) is not str or not self.associated_test_id.strip()):
            raise ValueError('Invalid associated pressure test ID')
        object.__setattr__(self, 'source_release', SourceSnapshot(release_values(self.source_release) if self.source_release else {}))
        object.__setattr__(self, 'calculation_inputs', SourceSnapshot(self.calculation_inputs))
        if self.table_evidence is not None:
            object.__setattr__(self, 'table_evidence', SourceSnapshot(self.table_evidence))
        if self.context is not None:
            if dict(self.source_release) != dict(self.context.source_release) or not self.associated_test_id or (not self.calculation_inputs) or (self.table_evidence is None):
                raise ValueError('Scoped table limit requires source, calculation inputs and associated test identity')
        if self.calculation_inputs:
            data = self.calculation_inputs
            row = self.table_evidence
            if row is None:
                raise ValueError('Calculated table limit requires its owned source row')
            if type(data['option']) is not str or data['option'] not in ('A', 'B'):
                raise ValueError('Invalid recorded location-change option')
            if data['original_division'] is not None and (type(data['original_division']) is not int or data['original_division'] != 2 or data['original_class'] != 1):
                raise ValueError('Invalid recorded original division')
            for name in ('previous_maop', 'test_pressure', 'hoop_stress_per_unit_pressure'):
                if data[name] is not None:
                    _dimension(data[name], name)
            if any((type(data[name]) is not int or data[name] < 0 for name in ('original_buildings', 'current_buildings'))) or type(data['original_class']) is not int or data['original_class'] not in _piping_reference('b3112.pl361_location_changes:68:96') or (type(data['multistory_prevalent']) is not bool) or (data['designed_to_b3112'] is not None and type(data['designed_to_b3112']) is not bool):
                raise ValueError('Invalid recorded location-change input types')

            def in_range(count, lower, upper):
                return (lower is None or lower <= count) and (upper is None or count <= upper)
            if data['option'] != row['option'] or data['original_class'] != row['original_class'] or (row['original_division'] is not None and row['original_division'] != data['original_division']) or (data['multistory_prevalent'] != row['multistory_prevalent']) or (not in_range(data['original_buildings'], row['original_min'], row['original_max'])) or (not in_range(data['current_buildings'], row['current_min'], row['current_max'])):
                raise ValueError('Location-change transition trace conflicts with selected source row')
            if any((row[key] != getattr(self, key) for key in ('option', 'current_class', 'pressure_basis', 'table_label', 'pdf_page'))):
                raise ValueError('Location-change source row identity conflicts')
            fraction = Fraction(row['sm_percent'], _piping_reference_rc3('rc3:b3112.pl361_location_changes:80:48'))
            mf = _dimension(data['material_performance_factor'], _piping_reference_rc3('rc3:b3112.pl361_location_changes:80:103'))
            if mf > 1 or fraction != self.stress_fraction or self.allowable_hoop_stress != fraction * _dimension(data['smys'], 'SMYS') * mf:
                raise ValueError('Location-change stress trace conflicts with source/inputs')
            multiplier = None if row['test_multiplier'] is None else Fraction(row['test_multiplier'])
            if multiplier != self.test_multiplier:
                raise ValueError('Location-change multiplier conflicts with source')
            basis = data['previous_maop'] if multiplier is None else data['test_pressure']
            basis = None if basis is None else _dimension(basis, 'pressure basis') * (1 if multiplier is None else multiplier)
            stress = None if data['hoop_stress_per_unit_pressure'] is None else self.allowable_hoop_stress / _dimension(data['hoop_stress_per_unit_pressure'], _piping_reference_rc3('rc3:b3112.pl361_location_changes:86:154'))
            if basis != self.pressure_basis_limit or stress != self.stress_based_pressure_limit:
                raise ValueError('Location-change pressure trace conflicts with recorded inputs')

def calculate_location_change_limit(source: LocationChangeSource, *, option: str | None=None, original_class: int, original_buildings: int, current_buildings: int, multistory_prevalent: bool, smys, material_performance_factor, original_division: int | None=None, previous_maop=None, test_pressure=None, hoop_stress_per_unit_pressure=None, designed_to_b3112: bool | None=None, context: MaopContext | None=None, associated_test_id: str | None=None) -> LocationChangeLimit | None:
    """See the public API and extraction documentation."""
    if context is not None:
        validate_context_source(context, source)
    if associated_test_id is not None and (type(associated_test_id) is not str or not associated_test_id.strip()):
        raise ValueError('Invalid associated pressure test ID')
    if context is not None and associated_test_id is None:
        raise ValueError('Scoped table calculation requires an associated test ID')
    if designed_to_b3112 is not None and type(designed_to_b3112) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl361_location_changes:108:25'))
    if option is not None and type(option) is not str:
        raise ValueError('option must be native text')
    if designed_to_b3112 is False:
        if option not in (None, 'A'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl361_location_changes:113:29'))
        option = 'A'
    if option not in ('A', 'B'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl361_location_changes:116:25'))
    if type(original_class) is not int or original_class not in _piping_reference('b3112.pl361_location_changes:115:64'):
        raise ValueError('original_class must be 1 through 4')
    if original_division is not None and (type(original_division) is not int or original_division != 2 or original_class != 1):
        raise ValueError('Only Class 1 Division 2 is supported')
    if any((type(count) is not int or count < 0 for count in (original_buildings, current_buildings))):
        raise ValueError('Building counts must be nonnegative integers')
    if type(multistory_prevalent) is not bool:
        raise ValueError('multistory_prevalent must be bool')
    _dimension(smys, 'SMYS')
    hf = _dimension(material_performance_factor, _piping_reference_rc3('rc3:b3112.pl361_location_changes:128:49'))
    if hf > 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl361_location_changes:130:25'))
    for name, value in (('previous_maop', previous_maop), ('test_pressure', test_pressure), ('hoop_stress_per_unit_pressure', hoop_stress_per_unit_pressure)):
        if value is not None:
            _dimension(value, name)

    def in_range(count, lower, upper):
        return (lower is None or lower <= count) and (upper is None or count <= upper)
    matches = [row for row in source.pl361_location_changes(option) if row['original_class'] == original_class and (row['original_division'] is None or row['original_division'] == original_division) and in_range(original_buildings, row['original_min'], row['original_max']) and (row['multistory_prevalent'] == multistory_prevalent) and in_range(current_buildings, row['current_min'], row['current_max'])]
    if not matches:
        return None
    if len(matches) != 1:
        raise ValueError('Ambiguous PL-3.6.1-1 data')
    row = matches[0]
    stress_fraction = Fraction(row['sm_percent'], _piping_reference_rc3('rc3:b3112.pl361_location_changes:150:50'))
    allowable_stress = stress_fraction * _dimension(smys, 'SMYS') * hf
    multiplier = None if row['test_multiplier'] is None else Fraction(row['test_multiplier'])
    pressure_limit = None
    if multiplier is None:
        if previous_maop is not None:
            pressure_limit = _dimension(previous_maop, _piping_reference_rc3('rc3:b3112.pl361_location_changes:156:55'))
    elif test_pressure is not None:
        pressure_limit = multiplier * _dimension(test_pressure, _piping_reference_rc3('rc3:b3112.pl361_location_changes:158:64'))
    stress_limit = None if hoop_stress_per_unit_pressure is None else allowable_stress / _dimension(hoop_stress_per_unit_pressure, _piping_reference_rc3('rc3:b3112.pl361_location_changes:160:69'))
    maop = None if pressure_limit is None or stress_limit is None else min(pressure_limit, stress_limit)
    trace = dict(option=option, original_class=original_class, original_division=original_division, original_buildings=original_buildings, current_buildings=current_buildings, multistory_prevalent=multistory_prevalent, smys=smys, material_performance_factor=material_performance_factor, previous_maop=previous_maop, test_pressure=test_pressure, hoop_stress_per_unit_pressure=hoop_stress_per_unit_pressure, designed_to_b3112=designed_to_b3112)
    return LocationChangeLimit(option, row['current_class'], row['pressure_basis'], multiplier, stress_fraction, allowable_stress, pressure_limit, stress_limit, maop, row['table_label'], row['pdf_page'], row, context, associated_test_id, trace, source_release(source))
