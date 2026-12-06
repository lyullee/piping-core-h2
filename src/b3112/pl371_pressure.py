"""Steel pipe pressure equation and basic factors under PL-3.7.1(a)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from fractions import Fraction
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Protocol
import re
from collections.abc import Mapping
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact, _temperature_f
from .provenance import SourceSnapshot, provenance_sha256, ProvenanceIdentity

class DesignFactorSource(Protocol):

    def pl371_design_factors(self, table_label: str) -> list[dict]:
        ...

class FacilityFactorSource(Protocol):

    def pl371_facility_factors(self, table_label: str) -> list[dict]:
        ...

class PipelineJointFactorSource(Protocol):

    def pipeline_joint_factors(self, *, organization: str, specification: str) -> list[dict]:
        ...

class PerformanceFactorSource(Protocol):

    def material_performance_table(self, table_label: str) -> dict:
        ...

class PerformanceTableRangeError(ValueError):

    def __init__(self, table_label: str, reason: str, *, inputs=None, source=None, bounds=None):
        self.table_label = table_label
        self.reason = reason
        self.context = SourceSnapshot(dict(code='PERFORMANCE_TABLE_RANGE', reason=reason, table_label=table_label, inputs=dict(inputs or {}), source=dict(source or {}), bounds=dict(bounds or {}), result_status='outside_tabulated_domain', retryable=False, retry_policy='same_request_requires_changed_inputs_or_validated_source'))
        super().__init__(f"{reason}{_piping_reference_rc3('rc3:b3112.pl371_pressure:43:35:f1')}{table_label}")

class PerformanceTableValueError(ValueError):
    """See the public API and extraction documentation."""

    def __init__(self, table_label, *, inputs, source, bounds):
        self.table_label = table_label
        self.reason = 'numeric_factor_unavailable'
        self.context = SourceSnapshot(dict(code='PERFORMANCE_TABLE_VALUE_UNAVAILABLE', reason=self.reason, table_label=table_label, inputs=inputs, source=source, bounds=bounds, result_status='numeric_value_unavailable', retryable=False, retry_policy='same_request_requires_changed_inputs_or_validated_source'))
        super().__init__(f"{self.reason}{_piping_reference_rc3('rc3:b3112.pl371_pressure:54:40:f1')}{table_label}")

class PerformanceTableSchemaError(ValueError):
    """Malformed provider data, distinct from an out-of-range design input."""

    def __init__(self, table_label, field_path, detail, actual=None):
        self.table_label = table_label
        self.reason = 'invalid_performance_schema'
        try:
            representation = repr(actual)[:240]
        except Exception:
            representation = '<unprintable provider value>'
        self.context = SourceSnapshot(dict(code='PERFORMANCE_TABLE_SCHEMA', reason=self.reason, table_label=table_label, result_status='invalid_source_schema', inputs={}, source=dict(table_label=table_label, source_authentication='not_evaluated', scope='supplied_provider_table_not_a_database_corruption_finding'), bounds=dict(field_path=field_path, detail=detail, actual_value_repr=representation), retryable=False, retry_policy='same_request_requires_changed_inputs_or_validated_source'))
        super().__init__(f'Table {table_label} {field_path}: {detail}')

def validate_performance_table(table, table_label):
    """Own and validate every row of a supplied table before any row selection.

    This validates the source schema, not its publishing authority or a material
    lot's engineering qualification. Explicit unavailable cells remain markers;
    selecting such a row retains PerformanceTableValueError behavior.
    """

    def invalid(path, detail, actual=None):
        raise PerformanceTableSchemaError(table_label, path, detail, actual)

    def number(value, path, *, zero=False):
        if isinstance(value, (bool, float, Enum)):
            invalid(path, 'requires a finite exact number', value)
        try:
            result = Fraction(value)
        except (TypeError, ValueError, OverflowError, ZeroDivisionError):
            invalid(path, 'requires a finite exact number', value)
        if result < 0 or (result == 0 and (not zero)):
            invalid(path, 'requires a positive number' if not zero else 'requires a nonnegative number', value)
        return result
    if not isinstance(table, Mapping):
        invalid('table_label', 'requires matching source table identity', table)
    table = SourceSnapshot(table)
    if type(table.get('table_label')) is not str or table.get('table_label') != table_label:
        invalid('table_label', 'requires matching source table identity', table.get('table_label'))
    if type(table.get('pdf_page')) is not int or table['pdf_page'] < _piping_reference_rc3('rc3:b3112.pl371_pressure:102:69'):
        invalid('pdf_page', 'requires a positive integer source page', table.get('pdf_page'))
    symbols = {'IX-5A': 'Hf', 'IX-5B': 'Mf', 'IX-5C': 'Mf'}
    if 'factor_symbol' in table and (type(table['factor_symbol']) is not str or table['factor_symbol'] != symbols.get(table_label)):
        invalid('factor_symbol', 'does not match the table factor role', table['factor_symbol'])
    if 'units' in table:
        units = table['units']
        if not isinstance(units, Mapping) or type(units.get('strength')) is not str or type(units.get('pressure')) is not str or (units.get('strength') != 'ksi') or (units.get('pressure') != 'psig'):
            invalid('units', 'requires strength=ksi and pressure=psig', units)
    axes = table.get('pressure_axis_psig')
    rows = table.get('strength_rows')
    if not isinstance(axes, (list, tuple)) or not axes:
        invalid('pressure_axis_psig', 'requires a nonempty pressure axis', axes)
    if not isinstance(rows, (list, tuple)) or not rows:
        invalid('strength_rows', 'requires a nonempty row inventory', rows)
    previous = None
    for index, axis in enumerate(axes):
        path = f'pressure_axis_psig[{index}]'
        if not isinstance(axis, Mapping):
            invalid(path, 'requires an axis mapping', axis)
        pressure = number(axis.get('value'), path + '.value', zero=True)
        if previous is not None and pressure <= previous:
            invalid(path + '.value', 'axis must be strictly increasing and unique', axis.get('value'))
        if type(axis.get('relation')) is not str or axis.get('relation') not in ({'le', 'eq'} if index == 0 else {'eq'}):
            invalid(path + '.relation', 'invalid lower-band or exact-point policy', axis.get('relation'))
        previous = pressure
    previous_upper = None
    for index, row in enumerate(rows):
        path = f'strength_rows[{index}]'
        if not isinstance(row, Mapping):
            invalid(path, 'requires a row mapping', row)
        tensile = row.get('tensile_ksi')
        yield_strength = row.get('yield_ksi')
        if not isinstance(tensile, Mapping) or 'lower_exclusive' not in tensile or 'upper_inclusive' not in tensile:
            invalid(path + '.tensile_ksi', 'requires explicit lower/open and upper/closed bounds', tensile)
        if not isinstance(yield_strength, Mapping) or 'upper_inclusive' not in yield_strength:
            invalid(path + '.yield_ksi', 'requires an upper/closed yield cap', yield_strength)
        upper = number(tensile['upper_inclusive'], path + '.tensile_ksi.upper_inclusive')
        lower = tensile['lower_exclusive']
        if lower is not None:
            lower = number(lower, path + '.tensile_ksi.lower_exclusive', zero=True)
            if lower >= upper:
                invalid(path + '.tensile_ksi', 'lower bound must be below upper bound', tensile)
        if previous_upper is not None and (lower is None or lower < previous_upper or upper <= previous_upper):
            invalid(path + '.tensile_ksi', 'rows must be ordered, unique and nonoverlapping', tensile)
        number(yield_strength['upper_inclusive'], path + '.yield_ksi.upper_inclusive')
        previous_upper = upper
        cells = row.get('factors')
        if not isinstance(cells, (list, tuple)) or len(cells) != len(axes):
            invalid(path + '.factors', 'requires one cell for each pressure point', cells)
        for column, cell in enumerate(cells):
            cell_path = path + f'.factors[{column}]'
            if not isinstance(cell, Mapping) or 'value' not in cell:
                invalid(cell_path, 'requires an explicit numeric value or unavailable marker', cell)
            if cell['value'] is not None:
                if isinstance(cell['value'], Enum):
                    invalid(cell_path + '.value', 'a factor cannot be a foreign Enum', cell['value'])
                try:
                    _valid_factor(cell['value'], _piping_reference_rc3('rc3:b3112.pl371_pressure:160:49'))
                except (TypeError, ValueError, OverflowError, ZeroDivisionError):
                    invalid(cell_path + '.value', 'requires a finite exact factor in (0,1]', cell['value'])
    return table

@owned_record
@dataclass(frozen=True)
class PipelinePerformanceBasis(ProvenanceIdentity):
    value: Fraction
    source_row: dict
    source_points: tuple[tuple[dict, dict], ...]
    table_label: str = 'IX-5A'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.pl371_pressure:173:20')
    interpolation_fraction: Fraction | None = None
    application_guidance: dict | None = None

    def __post_init__(self):
        object.__setattr__(self, 'source_row', SourceSnapshot(self.source_row))
        points = []
        for point in self.source_points:
            if not isinstance(point, (tuple, list)) or len(point) != 2:
                raise ValueError('A performance source point requires axis and cell mappings')
            points.append(tuple((SourceSnapshot(row) for row in point)))
        object.__setattr__(self, 'source_points', tuple(points))
        if self.application_guidance is not None:
            object.__setattr__(self, 'application_guidance', SourceSnapshot(self.application_guidance))

def pipeline_performance_basis(source: PerformanceFactorSource, *, tensile_ksi, yield_ksi, design_pressure_psig) -> PipelinePerformanceBasis:
    """See the public API and extraction documentation."""
    return _performance_basis(source, 'IX-5A', tensile_ksi, yield_ksi, design_pressure_psig)

def piping_performance_basis(source: PerformanceFactorSource, *, material_family: str, tensile_ksi, yield_ksi, design_pressure_psig) -> PipelinePerformanceBasis:
    """Look up Mf for an applicable piping material in IX-5B or IX-5C."""
    tables = {'carbon_steel': 'IX-5B', 'low_or_intermediate_alloy_steel': 'IX-5C'}
    if type(material_family) is not str or material_family not in tables:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:201:25'))
    return _performance_basis(source, tables[material_family], tensile_ksi, yield_ksi, design_pressure_psig)

def _performance_basis(source, table_label, tensile_ksi, yield_ksi, design_pressure_psig):
    tensile = _dimension(tensile_ksi, _piping_reference_rc3('rc3:b3112.pl371_pressure:208:38'))
    yield_strength = _dimension(yield_ksi, _piping_reference_rc3('rc3:b3112.pl371_pressure:209:43'))
    pressure = _dimension(design_pressure_psig, _piping_reference_rc3('rc3:b3112.pl371_pressure:212:48'), allow_zero=True)
    from .performance_binding import ValidatedPerformanceSource
    if isinstance(source, ValidatedPerformanceSource):
        source.validate_lookup(table_label, tensile_ksi, yield_ksi, design_pressure_psig)
    table = source.material_performance_table(table_label)
    declared_release = {}
    for key, attribute in _piping_reference('b3112.pl371_pressure:216:25'):
        try:
            value = getattr(source, attribute, None)
        except Exception:
            value = None
        declared_release[key] = value if isinstance(value, str) else None
    failure_inputs = dict(tensile_ksi=tensile, yield_ksi=yield_strength, design_pressure_psig=pressure)
    try:
        table = validate_performance_table(table, table_label)
    except PerformanceTableSchemaError as error:
        context = dict(error.context)
        context.update(inputs=failure_inputs, source={**dict(context['source']), 'declared_release': declared_release, 'expected_unit_basis': {'strength': 'ksi', 'pressure': 'psig'}})
        error.context = SourceSnapshot(context)
        raise
    failure_source = dict(table_label=table_label, pdf_page=table.get('pdf_page'), table=table, declared_release=declared_release, source_authentication='not_evaluated')
    guidance = table.get('application_guidance')
    matches = []
    for row in table['strength_rows']:
        band = row['tensile_ksi']
        lower = band['lower_exclusive']
        if (lower is None or tensile > Fraction(lower)) and tensile <= Fraction(band['upper_inclusive']) and (yield_strength <= Fraction(row['yield_ksi']['upper_inclusive'])):
            matches.append(row)
    if not matches:
        raise PerformanceTableRangeError(table_label, 'strength_outside_table', inputs=failure_inputs, source=failure_source, bounds={'printed_strength_bands': tuple(({'tensile_ksi': row['tensile_ksi'], 'yield_ksi': row['yield_ksi']} for row in table['strength_rows']))})
    if len(matches) != 1:
        raise ValueError(f'Expected one applicable Table {table_label} strength row')
    row = matches[0]
    points = list(zip(table['pressure_axis_psig'], row['factors'], strict=True))
    if not points:
        raise ValueError('Performance factor table has no pressure axis/cells')
    pressure_axis = []
    for i, (axis, cell) in enumerate(points):
        value = Fraction(axis['value'])
        if value < 0 or (pressure_axis and value <= pressure_axis[-1]):
            raise ValueError('Performance pressure axis must be nonnegative, increasing and unique')
        if axis.get('relation') not in ({'le', 'eq'} if i == 0 else {'eq'}):
            raise ValueError('Performance pressure axis has an invalid lower-band/point policy')
        if cell.get('value') is None:
            raise PerformanceTableValueError(table_label, inputs=failure_inputs, source=failure_source, bounds={'selected_strength_row': row, 'point_index': i, 'pressure_axis': axis, 'factor_cell': cell})
        _valid_factor(cell.get('value'), _piping_reference_rc3('rc3:b3112.pl371_pressure:260:40'))
        pressure_axis.append(value)
    if pressure < pressure_axis[0] and points[0][0]['relation'] != 'le':
        raise PerformanceTableRangeError(table_label, 'pressure_below_table', inputs=failure_inputs, source=failure_source, bounds={'minimum_pressure_psig': pressure_axis[_piping_reference_rc3('rc3:b3112.pl371_pressure:264:58')], 'maximum_pressure_psig': pressure_axis[-_piping_reference_rc3('rc3:b3112.pl371_pressure:264:100')], 'lower_relation': points[_piping_reference_rc3('rc3:b3112.pl371_pressure:264:127')][_piping_reference_rc3('rc3:b3112.pl371_pressure:264:130')]['relation'], 'selected_strength_row': row})
    for i, point in enumerate(points):
        axis, cell = point
        upper = Fraction(axis['value'])
        if pressure == upper or (axis['relation'] == 'le' and pressure < upper):
            return PipelinePerformanceBasis(Fraction(cell['value']), row, (point,), table_label, table['pdf_page'], application_guidance=guidance)
        if i > 0 and pressure < upper:
            previous = points[i - 1]
            lower = Fraction(previous[_piping_reference_rc3('rc3:b3112.pl371_pressure:273:38')]['value'])
            start = Fraction(previous[_piping_reference_rc3('rc3:b3112.pl371_pressure:274:38')]['value'])
            weight = (pressure - lower) / (upper - lower)
            value = start + (Fraction(cell['value']) - start) * weight
            return PipelinePerformanceBasis(value, row, (previous, point), table_label, table['pdf_page'], weight, guidance)
    raise PerformanceTableRangeError(table_label, 'pressure_above_table', inputs=failure_inputs, source=failure_source, bounds={'minimum_pressure_psig': pressure_axis[_piping_reference_rc3('rc3:b3112.pl371_pressure:280:54')], 'maximum_pressure_psig': pressure_axis[-_piping_reference_rc3('rc3:b3112.pl371_pressure:280:96')], 'lower_relation': points[_piping_reference_rc3('rc3:b3112.pl371_pressure:280:123')][_piping_reference_rc3('rc3:b3112.pl371_pressure:280:126')]['relation'], 'selected_strength_row': row})

@owned_record
@dataclass(frozen=True)
class PipelineJointFactor(ProvenanceIdentity):
    value: Fraction
    source_row: dict
    clause_id: str = 'PL-3.7.1(b)(7)'

    def __post_init__(self):
        object.__setattr__(self, 'source_row', SourceSnapshot(self.source_row))

def pipeline_joint_factor(source: PipelineJointFactorSource, *, organization: str, specification: str, pipe_type: str, pipe_class: int | None=None) -> PipelineJointFactor:
    """See the public API and extraction documentation."""
    if any((type(v) is not str or not v.strip() for v in (organization, specification, pipe_type))):
        raise ValueError('Provide organization, specification, and pipe type')
    if pipe_class is not None and (type(pipe_class) is not int or pipe_class <= 0):
        raise ValueError('Pipe class must be a positive integer or None')
    process = re.sub('[\\s-]+', '', pipe_type).casefold()
    rows = [row for row in source.pipeline_joint_factors(organization=organization.strip().upper(), specification=specification.strip().upper()) if re.sub('[\\s-]+', '', row['pipe_type']).casefold() == process]
    if pipe_class is None and any((row['pipe_classes'] for row in rows)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:310:25'))
    matches = [row for row in rows if not row['pipe_classes'] or pipe_class in row['pipe_classes']]
    if not matches:
        raise KeyError((organization, specification, pipe_type, pipe_class))
    if len(matches) != 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:315:25'))
    row = matches[0]
    return PipelineJointFactor(_valid_factor(row['factor'], 'pipeline joint factor'), row)

@owned_record
@dataclass(frozen=True)
class DesignFactorBasis:
    value: Fraction
    source_row: dict
    source_word: dict | None
    clause_id: str = 'PL-3.7.1(b)(6)'

    def __post_init__(self):
        object.__setattr__(self, 'value', _valid_factor(self.value, _piping_reference_rc3('rc3:b3112.pl371_pressure:329:65')))
        object.__setattr__(self, 'source_row', SourceSnapshot(self.source_row))
        if self.source_word is not None:
            object.__setattr__(self, 'source_word', SourceSnapshot(self.source_word))
        if self.source_row.get('factor_cells') is not None and self.source_word is not None:
            self.source_cell

    @property
    def provenance_sha256(self):
        return provenance_sha256(self)

    @property
    def source_cell(self) -> dict | None:
        """Return the selected facility cell, including its class heading, when available."""
        if self.source_word is None:
            return None
        cells = self.source_row.get('factor_cells')
        if cells is None:
            return None
        if not isinstance(cells, (list, tuple)) or any((not isinstance(c, Mapping) or 'source_word' not in c for c in cells)):
            raise ValueError('Malformed facility source cell inventory')
        matches = [cell for cell in cells if cell['source_word'] == self.source_word]
        if len(matches) != 1:
            raise ValueError('Facility source word must resolve exactly one source cell')
        cell = matches[0]
        if _valid_factor(cell.get('factor'), 'facility source cell') != self.value:
            raise ValueError('Facility source cell does not match the selected factor')
        return cell

def facility_design_factor(source: FacilityFactorSource, *, option: str, facility: str, location_class: int) -> Fraction:
    """Return the printed facility factor for a resolved design class."""
    return facility_design_basis(source, option=option, facility=facility, location_class=location_class).value

def facility_design_basis(source: FacilityFactorSource, *, option: str, facility: str, location_class: int) -> DesignFactorBasis:
    """See the public API and extraction documentation."""
    if type(option) is not str or option not in ('A', 'B') or type(location_class) is not int or (not 1 <= location_class <= 4):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:375:25'))
    if type(facility) is not str or not facility or facility != facility.strip():
        raise ValueError('Select a canonical facility identifier')
    table = 'PL-3.7.1-5' if option == 'A' else 'PL-3.7.1-6'
    rows = [row for row in _design_factor_rows(source.pl371_facility_factors(table), table) if row.get('facility') == facility]
    if len(rows) != 1:
        raise ValueError(f'Expected one facility row for {facility!r} in {table}')
    row = rows[0]
    if row.get('table_label') != table:
        raise ValueError('Facility factor row requires matching source table identity')
    factors = row.get('class_factors')
    if not isinstance(factors, (tuple, list)) or len(factors) != 4:
        raise ValueError('Facility factor row requires four class factors')
    for value in factors:
        _valid_factor(value, 'facility F')
    index = location_class - 1
    cells = row.get('factor_cells')
    if cells is not None:
        if not isinstance(cells, (list, tuple)) or len(cells) != 4 or any((not isinstance(c, Mapping) or type(c.get('location_class')) is not int for c in cells)) or ({c['location_class'] for c in cells} != _piping_reference('b3112.pl371_pressure:393:57')):
            raise ValueError('Facility factor cells require unique Classes 1 through 4')
        for item in cells:
            if _valid_factor(item['factor'], 'facility cell F') != Fraction(factors[item['location_class'] - _piping_reference_rc3('rc3:b3112.pl371_pressure:398:107')]):
                raise ValueError('Inconsistent facility class factor cell')
        matching = [cell for cell in cells if cell['location_class'] == location_class]
        if len(matching) != 1:
            raise ValueError(f'Expected one Class {location_class} cell for {facility!r} in {table}')
        cell = matching[0]
        if Fraction(cell['factor']) != Fraction(row['class_factors'][index]):
            raise ValueError(f"Inconsistent Class {location_class}{_piping_reference_rc3('rc3:b3112.pl371_pressure:405:66:f2')}{facility!r} in {table}")
        return DesignFactorBasis(Fraction(cell['factor']), row, cell['source_word'])
    words = row.get('source_words')
    return DesignFactorBasis(Fraction(row['class_factors'][index]), row, words[-4:][index] if words else None)

def basic_design_factor(source: DesignFactorSource, *, option: str, location_class: int, table_label: str | None=None) -> Fraction:
    """Return the basic factor. Class 1 denotes Division 2."""
    return basic_design_basis(source, option=option, location_class=location_class, table_label=table_label).value

def basic_design_basis(source: DesignFactorSource, *, option: str, location_class: int, table_label: str | None=None) -> DesignFactorBasis:
    """Return the basic factor and its source cell. Class 1 denotes Division 2."""
    if type(option) is not str or option not in ('A', 'B') or type(location_class) is not int or (not 1 <= location_class <= 4):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:422:25'))
    table = 'PL-3.7.1-1' if option == 'A' else 'PL-3.7.1-2'
    if table_label is not None:
        if type(table_label) is not str:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:426:29'))
        if table_label != table and (not (option == 'B' and table_label == 'PL-3.7.1-1')):
            raise ValueError(f"Table {table_label!r}{_piping_reference_rc3('rc3:b3112.pl371_pressure:428:52:f2')}{option}")
        table = table_label
    source_rows = _design_factor_rows(source.pl371_design_factors(table), table)
    if any((type(r.get('location_class')) is not int or not 1 <= r['location_class'] <= 4 for r in source_rows)):
        raise ValueError('Basic factor rows require integer Classes 1 through 4')
    rows = [row for row in source_rows if row['location_class'] == location_class]
    if len(rows) != 1:
        raise ValueError(f'Expected one Class {location_class} row in {table}')
    row = rows[0]
    if row.get('table_label') != table:
        raise ValueError('Basic factor row requires matching source table identity')
    _valid_factor(row['factor'], 'basic F')
    words = row.get('source_words')
    return DesignFactorBasis(Fraction(row['factor']), row, words[-1] if words else None)

def _design_factor_rows(rows, table):
    """See the public API and extraction documentation."""
    if not isinstance(rows, (list, tuple)):
        raise ValueError(f'Missing rows for Table {table}')
    rows = _source_rows(SourceSnapshot({'rows': rows})['rows'], table)
    facility_table = table in ('PL-3.7.1-5', 'PL-3.7.1-6')
    expected_option = 'A' if table in ('PL-3.7.1-1', 'PL-3.7.1-5') else 'B'
    expected_page = 154 if facility_table else 151
    identifiers = set()

    def invalid(path, message):
        raise ValueError(f'Table {table} {path}: {message}')

    def factor(value, path):
        if isinstance(value, Enum):
            invalid(path, 'factor cannot be a foreign Enum')
        try:
            return _valid_factor(value, _piping_reference_rc3('rc3:b3112.pl371_pressure:467:40'))
        except (TypeError, ValueError, ZeroDivisionError, OverflowError) as error:
            raise ValueError(f'Table {table} {path}: requires a finite exact factor in (0,1]') from error

    def words_text(words, path):
        if not isinstance(words, (list, tuple)) or not words or any((not isinstance(w, Mapping) or type(w.get('text')) is not str or (not w['text']) for w in words)):
            invalid(path, 'requires nonempty positioned text words')
        return ''.join((w['text'] for w in words))

    def source_word(word, value, path):
        if not isinstance(word, Mapping) or not word:
            invalid(path, 'requires a source word mapping')
        if 'text' in word:
            if type(word['text']) is not str or factor(word['text'], path + '.text') != value:
                invalid(path + '.text', 'printed source value differs from factor')
    for index, row in enumerate(rows):
        path = f'rows[{index}]'
        if type(row.get('table_label')) is not str:
            invalid(path + '.table_label', 'requires a literal source table identifier')
        if 'option' in row and (type(row['option']) is not str or row['option'] != expected_option):
            invalid(path + '.option', 'declared source Option differs from table')
        if 'pdf_page' in row and (type(row['pdf_page']) is not int or row['pdf_page'] != expected_page):
            invalid(path + '.pdf_page', 'declared source page differs from table')
        if 'option_heading_words' in row:
            heading = words_text(row['option_heading_words'], path + '.option_heading_words')
            labels = re.findall('PL-3\\.7\\.1-\\d+', heading)
            if '(UsedWithOption' + expected_option + ')' not in heading or any((label != table for label in labels)):
                invalid(path + '.option_heading_words', 'source heading differs from table or Option')
        identifier = row.get('facility') if facility_table else row.get('location_class')
        if facility_table:
            if type(identifier) is not str or not identifier or identifier != identifier.strip():
                invalid(path + '.facility', 'requires a canonical facility identifier')
        elif type(identifier) is not int or not 1 <= identifier <= 4:
            invalid(path + '.location_class', 'requires an integer Class 1 through 4')
        if identifier in identifiers:
            invalid(path, _piping_reference_rc3('rc3:b3112.pl371_pressure:505:26'))
        identifiers.add(identifier)
        if not facility_table:
            value = factor(row.get('factor'), path + '.factor')
            if 'division' in row and row['division'] != (2 if identifier == 1 else None):
                invalid(path + '.division', 'Class 1 means Division 2; other classes have no division')
            if identifier == 1 and 'division' in row and (type(row['division']) is not int):
                invalid(path + '.division', 'Division 2 requires an integer declaration')
            words = row.get('source_words')
            if words:
                if not isinstance(words, (list, tuple)):
                    invalid(path + '.source_words', 'requires source words or absent legacy evidence')
                source_word(words[-1], value, path + '.source_words[-1]')
            continue
        values = row.get('class_factors')
        if not isinstance(values, (list, tuple)) or len(values) != 4:
            invalid(path + '.class_factors', 'requires all four class factors')
        values = [factor(value, path + f'.class_factors[{column}]') for column, value in enumerate(values)]
        cells = row.get('factor_cells')
        if cells is None:
            words = row.get('source_words')
            if words:
                if not isinstance(words, (list, tuple)) or len(words) < 4:
                    invalid(path + '.source_words', 'legacy alternative requires all four factor words')
                for column, word in enumerate(words[-4:]):
                    source_word(word, values[column], path + f'.source_words[factor={column + 1}]')
            continue
        if not isinstance(cells, (list, tuple)) or len(cells) != 4 or any((not isinstance(c, Mapping) or type(c.get('location_class')) is not int for c in cells)) or ({c['location_class'] for c in cells} != _piping_reference('b3112.pl371_pressure:534:59')):
            invalid(path + '.factor_cells', 'requires unique Classes 1 through 4')
        pointers = []
        for cell in cells:
            column = cell['location_class']
            cell_path = path + f'.factor_cells[class={column}]'
            value = factor(cell.get('factor'), cell_path + '.factor')
            if value != values[column - 1]:
                invalid(cell_path + '.factor', 'source cell differs from class factor')
            if 'division' in cell and (cell['division'] != (2 if column == 1 else None) or (column == 1 and type(cell['division']) is not int)):
                invalid(cell_path + '.division', 'class/division declaration differs')
            if 'class_heading_words' in cell:
                heading = words_text(cell['class_heading_words'], cell_path + '.class_heading_words')
                if heading != ('1,Div.2' if column == 1 else str(column)):
                    invalid(cell_path + '.class_heading_words', 'printed class heading differs')
            word = cell.get('source_word')
            source_word(word, value, cell_path + '.source_word')
            if any((word == previous for previous in pointers)):
                invalid(cell_path + '.source_word', 'duplicate source pointer')
            pointers.append(word)
    return rows

def temperature_derating_factor(source: DesignFactorSource, temperature_f=None, *, temperature_c=None) -> Fraction:
    """Read or interpolate the printed Fahrenheit table using either input unit."""
    return temperature_derating_basis(source, temperature_f, temperature_c=temperature_c).value

@owned_record
@dataclass(frozen=True)
class TemperatureDeratingBasis(ProvenanceIdentity):
    value: Fraction
    temperature_f: Fraction
    method: str
    source_rows: tuple[dict, ...]
    interpolation_fraction: Fraction | None = None
    clause_id: str = 'PL-3.7.1(b)(8)'

    def __post_init__(self):
        object.__setattr__(self, 'source_rows', tuple((SourceSnapshot(row) for row in self.source_rows)))

def _valid_factor(value, name):
    if isinstance(value, Enum):
        raise ValueError(f'{name} cannot be a foreign Enum')
    if isinstance(value, str):
        try:
            value = Fraction(value)
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError(f'Invalid printed {name}') from exc
    factor = _dimension(value, name)
    if factor > 1:
        raise ValueError(f"{name}{_piping_reference_rc3('rc3:b3112.pl371_pressure:588:33:f1')}")
    return factor

def _source_rows(rows, table):
    if not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError(f'Missing rows for Table {table}')
    if any((not isinstance(row, Mapping) or type(row.get('table_label')) is not str or row.get('table_label') != table for row in rows)):
        raise ValueError(f'Rows require matching source identity for Table {table}')
    return rows

def temperature_derating_basis(source: DesignFactorSource, temperature_f=None, *, temperature_c=None) -> TemperatureDeratingBasis:
    """Return the coefficient and the exact printed row or interpolation interval."""
    if (temperature_f is None) == (temperature_c is None):
        raise ValueError('Supply exactly one temperature in F or C')
    temperature = _temperature_f(temperature_f if temperature_c is None else _exact(temperature_c) * Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:607:70'), _piping_reference_rc3('rc3:b3112.pl371_pressure:607:73')) + 32)
    rows = list(_source_rows(source.pl371_design_factors('PL-3.7.1-3'), 'PL-3.7.1-3'))
    if not rows:
        raise ValueError('Missing Table PL-3.7.1-3')
    for row in rows:
        if row.get('table_label') != 'PL-3.7.1-3':
            raise ValueError('Temperature factor row requires matching source table identity')
        _temperature_f(row.get('temperature_f'))
        _valid_factor(row.get('factor'), 'temperature T')
        if type(row.get('or_less')) is not bool:
            raise ValueError('Temperature rows must declare their lower-band policy')
    rows.sort(key=lambda row: _exact(row['temperature_f']))
    if len({_exact(row['temperature_f']) for row in rows}) != len(rows):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:620:25'))
    if any((row['or_less'] for row in rows[1:])):
        raise ValueError('Only the first temperature row may define a lower band')
    if temperature < _exact(rows[0]['temperature_f']) and (not rows[0]['or_less']):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:624:25'))
    if temperature <= rows[0]['temperature_f']:
        row = rows[0]
        method = 'printed_row' if temperature == row['temperature_f'] else 'lower_band'
        return TemperatureDeratingBasis(Fraction(row['factor']), temperature, method, (row,))
    for left, right in zip(rows, rows[1:]):
        low, high = (left['temperature_f'], right['temperature_f'])
        if temperature == high:
            return TemperatureDeratingBasis(Fraction(right['factor']), temperature, 'printed_row', (right,))
        if low < temperature < high:
            start, end = (Fraction(left['factor']), Fraction(right['factor']))
            weight = (temperature - low) / (high - low)
            return TemperatureDeratingBasis(start + (end - start) * weight, temperature, 'linear_interpolation', (left, right), weight)
    raise ValueError('Temperature exceeds Table PL-3.7.1-3')

def _pressure_per_wall(*, nominal_od, smys, design_factor, joint_factor, temperature_factor, material_performance_factor):
    """Apply the resolved governing factors, including any special F restriction."""
    diameter = _dimension(nominal_od, 'nominal OD')
    strength = _dimension(smys, 'SMYS')
    coefficient = 2 * strength / diameter
    for value, field in ((design_factor, 'F'), (joint_factor, 'E'), (temperature_factor, 'T'), (material_performance_factor, 'Hf')):
        factor = _dimension(value, field)
        if factor > 1:
            raise ValueError(f"{field}{_piping_reference_rc3('rc3:b3112.pl371_pressure:654:38:f1')}")
        coefficient *= factor
    return coefficient

def design_pressure(nominal_wall, **basis) -> Fraction:
    """See the public API and extraction documentation."""
    return _dimension(nominal_wall, _piping_reference_rc3('rc3:b3112.pl371_pressure:661:36')) * _pressure_per_wall(**basis)

def required_nominal_wall(pressure, **basis) -> Fraction:
    """Invert the pressure equation before applying the additional PL-3.7.1(b) rules."""
    return _dimension(pressure, _piping_reference_rc3('rc3:b3112.pl371_pressure:666:32'), allow_zero=True) / _pressure_per_wall(**basis)

def pressure_with_test_limits(*, formula_pressure, mill_test_pressure, pressure_at_smys, retest_pressure=None, retest_kind: str | None=None, retest_liquid: bool | None=None, cold_worked_to_meet_smys: bool=False, subsequent_temperature_f=None, exposure_hours=None, subsequent_temperature_c=None) -> Fraction:
    """See the public API and extraction documentation."""
    formula = _dimension(formula_pressure, 'formula pressure')
    mill = _dimension(mill_test_pressure, _piping_reference_rc3('rc3:b3112.pl371_pressure:677:42'))
    yield_pressure = _dimension(pressure_at_smys, 'pressure at SMYS')
    if type(cold_worked_to_meet_smys) is not bool:
        raise ValueError('Specify whether cold working was used to meet SMYS')
    if retest_kind is not None and (type(retest_kind) is not str or retest_kind not in ('mill_hydrostatic', 'installed')):
        raise ValueError('Specify a native retest kind')
    if retest_liquid is not None and type(retest_liquid) is not bool:
        raise ValueError('Retest liquid evidence must be bool or None')
    if subsequent_temperature_f is not None:
        _temperature_f(subsequent_temperature_f)
    if subsequent_temperature_c is not None:
        _temperature_f(_exact(subsequent_temperature_c) * Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:688:67'), _piping_reference_rc3('rc3:b3112.pl371_pressure:688:70')) + 32)
    if subsequent_temperature_f is not None and subsequent_temperature_c is not None:
        raise ValueError('Supply subsequent temperature in only one unit')
    if exposure_hours is not None:
        _dimension(exposure_hours, 'exposure hours', allow_zero=True)
    test_basis = mill
    if retest_pressure is not None:
        retest = _dimension(retest_pressure, _piping_reference_rc3('rc3:b3112.pl371_pressure:695:45'))
        if retest_kind not in ('mill_hydrostatic', 'installed'):
            raise ValueError('Specify the retest kind')
        if retest > mill:
            if retest_kind == 'installed' and retest_liquid is not True:
                raise ValueError('An installed test above mill pressure requires a liquid')
            if mill < Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:701:31'), _piping_reference_rc3('rc3:b3112.pl371_pressure:701:35')) * yield_pressure:
                test_basis = retest
    if cold_worked_to_meet_smys:
        formula *= thermal_exposure_pressure_factor(subsequent_temperature_f, exposure_hours, temperature_c=subsequent_temperature_c)
    return min(formula, Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:707:33'), _piping_reference_rc3('rc3:b3112.pl371_pressure:707:37')) * test_basis)

def thermal_exposure_pressure_factor(temperature_f=None, exposure_hours=None, *, temperature_c=None) -> Fraction:
    """See the public API and extraction documentation."""
    if (temperature_f is None) == (temperature_c is None):
        raise ValueError('Supply exactly one subsequent temperature in F or C')
    temperature = _exact(temperature_f if temperature_c is None else temperature_c)
    _temperature_f(temperature if temperature_c is None else temperature * Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:720:84'), _piping_reference_rc3('rc3:b3112.pl371_pressure:720:87')) + 32)
    if exposure_hours is not None:
        _dimension(exposure_hours, 'exposure hours', allow_zero=True)
    lower, upper = _piping_reference('b3112.pl371_pressure:721:19') if temperature_c is None else _piping_reference('b3112.pl371_pressure:721:60')
    if temperature > upper or (temperature > lower and _dimension(exposure_hours, 'exposure hours', allow_zero=True) > 1):
        return Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:727:24'), _piping_reference_rc3('rc3:b3112.pl371_pressure:727:27'))
    return Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:728:20'))

@owned_record
@dataclass(frozen=True)
class PipePressureTestInput:
    pipe_id: str
    formula_pressure: object
    mill_test_pressure: object
    pressure_at_smys: object
    retest_pressure: object = None
    retest_kind: str | None = None
    retest_liquid: bool | None = None
    cold_worked_to_meet_smys: bool = False
    subsequent_temperature_f: object = None
    subsequent_temperature_c: object = None
    exposure_hours: object = None

@owned_record
@dataclass(frozen=True)
class PipePressureLimit:
    pipe_id: str
    pressure_limit: Fraction
    cold_worked_to_meet_smys: bool

@owned_record
@dataclass(frozen=True)
class SegmentPressureLimit:
    pressure_limit: Fraction
    controlling_pipe_ids: tuple[str, ...]
    pipe_limits: tuple[PipePressureLimit, ...]

def segment_pressure_with_test_limits(pipes: Iterable[PipePressureTestInput]) -> SegmentPressureLimit:
    """Apply PL-3.7.1(b)(3) across all supplied pipes in one pressure unit."""
    results = []
    seen_ids = set()
    try:
        iterator = iter(pipes)
    except TypeError as error:
        raise ValueError('Provide an iterable of PipePressureTestInput records') from error
    for pipe in iterator:
        if not isinstance(pipe, PipePressureTestInput):
            raise ValueError('Provide PipePressureTestInput records')
        if type(pipe.pipe_id) is not str or not pipe.pipe_id.strip():
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:775:29'))
        if pipe.pipe_id in seen_ids:
            raise ValueError(f'Duplicate pipe ID: {pipe.pipe_id!r}')
        seen_ids.add(pipe.pipe_id)
        try:
            limit = pressure_with_test_limits(formula_pressure=pipe.formula_pressure, mill_test_pressure=pipe.mill_test_pressure, pressure_at_smys=pipe.pressure_at_smys, retest_pressure=pipe.retest_pressure, retest_kind=pipe.retest_kind, retest_liquid=pipe.retest_liquid, cold_worked_to_meet_smys=pipe.cold_worked_to_meet_smys, subsequent_temperature_f=pipe.subsequent_temperature_f, subsequent_temperature_c=pipe.subsequent_temperature_c, exposure_hours=pipe.exposure_hours)
        except ValueError as error:
            raise ValueError(f'Pipe {pipe.pipe_id!r}: {error}') from error
        results.append(PipePressureLimit(pipe.pipe_id, limit, pipe.cold_worked_to_meet_smys))
    if not results:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_pressure:796:25'))
    limit = min((result.pressure_limit for result in results))
    controlling = tuple((result.pipe_id for result in results if result.pressure_limit == limit))
    return SegmentPressureLimit(limit, controlling, tuple(results))

@owned_record
@dataclass(frozen=True)
class MechanicalPropertyBasis:
    value: Fraction | None
    status: str
    clause_id: str = _piping_reference_rc3('rc3:b3112.pl371_pressure:807:21')
    pdf_page: int = _piping_reference_rc3('rc3:b3112.pl371_pressure:808:20')

def resolve_mechanical_property_basis(specified_minimum, *, actual=None, lower_actual_permitted: bool | None=None) -> MechanicalPropertyBasis:
    """See the public API and extraction documentation."""
    minimum = _dimension(specified_minimum, _piping_reference_rc3('rc3:b3112.pl371_pressure:815:44'))
    if lower_actual_permitted is not None and type(lower_actual_permitted) is not bool:
        raise ValueError('lower_actual_permitted must be bool or None')
    if actual is None:
        return MechanicalPropertyBasis(minimum, 'specified_minimum')
    measured = _dimension(actual, _piping_reference_rc3('rc3:b3112.pl371_pressure:820:34'))
    if measured >= minimum:
        return MechanicalPropertyBasis(minimum, 'higher_actual_excluded' if measured > minimum else 'specified_minimum')
    if lower_actual_permitted is True:
        return MechanicalPropertyBasis(measured, 'permitted_lower_actual')
    return MechanicalPropertyBasis(None, 'permission_evidence_required' if lower_actual_permitted is None else 'lower_actual_not_permitted')

@owned_record
@dataclass(frozen=True)
class WallThicknessReview:
    findings: tuple[Finding, ...]
    minimum_nominal_wall_in: Fraction | None
    minimum_remaining_wall_in: Fraction

def review_wall_thickness(**inputs) -> tuple[Finding, ...]:
    return evaluate_wall_thickness(**inputs).findings

def evaluate_wall_thickness(*, nps, selected_nominal_wall_in, pressure_required_nominal_wall_in, standard_wall_in=None, remaining_wall_in=None, additional_loads_and_joining_considered: bool | None=None) -> WallThicknessReview:
    """Apply PL-3.7.1(b)(5) with the resolved B36.10M standard wall for NPS ≤ 4."""
    size = _dimension(nps, 'NPS')
    nominal = _dimension(selected_nominal_wall_in, 'selected nominal wall')
    pressure_wall = _dimension(pressure_required_nominal_wall_in, 'pressure-required wall', allow_zero=True)
    if standard_wall_in is not None:
        _dimension(standard_wall_in, 'B36.10M standard wall')
    minimum = Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:855:23'), _piping_reference_rc3('rc3:b3112.pl371_pressure:855:26')) if size > 4 else None if standard_wall_in is None else _dimension(standard_wall_in, 'B36.10M standard wall')
    remaining_minimum = Fraction(_piping_reference_rc3('rc3:b3112.pl371_pressure:858:33'), _piping_reference_rc3('rc3:b3112.pl371_pressure:858:36')) * pressure_wall
    nominal_minimum = None if minimum is None else max(minimum, pressure_wall)
    remaining_ok = None if remaining_wall_in is None else _dimension(remaining_wall_in, _piping_reference_rc3('rc3:b3112.pl371_pressure:861:38'), allow_zero=True) >= remaining_minimum
    nominal_ok = False if nominal < pressure_wall else None if minimum is None else nominal >= minimum
    if additional_loads_and_joining_considered is not None and type(additional_loads_and_joining_considered) is not bool:
        raise ValueError('Additional load evidence must be bool or None')
    findings = tuple((Finding(field, 'PL-3.7.1(b)(5)' + suffix, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 153) for field, suffix, value in (('nominal_wall_at_least_required', '(-a)', nominal_ok), ('additional_loads_and_joining_considered', '(-a)', additional_loads_and_joining_considered), ('remaining_wall_at_least_87_5_percent_of_pressure_wall', '(-b)', remaining_ok))))
    return WallThicknessReview(findings, nominal_minimum, remaining_minimum)
