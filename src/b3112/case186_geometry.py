"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact
from .provenance import SourceSnapshot, ProvenanceIdentity, provenance_sha256

def length_unit(value):
    if type(value) is not str or value not in ('mm', 'in'):
        raise ValueError('Case186 geometry length unit must be mm or in')
    return value

def source_refs(values):
    if not isinstance(values, (tuple, list)):
        raise ValueError('Geometry source refs require an explicit inventory')
    result = []
    for value in values:
        if not isinstance(value, Mapping):
            raise ValueError('Geometry source reference must be a mapping')
        if type(value.get('uri')) is not str or not value['uri'].strip():
            raise ValueError('Geometry source requires URI declaration')
        digest = value.get('sha256')
        if type(digest) is not str or len(digest) != 64 or any((x not in '0123456789abcdef' for x in digest)):
            raise ValueError('Geometry source requires SHA-256')
        result.append(SourceSnapshot(value))
    return tuple(result)

@dataclass(frozen=True)
class WeldGeometry(ProvenanceIdentity):
    unit: str
    weld_body_thickness: Fraction | None = None
    butt_member_thicknesses: tuple[Fraction, Fraction] | None = None
    fillet_throat: Fraction | None = None
    source_references: tuple[Mapping, ...] = ()

    def __post_init__(self):
        from .case186_acceptance import resolve_weld_thickness
        length_unit(self.unit)
        result = resolve_weld_thickness(weld_body_thickness=self.weld_body_thickness, butt_member_thicknesses=self.butt_member_thicknesses, fillet_throat=self.fillet_throat)
        if self.weld_body_thickness is not None:
            object.__setattr__(self, 'weld_body_thickness', result['base_thickness'])
        if self.butt_member_thicknesses is not None:
            object.__setattr__(self, 'butt_member_thicknesses', tuple((_dimension(value, 'butt member thickness') for value in self.butt_member_thicknesses)))
        if self.fillet_throat is not None:
            object.__setattr__(self, 'fillet_throat', result['fillet_throat'])
        object.__setattr__(self, 'source_references', source_refs(self.source_references))

    @property
    def resolved(self):
        from .case186_acceptance import resolve_weld_thickness
        return resolve_weld_thickness(weld_body_thickness=self.weld_body_thickness, butt_member_thicknesses=self.butt_member_thicknesses, fillet_throat=self.fillet_throat)

def indication_values(*, weld_thickness, unit, through_dimension, nearest_surface_separation, flaw_length=None, evaluated_surface_depth=None, physical_wall_thickness=None):
    from .case186_acceptance import classify_single_indication
    length_unit(unit)
    table_t = _dimension(weld_thickness, 'table weld thickness')
    dimension = _dimension(through_dimension, _piping_reference_rc3('rc3:b3112.case186_geometry:64:43'))
    separation = _dimension(nearest_surface_separation, 'nearest surface separation', allow_zero=True)
    length = None if flaw_length is None else _dimension(flaw_length, _piping_reference_rc3('rc3:b3112.case186_geometry:66:67'))
    wall = None if physical_wall_thickness is None else _dimension(physical_wall_thickness, 'physical projection wall thickness')
    if wall is not None and dimension + 2 * separation > wall:
        raise ValueError('Indication dimension and nearest-surface ligaments do not fit the declared physical wall')
    classification = classify_single_indication(through_dimension=dimension, nearest_surface_separation=separation)
    depth = None if evaluated_surface_depth is None else _dimension(evaluated_surface_depth, 'evaluated surface depth')
    if depth is not None:
        if classification['figure_panel'] != 'b':
            raise ValueError('An evaluated surface depth is only used for Fig. 1(b)')
        if wall is not None and depth > wall:
            raise ValueError('Evaluated surface depth exceeds the declared physical wall')
    return dict(weld_thickness=table_t, unit=unit, through_dimension=dimension, nearest_surface_separation=separation, flaw_length=length, evaluated_surface_depth=depth, physical_wall_thickness=wall)

@dataclass(frozen=True)
class IndicationGeometry(ProvenanceIdentity):
    unit: str
    weld_thickness: Fraction
    physical_wall_thickness: Fraction
    through_dimension: Fraction
    nearest_surface_separation: Fraction
    flaw_length: Fraction | None = None
    evaluated_surface_depth: Fraction | None = None
    source_references: tuple[Mapping, ...] = ()

    def __post_init__(self):
        if self.physical_wall_thickness is None:
            raise ValueError('Typed indication geometry requires the physical wall boundary')
        values = indication_values(**{key: getattr(self, key) for key in _piping_reference('b3112.case186_geometry:89:69')})
        for key, value in values.items():
            object.__setattr__(self, key, value)
        object.__setattr__(self, 'source_references', source_refs(self.source_references))

    @property
    def inputs(self):
        return {key: getattr(self, key) for key in _piping_reference('b3112.case186_geometry:95:49')}

@dataclass(frozen=True)
class ProjectedRectangle:
    left: Fraction
    right: Fraction
    near: Fraction
    far: Fraction

    def __post_init__(self):
        left, right = (_exact(self.left), _exact(self.right))
        near = _dimension(self.near, 'near depth', allow_zero=True)
        far = _dimension(self.far, 'far depth')
        if left >= right or near >= far:
            raise ValueError('Invalid projected rectangle bounds')
        for key, value in zip(('left', 'right', 'near', 'far'), (left, right, near, far), strict=True):
            object.__setattr__(self, key, value)

    def __iter__(self):
        return iter((self.left, self.right, self.near, self.far))

@dataclass(frozen=True)
class FlawGroupGeometry(ProvenanceIdentity):
    unit: str
    weld_thickness: Fraction
    physical_wall_thickness: Fraction
    projected_rectangles: tuple[ProjectedRectangle, ...]
    expected_count: int
    source_references: tuple[Mapping, ...] = ()

    def __post_init__(self):
        length_unit(self.unit)
        if type(self.expected_count) is not int or self.expected_count < 1:
            raise ValueError('Expected flaw inventory requires a positive integer')
        table_t = _dimension(self.weld_thickness, 'table weld thickness')
        wall = _dimension(self.physical_wall_thickness, 'physical projection wall')
        rectangles = []
        if not isinstance(self.projected_rectangles, (tuple, list)):
            raise ValueError('Projected geometry requires an explicit rectangle inventory')
        for row in self.projected_rectangles:
            if not isinstance(row, ProjectedRectangle):
                if not isinstance(row, (tuple, list)) or len(row) != 4:
                    raise ValueError('Each projected flaw requires four coordinates')
                row = ProjectedRectangle(*row)
            if row.far > wall:
                raise ValueError(_piping_reference_rc3('rc3:b3112.case186_geometry:135:45'))
            rectangles.append(row)
        if len(rectangles) != self.expected_count:
            raise ValueError('Projected flaw inventory differs from expected_count')
        object.__setattr__(self, 'weld_thickness', table_t)
        object.__setattr__(self, 'physical_wall_thickness', wall)
        object.__setattr__(self, 'projected_rectangles', tuple(rectangles))
        object.__setattr__(self, 'source_references', source_refs(self.source_references))

def resolve_indication_inputs(*, geometry=None, **inputs):
    if geometry is not None:
        if not isinstance(geometry, IndicationGeometry):
            raise ValueError('geometry must be IndicationGeometry')
        if any((value is not None for value in inputs.values())):
            raise ValueError('Typed indication geometry and scalar dimensions are mutually exclusive')
        inputs = geometry.inputs
    values = indication_values(**inputs)
    if values['flaw_length'] is None:
        raise ValueError('Indication review requires flaw length')
    return values

def validate_thin_exception(value, *, weld_thickness=None, unit=None):
    if not isinstance(value, Mapping):
        raise ValueError('Thin-weld evidence must be a mapping')
    if set(value) - {'owner_approval', 'qualification_max_depth'}:
        raise ValueError('Unknown thin-weld evidence field')
    result = dict(value)
    approval = result.get('owner_approval')
    if approval is not None and type(approval) is not bool:
        raise ValueError('Owner approval must be boolean or unknown')
    if result.get('qualification_max_depth') is not None:
        result['qualification_max_depth'] = _dimension(result['qualification_max_depth'], 'qualification maximum flaw depth')
    if weld_thickness is not None and weld_thickness >= (25 if unit == 'mm' else 1):
        raise ValueError("The thin-weld exception applies below Table 2's minimum thickness")
    return result

def validate_surface_evidence(value):
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise ValueError('Surface evidence must be a mapping')
    if set(value) - _piping_reference('b3112.case186_geometry:166:18'):
        raise ValueError('Unknown surface evidence field')
    for name in ('ut_confirms_not_connected', 'procedure_met', 'acceptance_met'):
        if value.get(name) is not None and type(value[name]) is not bool:
            raise ValueError('Surface evidence must be boolean or unknown')
    if value.get('method') is not None and value['method'] not in ('MT', 'PT'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.case186_geometry:172:95'))
    if 'method_evidence' in value:
        if 'procedure_met' in value:
            raise ValueError('Provide method_evidence or procedure_met')
        if value.get('method') not in ('MT', 'PT') or not isinstance(value['method_evidence'], Mapping):
            raise ValueError('Detailed surface evidence requires MT/PT and an evidence mapping')
    return deepcopy(dict(value))

def validate_group_optional_inputs(evaluated_surface_depth, surface_evidence):
    if evaluated_surface_depth is not None:
        _dimension(evaluated_surface_depth, 'evaluated surface depth')
    return validate_surface_evidence(surface_evidence)

def resolve_group_inputs(*, geometry=None, projected_rectangles=None, weld_thickness=None, unit=None, physical_wall_thickness=None, expected_count):
    from .case186_acceptance import flaw_envelope
    if geometry is not None:
        if not isinstance(geometry, FlawGroupGeometry):
            raise ValueError('geometry must be FlawGroupGeometry')
        if any((value is not None for value in (projected_rectangles, weld_thickness, unit, physical_wall_thickness))):
            raise ValueError('Typed group geometry and scalar dimensions are mutually exclusive')
        if geometry.expected_count != expected_count:
            raise ValueError('Geometry count differs from the selected figure example')
        projected_rectangles = geometry.projected_rectangles
        weld_thickness = geometry.weld_thickness
        unit = geometry.unit
        physical_wall_thickness = geometry.physical_wall_thickness
    length_unit(unit)
    table_t = _dimension(weld_thickness, 'table weld thickness')
    wall = table_t if physical_wall_thickness is None else _dimension(physical_wall_thickness, 'physical projection wall')
    group = flaw_envelope(projected_rectangles, weld_thickness=wall, expected_count=expected_count)
    metadata = dict(geometry=geometry, unit=unit, table_weld_thickness=table_t, physical_wall_thickness=wall, physical_wall_basis='legacy_weld_thickness_assumption' if physical_wall_thickness is None else 'explicit_physical_wall', physical_wall_declared=physical_wall_thickness is not None)
    return (table_t, unit, group, metadata)

def indication_frame(value, *, unit=None, weld_thickness=None):
    """Preserve a typed geometry through upper UT assembly without scalar mixing."""
    if isinstance(value, IndicationGeometry):
        value = {'geometry': value}
    if not isinstance(value, Mapping):
        raise ValueError('Indication dimensions require a mapping or IndicationGeometry')
    result = dict(value)
    geometry = result.get('geometry')
    if geometry is not None:
        if not isinstance(geometry, IndicationGeometry):
            raise ValueError('geometry must be IndicationGeometry')
        if any((result.get(name) is not None for name in _piping_reference('b3112.case186_geometry:208:56'))):
            raise ValueError('Typed indication geometry and scalar dimensions are mutually exclusive')
        if unit is not None and geometry.unit != unit:
            raise ValueError('Flaw evaluation unit must match the weld unit')
        if weld_thickness is not None and geometry.weld_thickness != weld_thickness:
            raise ValueError('Flaw evaluation thickness must match the weld thickness')
    else:
        if unit is not None:
            if result.get('unit', unit) != unit:
                raise ValueError('Flaw evaluation unit must match the weld unit')
            result['unit'] = unit
        if weld_thickness is not None and result.get('weld_thickness_inputs') is None:
            if result.get('weld_thickness', weld_thickness) != weld_thickness:
                raise ValueError('Flaw evaluation thickness must match the weld thickness')
            result['weld_thickness'] = weld_thickness
    return result

def group_frame(value, *, unit, weld_thickness, member_count):
    if not isinstance(value, Mapping):
        raise ValueError('Group inputs require a mapping')
    result = dict(value)
    geometry = result.get('geometry')
    if geometry is not None:
        if not isinstance(geometry, FlawGroupGeometry):
            raise ValueError('geometry must be FlawGroupGeometry')
        if any((result.get(name) is not None for name in ('unit', 'weld_thickness', 'physical_wall_thickness', 'projected_rectangles'))):
            raise ValueError('Typed group geometry and scalar dimensions are mutually exclusive')
        if geometry.unit != unit or geometry.weld_thickness != weld_thickness:
            raise ValueError('Group evaluation must match the weld thickness and unit')
        if geometry.expected_count != member_count:
            raise ValueError('Provide one rectangle per group member')
    else:
        if result.get('unit', unit) != unit or result.get('weld_thickness', weld_thickness) != weld_thickness:
            raise ValueError('Group evaluation must match the weld thickness and unit')
        rectangles = tuple(result['projected_rectangles'])
        if len(rectangles) != member_count:
            raise ValueError('Provide one rectangle per group member')
        result.update(unit=unit, weld_thickness=weld_thickness, projected_rectangles=rectangles)
    return result

def validate_geometry_result(operation, values, result):
    """Bind geometry declarations to stored inputs without source/Wrapper execution."""
    if operation not in ('case186_weld_thickness', 'review_case186_single_indication', 'review_case186_illustrated_flaw_group', 'review_case186_parallel_flaw_pair'):
        return
    if not isinstance(result, Mapping):
        raise ValueError('Stored Case186 geometry requires its result envelope')
    from .case186_acceptance import resolve_weld_thickness
    if operation == 'case186_weld_thickness':
        expected = resolve_weld_thickness(**values)
        actual = {key: result.get(key) for key in expected}
    elif operation == 'review_case186_single_indication':
        geometry = values.get('geometry')
        weld_inputs = values.get('weld_thickness_inputs')
        table_t = values.get('weld_thickness')
        if geometry is not None and weld_inputs is not None:
            raise ValueError('Stored typed indication and weld inputs are mutually exclusive')
        if geometry is None and (table_t is None) == (weld_inputs is None):
            raise ValueError('Stored indication requires one weld thickness basis')
        if weld_inputs is not None:
            weld = resolve_weld_thickness(**weld_inputs)
            if weld.get('unit', values.get('unit')) != values.get('unit'):
                raise ValueError('Stored weld/indication units differ')
            table_t = weld['weld_thickness']
        dimensions = resolve_indication_inputs(geometry=geometry, weld_thickness=table_t, **{key: values.get(key) for key in _piping_reference('b3112.case186_geometry:258:46')})
        wall = dimensions['physical_wall_thickness']
        expected = dict(geometry=geometry, physical_wall_thickness=wall, physical_wall_check='not_evaluated' if wall is None else 'dimensions_fit_declared_wall', table_weld_thickness=dimensions['weld_thickness'], unit=dimensions['unit'], measurement_authenticity='not_authenticated', engineering_approval='not_evaluated')
        actual = result.get('geometry_review')
    else:
        count = 2 if operation == 'review_case186_parallel_flaw_pair' else 3 if (values.get('figure_number'), values.get('example')) in _piping_reference('b3112.case186_geometry:268:72') else 2
        *_, expected = resolve_group_inputs(expected_count=count, **{key: values.get(key) for key in _piping_reference('b3112.case186_geometry:270:12')})
        actual = result.get('geometry_review')
    if provenance_sha256(actual) != provenance_sha256(expected):
        raise ValueError('Stored Case186 geometry result differs from its input declarations')
_ALIGNED_DEPTH_TERMS = _piping_reference('b3112.case186_geometry:275:21')
_ALIGNED_MEMBER_KINDS = _piping_reference('b3112.case186_geometry:277:22')

def aligned_member_depth_binding(*, note, mapping, measured_depths, indications, members, unit, weld_thickness):
    """Bind an existing explicit Fig5 mapping to declared indication dimensions.

    This checks depth identity, not scan orientation, actual record authority,
    interval discovery or an authorized interpretation of literal Note3b.
    """
    terms = _ALIGNED_DEPTH_TERMS.get(note)
    if terms is None or not isinstance(mapping, Mapping) or set(mapping) != set(terms) or any((type(k) is not str or type(v) is not str or (not v.strip()) for k, v in mapping.items())) or (len(set(mapping.values())) != len(terms)) or (not set(mapping.values()) <= set(members)):
        raise ValueError('Map every measured depth term to a distinct declared group member')
    if not isinstance(measured_depths, Mapping):
        raise ValueError('Aligned measured depths require a mapping')
    depths = {}
    sources = {}
    missing = []
    missing_measured = []
    missing_sides = []
    for term in terms:
        identifier = mapping[term]
        record = indications.get(identifier)
        if not isinstance(record, Mapping):
            raise ValueError(_piping_reference_rc3('rc3:b3112.case186_geometry:294:59'))
        raw = record.get('dimensions')
        depth = None
        panel = None
        if raw is not None:
            frame = indication_frame(raw, unit=unit, weld_thickness=weld_thickness)
            geometry = frame.get('geometry')
            values = geometry.inputs if geometry is not None else frame
            dimension = values.get('through_dimension')
            separation = values.get('nearest_surface_separation')
            if dimension is not None and separation is not None:
                from .case186_acceptance import classify_single_indication
                dimension = _dimension(dimension, 'mapped indication through dimension')
                classification = classify_single_indication(through_dimension=dimension, nearest_surface_separation=separation)
                panel = classification['figure_panel']
                if classification['flaw_type'] != _ALIGNED_MEMBER_KINDS[note][term]:
                    raise ValueError('Aligned mapped indication has the wrong original surface/subsurface role')
                if panel == 'a':
                    depth = dimension
                elif panel == 'c':
                    depth = dimension / 2
                elif values.get('evaluated_surface_depth') is not None:
                    depth = _dimension(values['evaluated_surface_depth'], 'mapped evaluated surface depth')
        measured = measured_depths.get(term)
        if measured is not None:
            measured = _dimension(measured, term, allow_zero=True)
        if depth is not None and measured is not None and (measured != depth):
            raise ValueError('Aligned measured depth contradicts its explicitly mapped indication')
        if depth is None:
            missing.append(term)
        if measured is None:
            missing_measured.append(term)
        depths[term] = depth
        sources[term] = dict(indication_id=identifier, figure_panel=panel, depth_basis='surface_through_dimension' if panel == 'a' else 'subsurface_half_through_dimension' if panel == 'c' else 'declared_effective_surface_depth' if panel == 'b' else 'missing_indication_dimensions')
        if note == '1':
            side = record.get('surface_side')
            if side is not None and (type(side) is not str or side not in ('outer', 'inner')):
                raise ValueError('Mapped Note1 surface_side must be outer, inner or None')
            expected_side = 'outer' if term == 'a1' else 'inner'
            if side is not None and side != expected_side:
                raise ValueError('Mapped Note1 indication contradicts its printed outer/inner surface role')
            if side is None:
                missing_sides.append(term)
            sources[term].update(surface_side=side, required_surface_side=expected_side)
    result = dict(schema='b3112.case186-depth-member-binding/2' if note == '1' else 'b3112.case186-depth-member-binding/1', depth_term_members=dict(mapping), member_depths=depths, member_depth_sources=sources, missing_member_depths=tuple(missing), missing_measured_terms=tuple(missing_measured), status='needs_evidence' if missing or missing_measured or missing_sides else 'bound_declared_depths', measurement_authenticity='not_authenticated', engineering_approval='not_evaluated')
    if note == '1':
        result['missing_surface_side_terms'] = tuple(missing_sides)
    return result

def validate_weld_depth_bindings(values, result, release=None):
    """Offline replay from original member inputs; never trust output mirrors."""
    groups = values.get('flaw_groups') or {}
    results = result.get('flaw_group_reviews', {})
    prerequisites = values['prerequisites']
    unit = prerequisites['unit']
    thickness = prerequisites['weld_thickness']
    geometry = values.get('weld_geometry')
    if geometry is not None:
        if not isinstance(geometry, WeldGeometry):
            raise ValueError('Weld geometry requires its native type')
        thickness = geometry.resolved['weld_thickness']
    for identifier, group in groups.items():
        if group.get('figure_number') != 5:
            continue
        inputs = group['inputs']
        mapping = inputs.get('depth_term_members')
        stored = results.get(identifier)
        if inputs.get('figure_member_ids') is not None:
            from .case186_aligned_binding import source_depth_mapping
            source_mapping = source_depth_mapping(inputs['note'], inputs['figure_member_ids'])
            if mapping is not None and dict(mapping) != source_mapping:
                raise ValueError('Stored measured mapping contradicts full source ordinals')
            mapping = source_mapping
        if not isinstance(stored, Mapping) or not isinstance(stored.get('review'), Mapping):
            raise ValueError('Stored aligned group is missing its actual review')
        detail = stored['review']
        if mapping is None:
            if 'depth_member_binding' in detail:
                raise ValueError('Stored member-depth binding has no declared mapping')
            continue
        expected = aligned_member_depth_binding(note=inputs['note'], mapping=mapping, measured_depths=inputs['measured_depths'], indications=values.get('indications') or {}, members=group['indication_ids'], unit=unit, weld_thickness=thickness)
        if provenance_sha256(detail.get('depth_member_binding')) != provenance_sha256(expected):
            raise ValueError('Stored aligned depth binding differs from original member measurements')
        if provenance_sha256(detail.get('depth_term_members')) != provenance_sha256(mapping):
            raise ValueError(_piping_reference_rc3('rc3:b3112.case186_geometry:365:29'))
        measured = {k: _dimension(v, k, allow_zero=True) for k, v in inputs['measured_depths'].items() if v is not None}
        if provenance_sha256(detail.get('measured_depths')) != provenance_sha256(measured):
            raise ValueError(_piping_reference_rc3('rc3:b3112.case186_geometry:368:29'))
        if expected['status'] == 'needs_evidence' and stored.get('status') in ('met', 'aligned_depth_comparison_met'):
            raise ValueError('Missing member depths cannot become a positive aligned group status')
    from .case186_aligned_binding import validate_weld_aligned_source
    validate_weld_aligned_source(values, result, release)
