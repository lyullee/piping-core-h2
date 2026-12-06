"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
import re
from .enum_contracts import coerce_enum
from .pl25_thermal import _exact as _native_exact
from .pl231_reinforcement import _dimension
from .provenance import SourceSnapshot, ProvenanceIdentity, owned_record, provenance_sha256
from .report_store import validate_release

def _exact(value):
    if isinstance(value, Enum):
        raise ValueError('A numeric performance value cannot be a foreign Enum')
    return _native_exact(value)

def _number(value, name, *, zero=False):
    return _dimension(_exact(value), name, allow_zero=zero)

class PerformanceEvidenceRole(str, Enum):
    SPECIFIED_MINIMA = 'specified_minimum_strengths'
    MEASURED_STRENGTHS = 'measured_strengths'
    COVERAGE = 'material_coverage'

def _text(value, name):
    if type(value) is not str or not value.strip() or value != value.strip():
        raise ValueError(f'{name} requires nonempty canonical text')

def _release(value):
    if isinstance(value, Mapping) and any((type(key) is not str for key in value)):
        raise ValueError('Release identity keys require canonical strings')
    result = validate_release(value)
    if any((item is not None and type(item) is not str for item in result.values())):
        raise ValueError('Release identity fields require canonical strings')
    return {key: result.get(key) for key in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

@owned_record
@dataclass(frozen=True)
class PerformanceMaterialBinding(ProvenanceIdentity):
    project_id: str
    target_id: str
    material_id: str
    organization: str
    specification: str
    grade: str | None
    heat_id: str
    lot_id: str
    part: str
    material_family: str
    source_release: Mapping
    specified_minimum_tensile_ksi: Fraction
    specified_minimum_yield_ksi: Fraction
    design_pressure_psig: Fraction
    design_temperature: Fraction
    temperature_unit: str
    embrittlement_range: tuple[Fraction, Fraction]
    material_covered: bool | None
    record_refs: tuple[Mapping, ...]
    measured_tensile_ksi: Fraction | None = None
    measured_yield_ksi: Fraction | None = None
    strength_unit: str = 'ksi'
    pressure_unit: str = 'psig'
    schema: str = 'b3112.performance-material/1'
    record_authority: str = 'not_authenticated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        for name in ('project_id', 'target_id', 'material_id', 'organization', 'specification', 'heat_id', 'lot_id'):
            _text(getattr(self, name), name)
        if self.grade is not None:
            _text(self.grade, 'grade')
        if type(self.part) is not str or self.part not in ('IP', 'PL'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.performance_binding:88:29'))
        families = ('carbon_steel',) if self.part == 'PL' else ('carbon_steel', 'low_or_intermediate_alloy_steel')
        if type(self.material_family) is not str or self.material_family not in families:
            raise ValueError('Material family does not identify an applicable IX-5 table')
        if type(self.temperature_unit) is not str or self.temperature_unit not in ('C', 'F'):
            raise ValueError('Declare performance temperature unit C or F')
        if type(self.strength_unit) is not str or self.strength_unit != 'ksi' or type(self.pressure_unit) is not str or (self.pressure_unit != 'psig'):
            raise ValueError('IX-5 binding requires strength=ksi and pressure=psig')
        if any((type(getattr(self, name)) is not str for name in ('schema', 'record_authority', 'engineering_approval'))) or self.schema != 'b3112.performance-material/1' or self.record_authority != 'not_authenticated' or (self.engineering_approval != 'not_evaluated'):
            raise ValueError('Unsupported performance binding schema or authority claim')
        object.__setattr__(self, 'source_release', SourceSnapshot(_release(self.source_release)))
        for name in ('specified_minimum_tensile_ksi', 'specified_minimum_yield_ksi'):
            object.__setattr__(self, name, _number(getattr(self, name), name))
        object.__setattr__(self, 'design_pressure_psig', _number(self.design_pressure_psig, _piping_reference_rc3('rc3:b3112.performance_binding:102:92'), zero=True))
        object.__setattr__(self, 'design_temperature', _exact(self.design_temperature))
        if not isinstance(self.embrittlement_range, (tuple, list)) or len(self.embrittlement_range) != 2:
            raise ValueError('Declare both embrittlement temperature bounds')
        low, high = map(_exact, self.embrittlement_range)
        absolute = Fraction(-_piping_reference_rc3('rc3:b3112.performance_binding:107:29'), _piping_reference_rc3('rc3:b3112.performance_binding:107:36')) if self.temperature_unit == 'C' else Fraction(-_piping_reference_rc3('rc3:b3112.performance_binding:107:88'), _piping_reference_rc3('rc3:b3112.performance_binding:107:95'))
        if low > high or low < absolute or self.design_temperature < absolute:
            raise ValueError('Invalid performance temperature range')
        object.__setattr__(self, 'embrittlement_range', (low, high))
        if self.material_covered is not None and type(self.material_covered) is not bool:
            raise ValueError('Covered material must be bool or unresolved None')
        measured = (self.measured_tensile_ksi, self.measured_yield_ksi)
        if (measured[0] is None) != (measured[1] is None):
            raise ValueError(_piping_reference_rc3('rc3:b3112.performance_binding:115:29'))
        if measured[0] is not None:
            tensile = _number(measured[0], 'measured tensile strength')
            yield_strength = _number(measured[1], 'measured yield strength')
            if yield_strength > tensile or tensile < self.specified_minimum_tensile_ksi or yield_strength < self.specified_minimum_yield_ksi:
                raise ValueError(_piping_reference_rc3('rc3:b3112.performance_binding:120:33'))
            object.__setattr__(self, 'measured_tensile_ksi', tensile)
            object.__setattr__(self, 'measured_yield_ksi', yield_strength)
        if not isinstance(self.record_refs, (tuple, list)) or not self.record_refs:
            raise ValueError('Performance binding requires explicit evidence references')
        references = []
        roles = set()
        for reference in self.record_refs:
            if not isinstance(reference, Mapping):
                raise ValueError('Performance reference requires a mapping')
            row = dict(reference)
            _text(row.get('uri'), 'record URI')
            if type(row.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', row['sha256']) is None:
                raise ValueError('Performance record requires SHA-256')
            role = coerce_enum(PerformanceEvidenceRole, row.get('role'), field='performance evidence role')
            row['role'] = role
            if role in roles:
                raise ValueError('Duplicate performance evidence role')
            roles.add(role)
            for name in ('material_id', 'organization', 'specification', 'grade', 'heat_id', 'lot_id'):
                if name not in row or row[name] != getattr(self, name):
                    raise ValueError('Performance reference material/specification/heat/lot differs')
                if row[name] is not None:
                    _text(row[name], 'record ' + name)
            if role in (PerformanceEvidenceRole.SPECIFIED_MINIMA, PerformanceEvidenceRole.MEASURED_STRENGTHS):
                if type(row.get('strength_unit')) is not str or row.get('strength_unit') != 'ksi':
                    raise ValueError('Strength record must explicitly use ksi')
                prefix = 'specified_minimum' if role is PerformanceEvidenceRole.SPECIFIED_MINIMA else 'measured'
                for quantity in ('tensile', 'yield'):
                    field = prefix + '_' + quantity + '_ksi'
                    if row.get(quantity + '_ksi') is None or _exact(row[quantity + '_ksi']) != getattr(self, field):
                        raise ValueError('Strength record value or strength role differs')
            else:
                for name in ('part', 'material_family', 'temperature_unit', 'material_covered'):
                    if name not in row or row[name] != getattr(self, name):
                        raise ValueError('Coverage record differs from declared material conditions')
                    if name != 'material_covered':
                        _text(row[name], 'record ' + name)
                if row['material_covered'] is not None and type(row['material_covered']) is not bool:
                    raise ValueError('Coverage record requires bool or unresolved None')
                if _exact(row.get('design_temperature')) != self.design_temperature:
                    raise ValueError('Coverage record design temperature differs')
                if not isinstance(row.get('embrittlement_range'), (tuple, list)) or tuple(map(_exact, row['embrittlement_range'])) != self.embrittlement_range:
                    raise ValueError('Coverage record temperature range differs')
            references.append(SourceSnapshot(row))
        required = {PerformanceEvidenceRole.SPECIFIED_MINIMA, PerformanceEvidenceRole.COVERAGE}
        if measured[0] is not None:
            required.add(PerformanceEvidenceRole.MEASURED_STRENGTHS)
        elif PerformanceEvidenceRole.MEASURED_STRENGTHS in roles:
            raise ValueError('A measured record requires explicitly measured strengths')
        if not required <= roles:
            raise ValueError('Required performance evidence role is missing')
        object.__setattr__(self, 'record_refs', tuple(references))

    @property
    def table_label(self):
        return 'IX-5A' if self.part == 'PL' else 'IX-5B' if self.material_family == 'carbon_steel' else 'IX-5C'

    @property
    def pending(self):
        pending = ['material_record_authority_not_authenticated', 'material_coverage_not_authenticated', 'engineering_approval_not_evaluated']
        if self.material_covered is None:
            pending.append('material_coverage_not_declared')
        if self.grade is None:
            pending.append('material_grade_not_declared')
        if self.measured_tensile_ksi is None:
            pending.append('measured_strengths_not_supplied')
        return tuple(pending)

def bind_inputs(binding, table_label, *, part, design_temperature, temperature_unit, embrittlement_range=None, material_covered=None, tensile_ksi=None, yield_ksi=None, design_pressure_psig=None):
    if type(binding) is not PerformanceMaterialBinding:
        raise ValueError('performance_binding requires PerformanceMaterialBinding')
    for name, value in (('table_label', table_label), ('part', part), ('temperature_unit', temperature_unit)):
        _text(value, name)
    if table_label != binding.table_label or part != binding.part or temperature_unit != binding.temperature_unit:
        raise ValueError('Performance table/part/temperature unit differs from the binding')
    if _exact(design_temperature) != binding.design_temperature:
        raise ValueError('Performance design temperature differs from the binding')
    if embrittlement_range is not None and (not isinstance(embrittlement_range, (tuple, list)) or tuple(map(_exact, embrittlement_range)) != binding.embrittlement_range):
        raise ValueError('Performance temperature range differs from the binding')
    if material_covered is not None and (type(material_covered) is not bool or material_covered is not binding.material_covered):
        raise ValueError('Covered material declaration differs from the binding')
    values = dict(tensile_ksi=binding.specified_minimum_tensile_ksi, yield_ksi=binding.specified_minimum_yield_ksi, design_pressure_psig=binding.design_pressure_psig)
    for name, value in (('tensile_ksi', tensile_ksi), ('yield_ksi', yield_ksi), ('design_pressure_psig', design_pressure_psig)):
        if value is not None and _exact(value) != values[name]:
            raise ValueError('Performance lookup input differs from bound ' + name)
    return dict(values, embrittlement_range=binding.embrittlement_range, material_covered=binding.material_covered)
_TABLES = _piping_reference('b3112.performance_binding:211:10')

class ValidatedPerformanceSource:
    """Own all three verified-reader tables and bind their use to one material."""
    __slots__ = ('_binding', '_tables', '_release', '_metadata')

    def __init__(self, source, binding):
        from .snapshot import Snapshot
        from .pl371_pressure import validate_performance_table, PerformanceTableSchemaError
        if type(binding) is not PerformanceMaterialBinding:
            raise ValueError('Explicit performance material binding is required')
        if not isinstance(source, Snapshot) or source.verified_catalog_sha256 is None:
            raise ValueError('Bound performance lookup requires a verified Snapshot')
        release = dict(edition=source.edition, document_sha256=source.sha256, catalog_sha256=source.verified_catalog_sha256, staging_sha256=source.verified_staging_sha256)
        if _release(release) != dict(binding.source_release):
            raise ValueError('Performance source and material binding releases differ')
        self._binding = deepcopy(binding)
        tables = {}
        summaries = []
        for label, (axes, upper, caps, first, symbol) in _TABLES.items():
            try:
                table = validate_performance_table(source.material_performance_table(label), label)

                def check(condition, path, actual):
                    if not condition:
                        raise PerformanceTableSchemaError(label, path, 'does not match the B31.12-2014 IX-5 schema', actual)
                check(len(table['strength_rows']) == 4, 'strength_rows', len(table['strength_rows']))
                check(tuple((Fraction(a['value']) for a in table['pressure_axis_psig'])) == axes, 'pressure_axis_psig', table['pressure_axis_psig'])
                check(table['pressure_axis_psig'][0]['relation'] == first, 'pressure_axis_psig[0].relation', table['pressure_axis_psig'][0]['relation'])
                check(table.get('factor_symbol') == symbol, 'factor_symbol', table.get('factor_symbol'))
                for index, row in enumerate(table['strength_rows']):
                    check(row['tensile_ksi']['lower_exclusive'] == (None if index == 0 else upper[index - 1]) and Fraction(row['tensile_ksi']['upper_inclusive']) == upper[index] and (Fraction(row['yield_ksi']['upper_inclusive']) == caps[index]), f'strength_rows[{index}]', row)
                    check(all((cell['value'] is not None for cell in row['factors'])), f'strength_rows[{index}].factors', row['factors'])
            except PerformanceTableSchemaError as error:
                payload = dict(error.context)
                payload.update(inputs=self.lookup_inputs, source={**dict(payload['source']), 'declared_release': release, 'material_binding': binding})
                error.context = SourceSnapshot(payload)
                raise
            tables[label] = table
            summaries.append(dict(table_label=label, table_sha256=provenance_sha256(table), rows=4, cells=sum((len(row['factors']) for row in table['strength_rows'])), pressure_axis_psig=table['pressure_axis_psig']))
        after = dict(edition=source.edition, document_sha256=source.sha256, catalog_sha256=source.verified_catalog_sha256, staging_sha256=source.verified_staging_sha256)
        if after != release:
            raise ValueError('Performance source identity changed while reading the tables')
        self._tables = SourceSnapshot(tables)
        self._release = SourceSnapshot(release)
        self._metadata = SourceSnapshot(dict(schema='b3112.performance-source/1', source_release=release, binding_sha256=binding.provenance_sha256, tables=tuple(summaries), unit_basis={'strength': 'ksi', 'pressure': 'psig', 'temperature': binding.temperature_unit}, source_access='verified_catalog_snapshot', record_authority='not_authenticated', engineering_approval='not_evaluated'))

    @property
    def binding(self):
        return self._binding

    @property
    def lookup_inputs(self):
        return dict(tensile_ksi=self.binding.specified_minimum_tensile_ksi, yield_ksi=self.binding.specified_minimum_yield_ksi, design_pressure_psig=self.binding.design_pressure_psig)

    @property
    def metadata(self):
        return deepcopy(dict(self._metadata))

    @property
    def edition(self):
        return self._release['edition']

    @property
    def sha256(self):
        return self._release['document_sha256']

    @property
    def verified_catalog_sha256(self):
        return self._release['catalog_sha256']

    @property
    def verified_staging_sha256(self):
        return self._release['staging_sha256']

    def validate_lookup(self, table_label, tensile, yield_strength, pressure):
        tensile, yield_strength, pressure = map(_exact, (tensile, yield_strength, pressure))
        if table_label != self.binding.table_label or (tensile, yield_strength, pressure) != tuple(self.lookup_inputs.values()):
            raise ValueError('Lookup table or exact strengths/pressure differs from bound material')
        low, high = self.binding.embrittlement_range
        if self.binding.material_covered is not True or not low <= self.binding.design_temperature <= high:
            raise ValueError('Material applicability is unresolved or requires a fallback')

    def material_performance_table(self, table_label):
        if table_label != self.binding.table_label:
            raise ValueError(_piping_reference_rc3('rc3:b3112.performance_binding:299:29'))
        table = deepcopy(dict(self._tables[table_label]))
        table['performance_binding'] = self.binding
        table['performance_source'] = self.metadata
        for row in table['strength_rows']:
            row['performance_binding'] = self.binding
            row['performance_source'] = self.metadata
        return table

def validate_stored_case(case, release, project_id):
    wrapper = case.get('wrapper')
    if wrapper not in ('review_material_performance', 'review_pipeline_performance_factor'):
        return
    inputs = case['inputs'] if wrapper == 'review_material_performance' else case['inputs'].get('table_inputs')
    result = case.get('result')
    result = result.get('review') if wrapper == 'review_pipeline_performance_factor' and isinstance(result, Mapping) else result
    supplied = inputs.get('performance_binding') if isinstance(inputs, Mapping) else None
    reported = result.get('performance_binding') if isinstance(result, Mapping) else None
    if supplied is None and reported is None:
        basis = result.get('basis') if isinstance(result, Mapping) else None
        row = getattr(basis, 'source_row', None)
        if isinstance(result, Mapping) and 'performance_source' in result or (isinstance(row, Mapping) and ('performance_binding' in row or 'performance_source' in row)):
            raise ValueError('Performance provider claims require an explicit input material binding')
        return
    if type(supplied) is not PerformanceMaterialBinding or type(reported) is not PerformanceMaterialBinding:
        raise ValueError('Stored performance input/result binding is missing or has the wrong type')
    if supplied.project_id != project_id or dict(supplied.source_release) != _release(release) or (not supplied.same_provenance(reported)):
        raise ValueError('Stored performance project/release/material binding differs')
    normalized = bind_inputs(supplied, supplied.table_label, part=inputs.get('part', 'PL' if wrapper == 'review_pipeline_performance_factor' else None), design_temperature=inputs.get('design_temperature'), temperature_unit=inputs.get('temperature_unit'), **{name: inputs.get(name) for name in _piping_reference('b3112.performance_binding:333:45')})
    if wrapper == 'review_material_performance':
        selector = inputs.get('table_label', case['args'][0] if case['args'] else None)
        if selector != supplied.table_label:
            raise ValueError('Stored requested performance table differs')
    metadata = result.get('performance_source')
    if not isinstance(metadata, Mapping) or any((type(metadata.get(name)) is not str for name in ('schema', 'binding_sha256', 'record_authority', 'engineering_approval', 'source_access'))) or metadata.get('schema') != 'b3112.performance-source/1' or (metadata.get('binding_sha256') != supplied.provenance_sha256):
        raise ValueError('Stored performance provider metadata differs')
    if _release(metadata.get('source_release', {})) != dict(supplied.source_release) or metadata.get('record_authority') != 'not_authenticated' or metadata.get('engineering_approval') != 'not_evaluated' or (metadata.get('source_access') != 'verified_catalog_snapshot') or (metadata.get('unit_basis') != {'strength': 'ksi', 'pressure': 'psig', 'temperature': supplied.temperature_unit}) or any((type(v) is not str for v in metadata['unit_basis'].values())):
        raise ValueError('Stored performance source identity or authority claim differs')
    tables = metadata.get('tables')
    if not isinstance(tables, (tuple, list)) or len(tables) != 3 or {t.get('table_label') for t in tables if isinstance(t, Mapping)} != set(_TABLES):
        raise ValueError('Stored performance source requires all three table summaries')
    for table in tables:
        if table.get('rows') != 4 or table.get('cells') != 4 * len(_TABLES[table['table_label']][0]) or type(table.get('table_sha256')) is not str or (re.fullmatch('[0-9a-f]{64}', table['table_sha256']) is None):
            raise ValueError('Stored performance table summary is invalid')
        axes = table.get('pressure_axis_psig')
        try:
            valid = isinstance(axes, (tuple, list)) and tuple((Fraction(a['value']) for a in axes)) == _TABLES[table['table_label']][0] and all((a['relation'] == (_TABLES[table['table_label']][3] if i == 0 else 'eq') for i, a in enumerate(axes)))
        except (ValueError, TypeError, KeyError, ZeroDivisionError, OverflowError):
            valid = False
        if not valid:
            raise ValueError('Stored performance provider pressure axes differ')
    basis = result.get('basis')
    low_temperature, high_temperature = supplied.embrittlement_range
    scope_status = 'fallback_review_required' if supplied.material_covered is False or not low_temperature <= supplied.design_temperature <= high_temperature else 'evidence_required' if supplied.material_covered is None else 'table_conditions_met'
    if basis is None:
        if scope_status != 'table_conditions_met':
            if result.get('status') != scope_status:
                raise ValueError('Stored unresolved performance applicability differs')
        else:
            from .errors import ErrorEnvelope, NativeTableFailure
            error = result.get('lookup_error')
            native = error.context.get('native_table_failure') if isinstance(error, ErrorEnvelope) else None
            if not isinstance(native, NativeTableFailure) or native.code != 'PERFORMANCE_TABLE_RANGE' or result.get('status') != native.reason or (native.table_label != supplied.table_label) or (dict(native.inputs) != {k: normalized[k] for k in ('tensile_ksi', 'yield_ksi', 'design_pressure_psig')}):
                raise ValueError('Stored performance range failure differs or lacks native evidence')
            table = native.source.get('table')
            bound = table.get('performance_binding') if isinstance(table, Mapping) else None
            if type(bound) is not PerformanceMaterialBinding or not supplied.same_provenance(bound):
                raise ValueError('Stored performance range failure material binding differs')
    if basis is not None:
        from .pl371_pressure import PipelinePerformanceBasis, validate_performance_table
        if type(basis) is not PipelinePerformanceBasis or basis.table_label != supplied.table_label:
            raise ValueError('Stored performance basis table/type differs')
        bound = basis.source_row.get('performance_binding')
        if type(bound) is not PerformanceMaterialBinding or not supplied.same_provenance(bound) or provenance_sha256(basis.source_row.get('performance_source')) != provenance_sha256(metadata):
            raise ValueError('Stored basis material/lot/provider binding differs')
        if result.get('status') != 'table_conditions_met' or supplied.material_covered is not True or (not supplied.embrittlement_range[0] <= supplied.design_temperature <= supplied.embrittlement_range[1]):
            raise ValueError('Stored factor contradicts applicability')
        selected = next((t for t in tables if t['table_label'] == basis.table_label))
        axes = selected.get('pressure_axis_psig')
        if not isinstance(axes, (list, tuple)) or tuple((Fraction(p['value']) for p in axes)) != _TABLES[basis.table_label][0] or axes[0]['relation'] != _TABLES[basis.table_label][3]:
            raise ValueError('Stored source pressure axis differs')
        validate_performance_table(dict(table_label=basis.table_label, pdf_page=basis.pdf_page, pressure_axis_psig=axes, strength_rows=[basis.source_row]), basis.table_label)
        row = basis.source_row
        tensile = supplied.specified_minimum_tensile_ksi
        lower = row['tensile_ksi']['lower_exclusive']
        if lower is not None and tensile <= Fraction(lower) or tensile > Fraction(row['tensile_ksi']['upper_inclusive']) or supplied.specified_minimum_yield_ksi > Fraction(row['yield_ksi']['upper_inclusive']):
            raise ValueError('Stored source strength row does not cover bound minima')
        points = basis.source_points
        for axis, cell in points:
            matches = [i for i, a in enumerate(axes) if provenance_sha256(a) == provenance_sha256(axis)]
            if len(matches) != 1 or provenance_sha256(row['factors'][matches[0]]) != provenance_sha256(cell):
                raise ValueError(_piping_reference_rc3('rc3:b3112.performance_binding:406:33'))
        pressure = normalized['design_pressure_psig']
        if len(points) == 1:
            axis, cell = points[0]
            upper = Fraction(axis['value'])
            if basis.interpolation_fraction is not None or not (pressure == upper or (axis['relation'] == 'le' and pressure < upper)):
                raise ValueError('Stored factor point does not cover the bound pressure')
            expected = Fraction(cell['value'])
        elif len(points) == 2:
            (left, a), (right, b) = points
            low, high = (Fraction(left['value']), Fraction(right['value']))
            if not low < pressure < high or basis.interpolation_fraction != (pressure - low) / (high - low):
                raise ValueError('Stored performance interpolation binding differs')
            expected = Fraction(a['value']) + (Fraction(b['value']) - Fraction(a['value'])) * ((pressure - low) / (high - low))
        else:
            raise ValueError('Stored performance point inventory differs')
        if basis.value != expected or not 0 < basis.value <= 1:
            raise ValueError('Stored factor differs from its bound exact source points')

def request_binding(wrapper, inputs, *, project_id, resolved=False, target_id=None, source_release=None, unit_basis=None):
    if wrapper not in ('review_material_performance', 'review_pipeline_performance_factor'):
        return
    from .api import ResultRef
    values = inputs if wrapper == 'review_material_performance' else inputs.get('table_inputs')
    if not resolved and isinstance(values, ResultRef):
        return
    if not isinstance(values, Mapping):
        return
    binding = values.get('performance_binding')
    if binding is None or (not resolved and isinstance(binding, ResultRef)):
        return
    if type(binding) is not PerformanceMaterialBinding or binding.project_id != project_id:
        raise ValueError('Performance material binding belongs to another project or has the wrong type')
    if target_id is not None and binding.target_id != target_id:
        raise ValueError('Performance material binding belongs to another target')
    if source_release is not None and dict(binding.source_release) != _release(source_release):
        raise ValueError('Performance material binding belongs to another source release')
    if unit_basis is not None:
        expected = {'strength': 'ksi', 'pressure': 'psig', 'temperature': binding.temperature_unit}
        if not isinstance(unit_basis, Mapping) or any((type(unit_basis.get(k)) is not str or unit_basis[k] != v for k, v in expected.items())):
            raise ValueError('Performance binding and application native query units differ')

def performance_pending(result):
    if not isinstance(result, Mapping):
        return ()
    binding = result.get('performance_binding')
    nested = result.get('review')
    if binding is None and isinstance(nested, Mapping):
        binding = nested.get('performance_binding')
    return binding.pending if type(binding) is PerformanceMaterialBinding else ()
