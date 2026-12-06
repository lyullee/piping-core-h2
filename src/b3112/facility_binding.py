"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
import math
import re
from .pl25_thermal import _exact as _native_exact
from .provenance import SourceSnapshot, ProvenanceIdentity, owned_record, provenance_sha256
from .report_store import validate_release
FACILITIES = _piping_reference('b3112.facility_binding:18:11')
TABLES = ('PL-3.7.1-1', 'PL-3.7.1-2', 'PL-3.7.1-5', 'PL-3.7.1-6')

def _text(value, name):
    if type(value) is not str or not value or value != value.strip():
        raise ValueError(name + ' requires canonical nonempty text')

def _exact(value):
    if isinstance(value, Enum):
        raise ValueError('A factor cannot be a foreign Enum')
    return _native_exact(value)

def _factor(value):
    result = _exact(value)
    if not 0 < result <= 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.facility_binding:32:40'))
    return result

def _release(value):
    if isinstance(value, Mapping) and any((type(key) is not str for key in value)):
        raise ValueError('Release identity keys require literal strings')
    result = validate_release(value)
    if any((v is not None and type(v) is not str for v in result.values())):
        raise ValueError('Release identity fields require literal strings')
    return {k: result.get(k) for k in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

def _boolean(value, name):
    if value is not None and type(value) is not bool:
        raise ValueError(name + ' requires bool or unresolved None')

def _digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None

@owned_record
@dataclass(frozen=True)
class FacilityDesignBinding(ProvenanceIdentity):
    project_id: str
    target_id: str
    facility_id: str
    facility_kind: str
    option: str
    location_class: int
    division: int | None
    source_release: Mapping
    pl332_applies: bool | None
    special_limits_complete: bool | None
    special_limits: tuple[Mapping, ...]
    record_refs: tuple[Mapping, ...]
    basic_table_label: str | None = None
    design_factor_unit: str = 'dimensionless'
    schema: str = 'b3112.facility-design/1'
    record_authority: str = 'not_authenticated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        for name in ('project_id', 'target_id', 'facility_id', 'facility_kind', 'option'):
            _text(getattr(self, name), name)
        if self.facility_kind not in FACILITIES or self.option not in ('A', 'B'):
            raise ValueError('Unknown facility kind or Option')
        if type(self.location_class) is not int or not 1 <= self.location_class <= 4:
            raise ValueError('Declare the resolved design Class 1 through 4')
        if self.division != (2 if self.location_class == 1 else None) or (self.location_class == 1 and type(self.division) is not int):
            raise ValueError('Resolved Class 1 requires Division 2; other classes have no division')
        for name in ('pl332_applies', 'special_limits_complete'):
            _boolean(getattr(self, name), name)
        if self.pl332_applies is True and self.location_class != 4:
            raise ValueError('Resolve PL-3.3.2 to design Class 4 before binding the factor lookup')
        expected = _piping_reference('b3112.facility_binding:78:17')
        if any((type(getattr(self, k)) is not str or getattr(self, k) != v for k, v in expected.items())):
            raise ValueError('Unsupported facility schema, unit, or authority claim')
        object.__setattr__(self, 'source_release', SourceSnapshot(_release(self.source_release)))
        label = self.basic_table_label
        if label is None:
            label = 'PL-3.7.1-1' if self.option == 'A' else 'PL-3.7.1-2'
        if type(label) is not str or label not in (('PL-3.7.1-1',) if self.option == 'A' else TABLES[:2]):
            raise ValueError('Basic table conflicts with the selected Option')
        object.__setattr__(self, 'basic_table_label', label)
        if not isinstance(self.special_limits, (list, tuple)):
            raise ValueError('Declare an explicit special-limit inventory')
        limits = []
        seen = set()
        for item in self.special_limits:
            if not isinstance(item, Mapping):
                raise ValueError('Special limit requires a mapping')
            row = dict(item)
            for name in ('limit_id', 'rule_reference'):
                _text(row.get(name), name)
            if type(row.get('unit', 'dimensionless')) is not str or row.get('unit', 'dimensionless') != 'dimensionless':
                raise ValueError('Special F limits are dimensionless')
            row['unit'] = 'dimensionless'
            if row['limit_id'] in seen:
                raise ValueError('Duplicate special-limit identity')
            seen.add(row['limit_id'])
            row['maximum_factor'] = _factor(row.get('maximum_factor'))
            reference = _record(row.get('record_ref'), self)
            if type(reference.get('role')) is not str or reference.get('role') != 'special_limit' or reference.get('limit_id') != row['limit_id']:
                raise ValueError('Special-limit record role or identity differs')
            if type(reference.get('limit_id')) is not str or type(reference.get('unit', 'dimensionless')) is not str or reference.get('unit', 'dimensionless') != 'dimensionless':
                raise ValueError('Special-limit record identity/unit differs')
            if type(reference.get('rule_reference')) is not str or reference['rule_reference'] != row['rule_reference'] or _factor(reference.get('maximum_factor')) != row['maximum_factor']:
                raise ValueError('Special-limit record value or rule differs')
            row['record_ref'] = SourceSnapshot(reference)
            limits.append(SourceSnapshot(row))
        object.__setattr__(self, 'special_limits', tuple(limits))
        if not isinstance(self.record_refs, (list, tuple)):
            raise ValueError('Facility evidence requires three explicit role references')
        roles = {}
        for item in self.record_refs:
            row = _record(item, self)
            role = row.get('role')
            if type(role) is not str or role not in ('facility_classification', 'pl332_applicability', 'special_limits_inventory') or role in roles:
                raise ValueError('Missing, foreign, or duplicate facility reference role')
            if role == 'facility_classification':
                if row.get('classification_scope') != 'resolved_design_class' or type(row.get('classification_scope')) is not str:
                    raise ValueError('Classification reference must identify the resolved design-class role')
            elif role == 'pl332_applicability':
                if row.get('rule_reference') != 'PL-3.3.2' or type(row.get('rule_reference')) is not str or 'pl332_applies' not in row or (row['pl332_applies'] is not self.pl332_applies):
                    raise ValueError('PL-3.3.2 record differs')
            else:
                if 'special_limits_complete' not in row or row['special_limits_complete'] is not self.special_limits_complete:
                    raise ValueError('Special-limit completeness reference differs')
                supplied = row.get('limits')
                if not isinstance(supplied, (tuple, list)) or len(supplied) != len(limits):
                    raise ValueError('Special-limit inventory record is incomplete')
                for declared, limit in zip(supplied, limits, strict=True):
                    if not isinstance(declared, Mapping) or type(declared.get('limit_id')) is not str or declared['limit_id'] != limit['limit_id'] or (type(declared.get('rule_reference')) is not str) or (declared['rule_reference'] != limit['rule_reference']) or (_factor(declared.get('maximum_factor')) != limit['maximum_factor']) or (not _digest(declared.get('record_sha256'))) or (declared['record_sha256'] != limit['record_ref']['sha256']):
                        raise ValueError('Special-limit inventory entry differs')
            roles[role] = SourceSnapshot(row)
        if set(roles) != {'facility_classification', 'pl332_applicability', 'special_limits_inventory'}:
            raise ValueError('Required facility reference role missing')
        object.__setattr__(self, 'record_refs', tuple((roles[r] for r in sorted(roles))))

    @property
    def facility_table_label(self):
        return 'PL-3.7.1-5' if self.option == 'A' else 'PL-3.7.1-6'

    @property
    def status(self):
        if self.pl332_applies is None:
            return 'classification_evidence_required'
        if self.special_limits_complete is not True:
            return 'special_limits_evidence_required'
        return 'declared_factor_inputs_resolved'

    @property
    def pending(self):
        return ('facility_record_authority_not_authenticated', 'actual_site_classification_not_authenticated', 'special_limit_authority_not_authenticated', 'engineering_approval_not_evaluated') + (() if self.status == 'declared_factor_inputs_resolved' else (self.status,))

def _record(value, binding):
    if not isinstance(value, Mapping):
        raise ValueError('Facility record requires a mapping')
    row = dict(value)
    _text(row.get('uri'), 'record URI')
    if not _digest(row.get('sha256')):
        raise ValueError('Facility record requires SHA256')
    for name in _piping_reference('b3112.facility_binding:149:16'):
        expected = getattr(binding, name)
        if name not in row or type(row[name]) is not type(expected) or row[name] != expected:
            raise ValueError('Facility record target/class/Option identity differs')
    if _release(row.get('source_release')) != dict(binding.source_release):
        raise ValueError('Facility record release differs')
    for name, expected in (('record_authority', 'not_authenticated'), ('engineering_approval', 'not_evaluated')):
        if name in row and (type(row[name]) is not str or row[name] != expected):
            raise ValueError('Unsupported record authority claim')
    return row

def _positioned(word):
    if not isinstance(word, Mapping) or type(word.get('text')) is not str or (not word['text']) or (type(word.get('ordinal')) is not int) or (word['ordinal'] < 0):
        raise ValueError('Qualified factor source requires positioned text words')
    for name in ('x0', 'x1', 'top', 'bottom'):
        value = word.get(name)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError('Qualified source word coordinate is invalid')
    if not word['x0'] < word['x1'] or not word['top'] < word['bottom']:
        raise ValueError('Qualified source word bounds are invalid')

def _qualified_rows(rows, label):
    from .pl371_pressure import _design_factor_rows
    rows = _design_factor_rows(rows, label)
    facility = label in TABLES[2:]
    ids = FACILITIES if facility else tuple(range(1, 5))
    key = 'facility' if facility else 'location_class'
    if tuple((r[key] for r in rows)) != ids:
        raise ValueError('Qualified design source requires its complete ordered row inventory')
    for row in rows:
        _qualified_row(row, label)
    return rows

def _qualified_row(row, label):
    if not {'option', 'pdf_page', 'option_heading_words', 'source_words'} <= row.keys():
        raise ValueError('Qualified design source metadata is incomplete')
    if not isinstance(row['source_words'], (list, tuple)) or not row['source_words']:
        raise ValueError('Qualified source row words missing')
    for word in row['option_heading_words']:
        _positioned(word)
    for word in row['source_words']:
        _positioned(word)
    if label in TABLES[2:]:
        if row.get('factor_cells') is None or len(row['source_words']) < 4:
            raise ValueError('Qualified facility source requires all four cells and source points')
        for cell in row['factor_cells']:
            if not {'division', 'class_heading_words', 'source_word'} <= cell.keys():
                raise ValueError('Qualified facility cell evidence is incomplete')
            if not cell['class_heading_words']:
                raise ValueError('Qualified class heading missing')
            for word in cell['class_heading_words']:
                _positioned(word)
            _positioned(cell['source_word'])
            if cell['source_word'] != row['source_words'][-4:][cell['location_class'] - 1]:
                raise ValueError('Qualified facility cell source point differs from its printed column')
    else:
        if 'division' not in row:
            raise ValueError('Qualified basic source division declaration missing')
        expected = 'LocationClass' + str(row['location_class']) + (',Division2' if row['location_class'] == 1 else '')
        if row['source_words'][0]['text'] != expected:
            raise ValueError('Qualified basic row heading differs from its design class')

class ValidatedFacilitySource:
    """Own both complete facility tables and both basic tables from one release."""
    __slots__ = ('_binding', '_rows', '_release', '_metadata')

    def __init__(self, source, binding):
        from .snapshot import Snapshot
        if type(binding) is not FacilityDesignBinding:
            raise ValueError('An explicit FacilityDesignBinding is required')
        if not isinstance(source, Snapshot) or source.verified_catalog_sha256 is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.facility_binding:203:102'))
        release = _source_release(source)
        if release != dict(binding.source_release):
            raise ValueError('Facility and source releases differ')
        self._binding = deepcopy(binding)
        self._release = SourceSnapshot(release)
        data = {}
        summaries = []
        for label in TABLES:
            rows = _qualified_rows(source.pl371_facility_factors(label) if label in TABLES[2:] else source.pl371_design_factors(label), label)
            data[label] = rows
            key = 'facility' if label in TABLES[2:] else 'location_class'
            inventory = {str(r[key]): provenance_sha256(r) for r in rows}
            summaries.append(dict(table_label=label, rows=len(rows), cells=4 * len(rows) if label in TABLES[2:] else len(rows), row_sha256=inventory, inventory_sha256=provenance_sha256(inventory), table_sha256=provenance_sha256(rows)))
        if _source_release(source) != release:
            raise ValueError('Facility source identity changed during the read')
        self._rows = SourceSnapshot(data)
        self._metadata = SourceSnapshot(dict(schema='b3112.facility-source/1', source_release=release, binding_sha256=binding.provenance_sha256, tables=tuple(summaries), source_access='verified_catalog_snapshot', unit_basis={'design_factor': 'dimensionless'}, class_role='resolved_design_class', record_authority='not_authenticated', engineering_approval='not_evaluated'))

    @property
    def binding(self):
        return self._binding

    @property
    def metadata(self):
        return deepcopy(dict(self._metadata))

    def pl371_facility_factors(self, label):
        if label != self.binding.facility_table_label:
            raise ValueError('Facility table differs from the binding')
        return self._rows[label]

    def pl371_design_factors(self, label):
        if label != self.binding.basic_table_label:
            raise ValueError('Basic table differs from the binding')
        return self._rows[label]

def _source_release(source):
    return _release(dict(edition=source.edition, document_sha256=source.sha256, catalog_sha256=source.verified_catalog_sha256, staging_sha256=source.verified_staging_sha256))

@owned_record
@dataclass(frozen=True)
class FacilityDesignReview(ProvenanceIdentity):
    binding: FacilityDesignBinding
    basic_basis: object
    facility_basis: object
    source_metadata: Mapping
    value: Fraction | None
    status: str
    governing_limits: tuple[Mapping, ...]

    def __post_init__(self):
        object.__setattr__(self, 'source_metadata', SourceSnapshot(self.source_metadata))
        object.__setattr__(self, 'governing_limits', tuple((SourceSnapshot(r) for r in self.governing_limits)))
        if self.value is not None:
            object.__setattr__(self, 'value', _factor(self.value))
        validate_review(self)

    @property
    def pending(self):
        return self.binding.pending

    @property
    def tabulated_upper_bound(self):
        return min(self.basic_basis.value, self.facility_basis.value)

def _limits(binding, basic, facility):
    result = [dict(kind='basic_table', table_label=binding.basic_table_label, maximum_factor=basic.value, source_sha256=basic.provenance_sha256), dict(kind='facility_table', table_label=binding.facility_table_label, maximum_factor=facility.value, source_sha256=facility.provenance_sha256)]
    result.extend((dict(kind='special_limit', limit_id=r['limit_id'], rule_reference=r['rule_reference'], maximum_factor=r['maximum_factor'], source_sha256=r['record_ref']['sha256']) for r in binding.special_limits))
    return tuple(result)

def validate_review(review):
    from .pl371_pressure import DesignFactorBasis, _design_factor_rows
    binding = review.binding
    if type(binding) is not FacilityDesignBinding or type(review.basic_basis) is not DesignFactorBasis or type(review.facility_basis) is not DesignFactorBasis:
        raise ValueError('Bound facility review requires typed binding and original factor bases')
    metadata = review.source_metadata
    expected = {'schema': 'b3112.facility-source/1', 'binding_sha256': binding.provenance_sha256, 'source_access': 'verified_catalog_snapshot', 'class_role': 'resolved_design_class', 'record_authority': 'not_authenticated', 'engineering_approval': 'not_evaluated'}
    if any((type(metadata.get(k)) is not str or metadata[k] != v for k, v in expected.items())):
        raise ValueError('Bound facility source schema/identity/authority differs')
    if _release(metadata.get('source_release')) != dict(binding.source_release):
        raise ValueError('Bound factor source release differs')
    if metadata.get('unit_basis') != {'design_factor': 'dimensionless'} or type(metadata['unit_basis'].get('design_factor')) is not str:
        raise ValueError('Bound factor unit basis differs')
    tables = metadata.get('tables')
    if not isinstance(tables, (tuple, list)) or len(tables) != 4 or any((not isinstance(t, Mapping) for t in tables)):
        raise ValueError('Complete design table summaries required')
    if any((type(t.get('table_label')) is not str for t in tables)) or tuple((t.get('table_label') for t in tables)) != TABLES:
        raise ValueError('Design table inventory differs')
    for table in tables:
        label = table['table_label']
        facility = label in TABLES[2:]
        keys = set(FACILITIES) if facility else _piping_reference('b3112.facility_binding:285:102')
        inventory = table.get('row_sha256')
        if type(table.get('rows')) is not int or table['rows'] != (15 if facility else 4) or type(table.get('cells')) is not int or (table['cells'] != (60 if facility else 4)) or (not isinstance(inventory, Mapping)) or (set(inventory) != keys) or any((type(k) is not str for k in inventory)) or (not all((_digest(d) for d in inventory.values()))) or (table.get('inventory_sha256') != provenance_sha256(inventory)) or (not _digest(table.get('table_sha256'))):
            raise ValueError('Design table summary is incomplete or invalid')
    for basis, label, facility in ((review.basic_basis, binding.basic_table_label, False), (review.facility_basis, binding.facility_table_label, True)):
        row = basis.source_row
        _design_factor_rows([row], label)
        _qualified_row(row, label)
        selected = str(binding.facility_kind if facility else binding.location_class)
        summary = next((t for t in tables if t['table_label'] == label))
        if provenance_sha256(row) != summary['row_sha256'][selected]:
            raise ValueError('Selected factor row differs from provider inventory')
        if not {'option', 'pdf_page', 'option_heading_words', 'source_words'} <= row.keys() or row.get('table_label') != label or basis.source_word is None:
            raise ValueError('Selected bound factor source evidence missing')
        _positioned(basis.source_word)
        if facility:
            if row.get('facility') != binding.facility_kind or row.get('factor_cells') is None:
                raise ValueError('Selected facility differs')
            cell = basis.source_cell
            if cell is None or cell['location_class'] != binding.location_class or cell.get('division') != binding.division:
                raise ValueError('Selected bound facility class/division differs')
            value = _factor(Fraction(cell['factor']))
        else:
            if row.get('location_class') != binding.location_class or row.get('division') != binding.division or basis.source_word != row['source_words'][-1]:
                raise ValueError('Selected basic factor class/division/source point differs')
            value = _factor(Fraction(row['factor']))
        if _factor(basis.value) != value:
            raise ValueError('Factor basis value differs from its selected source')
    limits = _limits(binding, review.basic_basis, review.facility_basis)
    value = min((r['maximum_factor'] for r in limits)) if binding.status == 'declared_factor_inputs_resolved' else None
    if type(review.status) is not str or review.status != binding.status or (review.value is not None and _factor(review.value) != value) or ((review.value is None) != (value is None)) or (provenance_sha256(review.governing_limits) != provenance_sha256(limits)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.facility_binding:313:25'))

def bound_facility_design(source, *, binding, option=None, facility=None, location_class=None) -> FacilityDesignReview:
    from .pl371_pressure import facility_design_basis, basic_design_basis
    if type(binding) is not FacilityDesignBinding:
        raise ValueError('An explicit FacilityDesignBinding is required')
    if option is None:
        option = binding.option
    if facility is None:
        facility = binding.facility_kind
    if location_class is None:
        location_class = binding.location_class
    _selectors(binding, dict(option=option, facility=facility, location_class=location_class))
    provider = ValidatedFacilitySource(source, binding)
    basic = basic_design_basis(provider, option=binding.option, location_class=binding.location_class, table_label=binding.basic_table_label)
    selected = facility_design_basis(provider, option=option, facility=facility, location_class=location_class)
    limits = _limits(binding, basic, selected)
    value = min((r['maximum_factor'] for r in limits)) if binding.status == 'declared_factor_inputs_resolved' else None
    return FacilityDesignReview(binding, basic, selected, provider.metadata, value, binding.status, limits)

def _selectors(binding, values):
    if type(binding) is not FacilityDesignBinding:
        raise ValueError('facility_binding requires FacilityDesignBinding')
    for field, expected in (('option', binding.option), ('facility', binding.facility_kind), ('location_class', binding.location_class)):
        if type(values.get(field)) is not type(expected) or values[field] != expected:
            raise ValueError('Facility lookup selector differs from bound ' + field)

def _selection(wrapper, inputs, args=(), *, resolved=True):
    from .api import ResultRef
    if wrapper == 'pipeline_facility_design_basis':
        return (inputs, 'direct')
    if wrapper == 'evaluate_pl_pipeline_factor':
        if 'facility_binding' not in inputs:
            return (None, None)
        operation = args[0] if args else inputs.get('operation')
        if operation != 'facility_design':
            raise ValueError('Facility binding requires the facility_design operation')
        return (inputs, 'factor')
    if wrapper == 'evaluate_pl_pipeline_pressure':
        values = inputs.get('design_factor_lookup')
        if not resolved and isinstance(values, ResultRef):
            return (None, None)
        if not isinstance(values, Mapping) or 'facility_binding' not in values:
            return (None, None)
        operation = args[0] if args else inputs.get('operation')
        if operation not in ('design_pressure', 'required_nominal_wall') or values.get('operation') != 'facility_design':
            raise ValueError('Bound design factor requires the pressure/wall facility lookup')
        return (values, 'pressure')
    return (None, None)

def request_binding(wrapper, inputs, args=(), *, project_id, resolved=False, target_id=None, source_release=None, unit_basis=None):
    from .api import ResultRef
    values, _ = _selection(wrapper, inputs, args, resolved=resolved)
    if not isinstance(values, Mapping):
        return
    binding = values.get('facility_binding')
    if binding is None or (not resolved and isinstance(binding, ResultRef)):
        return
    if not resolved and any((isinstance(values.get(k), ResultRef) for k in ('option', 'facility', 'location_class'))):
        if type(binding) is not FacilityDesignBinding:
            raise ValueError('facility_binding requires FacilityDesignBinding')
    else:
        _selectors(binding, values)
    if binding.project_id != project_id:
        raise ValueError('Facility binding belongs to another project')
    if target_id is not None and binding.target_id != target_id:
        raise ValueError('Facility binding belongs to another target')
    if source_release is not None and dict(binding.source_release) != _release(source_release):
        raise ValueError('Facility binding belongs to another release')
    if unit_basis is not None and (not isinstance(unit_basis, Mapping) or type(unit_basis.get('design_factor')) is not str or unit_basis['design_factor'] != 'dimensionless'):
        raise ValueError('Declare the dimensionless design-factor basis in the evaluation context')

def _review(result):
    if isinstance(result, FacilityDesignReview):
        return result
    if isinstance(result, Mapping):
        if isinstance(result.get('review'), FacilityDesignReview):
            return result['review']
        nested = result.get('design_factor_review')
        if isinstance(nested, Mapping) and isinstance(nested.get('review'), FacilityDesignReview):
            return nested['review']
    return None

def facility_pending(result):
    review = _review(result)
    return review.pending if review is not None else ()

def validate_stored_case(case, release, project_id):
    wrapper = case.get('wrapper')
    if wrapper not in ('pipeline_facility_design_basis', 'evaluate_pl_pipeline_factor', 'evaluate_pl_pipeline_pressure'):
        return
    values, mode = _selection(wrapper, case['inputs'], case.get('args', ()))
    binding = values.get('facility_binding') if isinstance(values, Mapping) else None
    result = case.get('result')
    review = _review(result)
    if binding is None:
        if review is not None:
            raise ValueError('A qualified facility result requires its explicit input binding')
        ordinary = result.get('review') if isinstance(result, Mapping) else result
        nested = result.get('design_factor_review') if isinstance(result, Mapping) else None
        if isinstance(nested, Mapping):
            ordinary = nested.get('review')
        row = getattr(ordinary, 'source_row', None)
        metadata = result.get('source_metadata') if isinstance(result, Mapping) else None
        if isinstance(result, Mapping) and ('facility_source' in result or 'facility_binding' in result) or (isinstance(metadata, Mapping) and metadata.get('schema') == 'b3112.facility-source/1') or (isinstance(row, Mapping) and ('facility_source' in row or 'facility_binding' in row)):
            raise ValueError('Unexpected facility qualification claim without a binding')
        return
    request_binding(wrapper, case['inputs'], case.get('args', ()), project_id=project_id, resolved=True, source_release=release)
    if review is None or not binding.same_provenance(review.binding):
        raise ValueError('Stored facility input/result binding differs or is missing')
    validate_review(review)
    if mode == 'pressure':
        numeric = result.get('review')
        if review.value is None:
            if numeric is not None:
                raise ValueError('An unresolved facility factor cannot produce a pressure/wall value')
        elif numeric is not None:
            _validate_pressure(case, result, review)

def _validate_pressure(case, result, review):
    from .pl371_pressure import design_pressure, required_nominal_wall
    inputs = dict(case['inputs'])
    args = tuple(case.get('args', ()))
    operation = args[0] if args else inputs.pop('operation', None)
    args = args[1:] if args else ()
    for name in _piping_reference('b3112.facility_binding:419:16'):
        inputs.pop(name, None)
    inputs['design_factor'] = review.value
    if 'yield_lookup' in result:
        inputs['smys'] = result['yield_lookup']['basis'].value
    if 'joint_lookup' in result:
        inputs['joint_factor'] = result['joint_lookup'].value
    if 'temperature_derating_basis' in result:
        inputs['temperature_factor'] = result['temperature_derating_basis'].value
    if 'performance_review' in result:
        inputs['material_performance_factor'] = result['performance_review']['factor']
    expected = (design_pressure if operation == 'design_pressure' else required_nominal_wall)(*args, **inputs)
    if _exact(result['review']) != expected:
        raise ValueError('Stored pressure/wall result differs from the bound final design factor')
