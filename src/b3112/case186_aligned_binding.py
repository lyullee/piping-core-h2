"""Fig5 source member/standard/interval lineage and complete-family coverage."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from fractions import Fraction as F
from .case186_geometry import FlawGroupGeometry, indication_frame
from .case186_projection_binding import projected_member_binding
from .case186_acceptance import classify_single_indication, resolve_weld_thickness, table1_limits, table2_depth_limit
from .case186_numeric_profile import numeric_profile, PROFILE_SHA256
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact
from .provenance import provenance_sha256
RULES = _piping_reference('b3112.case186_aligned_binding:13:6')
STANDARD_IDS = _piping_reference('b3112.case186_aligned_binding:20:13')

def source_depth_mapping(note, figure_members):
    if note not in RULES:
        raise ValueError('Unknown literal Fig5 note')
    if not isinstance(figure_members, (tuple, list)) or len(figure_members) not in _piping_reference('b3112.case186_aligned_binding:26:78') or any((type(x) is not str or not x.strip() for x in figure_members)) or (len(set(figure_members)) != len(figure_members)):
        raise ValueError('Fig5 source ordinals require two or three distinct indication IDs')
    if note.startswith('3') and len(figure_members) != 3:
        raise ValueError('Note3 requires the full three-member source family')
    return {term: figure_members[int(term[1:]) - 1] for term in RULES[note][0]}

def _member_standard(record, *, unit, thickness):
    raw = record.get('dimensions')
    if raw is None:
        return dict(status='needs_evidence', reason='member_dimensions_missing')
    frame = indication_frame(raw, unit=unit, weld_thickness=thickness)
    values = frame['geometry'].inputs if frame.get('geometry') is not None else frame
    if values.get('weld_thickness_inputs') is not None and resolve_weld_thickness(**values['weld_thickness_inputs'])['weld_thickness'] != thickness:
        raise ValueError('Aligned standard uses a foreign weld-thickness basis')
    dimension = values.get('through_dimension')
    separation = values.get('nearest_surface_separation')
    length = values.get('flaw_length')
    if dimension is None or separation is None or length is None:
        return dict(status='needs_evidence', reason='member_sizing_missing')
    dimension = _dimension(dimension, 'member through dimension')
    length = _dimension(length, 'member flaw length')
    classification = classify_single_indication(through_dimension=dimension, nearest_surface_separation=separation)
    panel = classification['figure_panel']
    kind = classification['flaw_type']
    depth = dimension if panel == 'a' else dimension / 2 if panel == 'c' else values.get('evaluated_surface_depth')
    if depth is None:
        return dict(status='needs_evidence', reason='effective_surface_depth_missing', flaw_type=kind)
    depth = _dimension(depth, 'effective member depth')
    aspect = depth / length
    profile = numeric_profile()
    threshold = 25 if unit == 'mm' else 1
    thin = frame.get('thin_weld_table2')
    if thickness < threshold and thin is None:
        limits = table1_limits(profile['table1'], weld_thickness=thickness, unit=unit, flaw_type=kind)
        table = 1
    else:
        lookup = thickness
        if thickness < threshold:
            if not isinstance(thin, Mapping) or thin.get('owner_approval') is not True or thin.get('qualification_max_depth') is None:
                return dict(status='needs_evidence', reason='thin_table2_permission_missing', flaw_type=kind, aspect_ratio=aspect)
            _dimension(thin['qualification_max_depth'], 'qualification maximum depth')
            lookup = threshold
        if aspect > F(_piping_reference_rc3('rc3:b3112.case186_aligned_binding:51:14'), _piping_reference_rc3('rc3:b3112.case186_aligned_binding:51:16')):
            return dict(status='needs_evidence', reason='table2_aspect_scope_unresolved', flaw_type=kind, aspect_ratio=aspect)
        limits = table2_depth_limit(profile['table2'], weld_thickness=lookup, unit=unit, flaw_type=kind, aspect_ratio=aspect)
        table = 2
        if thickness < threshold:
            limits['allowable_depth'] = limits['depth_ratio'] * thickness
    return dict(status='source_bound', flaw_type=kind, figure_panel=panel, evaluated_depth=depth, flaw_length=length, aspect_ratio=aspect, table_label=f'Case 186 Table {table}', allowable_depth=limits['allowable_depth'], numeric_profile_sha256=PROFILE_SHA256, table_weld_thickness=thickness, unit=unit, thin_table2_declared=thickness < threshold and table == 2)

def _declared_limits(note, inputs, *, unit, thickness):
    terms = RULES[note][1]
    provided = inputs.get('allowable_depths')
    table = inputs.get('table2_inputs')
    if (provided is None) == (table is None):
        raise ValueError('Provide declared standards or Table2 inputs')
    if provided is not None:
        if not isinstance(provided, Mapping) or set(provided) - set(terms):
            raise ValueError(_piping_reference_rc3('rc3:b3112.case186_aligned_binding:64:83'))
        return {term: _dimension(value, term, allow_zero=True) for term, value in provided.items() if value is not None}
    if not isinstance(table, Mapping) or table.get('unit', unit) != unit or _dimension(table.get('weld_thickness', thickness), 'aligned table thickness') != thickness:
        raise ValueError('Aligned Table2 inputs must share the weld unit and thickness')
    aspects = table['aspect_ratios']
    if not isinstance(aspects, Mapping) or set(aspects) - set(terms):
        raise ValueError('Aligned Table2 aspect terms differ')
    rows = numeric_profile()['table2']
    result = {}
    for term in terms:
        if aspects.get(term) is not None:
            result[term] = table2_depth_limit(rows, weld_thickness=thickness, unit=unit, flaw_type='surface' if term.startswith('a_s') else 'subsurface', aspect_ratio=aspects[term])['allowable_depth']
    return result

def _intervals(boxes, source_ids, mode):
    points = sorted({x for box in boxes.values() for x in box[:2]})
    segments = []
    for left, right in zip(points, points[1:]):
        active = frozenset((i + 1 for i, name in enumerate(source_ids) if boxes[name][0] <= left and boxes[name][1] >= right))
        if len(active) < 2:
            continue
        if mode == 'two_surface':
            note = '1'
        elif mode == 'two_subsurface':
            note = '2'
        else:
            note = {frozenset(_piping_reference('b3112.case186_aligned_binding:89:23')): _piping_reference_rc3('rc3:b3112.case186_aligned_binding:84:81'), frozenset(_piping_reference('b3112.case186_aligned_binding:89:44')): '3a', frozenset(_piping_reference('b3112.case186_aligned_binding:89:66')): '3b', frozenset(_piping_reference('b3112.case186_aligned_binding:89:90')): '3c'}[active]
        segments.append(dict(note=note, bounds=(left, right), source_ordinals=tuple(sorted(active))))
    return tuple(segments)

def aligned_source_binding(*, note, inputs, indications, members, unit, weld_thickness, release=None):
    if note not in RULES:
        raise ValueError('Unknown literal Fig5 note')
    thickness = _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.case186_aligned_binding:91:37'))
    profile = numeric_profile()
    if release is not None and (release.get('edition') != profile['edition'] or release.get('document_sha256') != profile['document_sha256']):
        raise ValueError('Fig5 replay profile requires its declared2014 source document')
    lhs, rhs, planes = RULES[note]
    declared = _declared_limits(note, inputs, unit=unit, thickness=thickness)
    measured = inputs['measured_depths']
    if not isinstance(measured, Mapping) or set(measured) - set(lhs):
        raise ValueError(_piping_reference_rc3('rc3:b3112.case186_aligned_binding:96:80'))
    measured = {k: _dimension(v, k, allow_zero=True) for k, v in measured.items() if v is not None}
    missing_measured = tuple((t for t in lhs if t not in measured))
    missing_allowable = tuple((t for t in rhs if t not in declared))
    total = None if missing_measured else sum(measured.values(), F(_piping_reference_rc3('rc3:b3112.case186_aligned_binding:99:61')))
    limit = None if missing_allowable else sum(declared.values(), F(_piping_reference_rc3('rc3:b3112.case186_aligned_binding:99:126'))) / len(rhs)
    margin = None if total is None or limit is None else limit - total
    numeric = dict(measured_total=total, allowable_limit=limit, margin=margin, status='needs_evidence' if margin is None else 'met' if margin >= 0 else 'not_met', measured_depths=measured, allowable_depths=declared, missing_measured_terms=missing_measured, missing_allowable_terms=missing_allowable)
    source_ids = inputs.get('figure_member_ids')
    geometry = inputs.get('alignment_geometry')
    projection_ids = inputs.get('projection_member_ids')
    missing = []
    standards = []
    selected = None
    required = ()
    family = None
    projection = None
    family_geometry = None
    if source_ids is None:
        missing.append('figure_member_ids_not_declared')
    else:
        expected_mapping = source_depth_mapping(note, source_ids)
        if set(source_ids) != set(members):
            raise ValueError('Fig5 source ordinals must cover every declared group member')
        given = inputs.get('depth_term_members')
        if given is not None and dict(given) != expected_mapping:
            raise ValueError('Measured depth mapping contradicts full Fig5 source ordinals')
    if geometry is None:
        missing.append('alignment_geometry_not_declared')
    elif not isinstance(geometry, FlawGroupGeometry):
        raise ValueError('alignment_geometry must be native FlawGroupGeometry')
    if source_ids is not None and geometry is not None:
        projection = projected_member_binding(inputs={'geometry': geometry}, mapping=projection_ids, indications=indications, members=members, unit=unit, weld_thickness=thickness)
        if projection['status'] != 'bound_declared_projections':
            missing.append('alignment_projection_not_bound')
        if len(source_ids) == 3:
            mode = 'mixed_three'
            roles = ('surface', 'surface', 'subsurface')
        else:
            mode = 'two_subsurface' if note == '2' else 'two_surface'
            roles = ('subsurface', 'subsurface') if note == '2' else ('surface', 'surface')
        for index, identifier in enumerate(source_ids):
            standard = _member_standard(indications[identifier], unit=unit, thickness=thickness)
            if standard.get('flaw_type') is not None and standard['flaw_type'] != roles[index]:
                raise ValueError('Fig5 source family has a wrong surface/subsurface role')
            if roles[index] == 'surface':
                side = indications[identifier].get('surface_side')
                expected_side = 'outer' if index == 0 else 'inner'
                if side is None:
                    missing.append(identifier + ':surface_side_missing')
                elif type(side) is not str or side != expected_side:
                    raise ValueError('Fig5 surface member contradicts its outer/inner source role')
        for term, ordinal in STANDARD_IDS[note].items():
            identifier = source_ids[ordinal - 1]
            standard = _member_standard(indications[identifier], unit=unit, thickness=thickness)
            if standard['status'] != 'source_bound':
                missing.append(term + ':native_standard_unresolved')
            elif declared.get(term) is None:
                missing.append(term + ':declared_standard_missing')
            elif declared[term] != standard['allowable_depth']:
                raise ValueError('Aligned ' + term + ' does not match its source member table standard')
            table = inputs.get('table2_inputs')
            if table is not None and table.get('aspect_ratios', {}).get(term) is not None and (standard.get('aspect_ratio') is not None):
                if _dimension(table['aspect_ratios'][term], term + ' aspect', allow_zero=True) != standard['aspect_ratio']:
                    raise ValueError('Aligned aspect ratio contradicts its specific member geometry')
            standards.append(dict(term=term, source_ordinal=ordinal, indication_id=identifier, declared=declared.get(term), native_standard=standard))
        if projection['status'] == 'bound_declared_projections':
            boxes = {row['indication_id']: row['rectangle'] for row in projection['rows']}
            wall = projection['physical_wall_thickness']
            for index, name in enumerate(source_ids):
                if roles[index] == 'surface':
                    box = boxes[name]
                    near_gap = box[2]
                    outer_gap = wall - box[3]
                    if index == 0 and outer_gap > near_gap or (index == 1 and near_gap > outer_gap):
                        raise ValueError('Fig5 projection contradicts its declared pressure-surface side')
            origin = min((box[0] for box in boxes.values()))
            normalized = {name: (box[_piping_reference_rc3('rc3:b3112.case186_aligned_binding:143:70')] - origin, box[_piping_reference_rc3('rc3:b3112.case186_aligned_binding:143:84')] - origin, box[_piping_reference_rc3('rc3:b3112.case186_aligned_binding:143:98')], box[_piping_reference_rc3('rc3:b3112.case186_aligned_binding:143:105')]) for name, box in boxes.items()}
            required = _intervals(normalized, source_ids, mode)
            candidates = [row for row in required if row['note'] == note]
            if not candidates:
                raise ValueError('Selected Fig5 note has no applicable interval in its full family')
            requested = inputs.get('interval_bounds')
            if requested is None:
                if len(candidates) == 1:
                    selected = candidates[0]
                else:
                    missing.append('interval_bounds_ambiguous')
            else:
                if not isinstance(requested, (tuple, list)) or len(requested) != 2:
                    raise ValueError('Provide two interval bound coordinates')
                bounds = tuple((_exact(x) - origin for x in requested))
                matches = [row for row in candidates if row['bounds'] == bounds]
                if len(matches) != 1:
                    raise ValueError('Declared interval does not match an applicable full-family segment')
                selected = matches[0]
            family = provenance_sha256(tuple(sorted(source_ids)))
            family_geometry = dict(unit=unit, table_weld_thickness=thickness, physical_wall=wall, mode=mode, normalized_rectangles={name: normalized[name] for name in sorted(normalized)})
    missing.extend(missing_measured)
    missing.extend(missing_allowable)
    return dict(schema='b3112.case186-aligned-source-binding/1', note=note, literal_depth_terms=lhs, literal_allowable_terms=rhs, plane_interval=planes, figure_member_ids=None if source_ids is None else tuple(source_ids), numeric_profile_sha256=PROFILE_SHA256, numeric_basis=numeric, standards=tuple(standards), projection_binding=projection, selected_interval=selected, required_intervals=required, family_id=family, family_geometry=family_geometry, missing=tuple(dict.fromkeys(missing)), status='needs_evidence' if missing else 'bound_declared_aligned_source', measurement_authenticity='not_authenticated', engineering_approval='not_evaluated')

def interval_coverage(bindings):
    families = {}
    unbound = []
    for group, binding in bindings.items():
        family = binding['family_id']
        if family is None:
            unbound.append(group)
            continue
        row = families.setdefault(family, dict(family_id=family, geometry=binding['family_geometry'], required=binding['required_intervals'], provided=[]))
        if provenance_sha256(row['geometry']) != provenance_sha256(binding['family_geometry']) or provenance_sha256(row['required']) != provenance_sha256(binding['required_intervals']):
            raise ValueError('One aligned source family has inconsistent relative geometry or interval roles')
        if binding['selected_interval'] is not None:
            row['provided'].append(dict(group_id=group, **binding['selected_interval']))
        if binding['status'] == 'needs_evidence':
            unbound.append(group)
    result = []
    for row in families.values():
        present = {(item['note'], item['bounds']) for item in row['provided']}
        row['missing_intervals'] = tuple((item for item in row['required'] if (item['note'], item['bounds']) not in present))
        result.append(row)
    return dict(schema='b3112.case186-aligned-interval-coverage/1', families=tuple(result), unbound_groups=tuple(unbound), status='needs_evidence' if unbound or any((row['missing_intervals'] for row in result)) else 'complete', engineering_approval='not_evaluated')

def validate_weld_aligned_source(values, result, release=None):
    bindings = {}
    prerequisites = values['prerequisites']
    for identifier, group in (values.get('flaw_groups') or {}).items():
        if group.get('figure_number') != 5:
            continue
        inputs = group['inputs']
        stored = result.get('flaw_group_reviews', {}).get(identifier)
        if not isinstance(stored, Mapping) or not isinstance(stored.get('review'), Mapping):
            raise ValueError('Stored aligned group lacks a completed result')
        expected = aligned_source_binding(note=inputs['note'], inputs=inputs, indications=values.get('indications') or {}, members=group['indication_ids'], unit=prerequisites['unit'], weld_thickness=prerequisites['weld_thickness'], release=release)
        detail = stored['review']
        if provenance_sha256(detail.get('aligned_source_binding')) != provenance_sha256(expected):
            raise ValueError('Stored aligned source/standard/interval lineage differs from original inputs')
        if provenance_sha256({key: detail.get(key) for key in expected['numeric_basis']}) != provenance_sha256(expected['numeric_basis']):
            raise ValueError('Stored aligned numeric result differs from its literal input calculation')
        if tuple(detail['rule']['depth_terms']) != RULES[inputs['note']][0] or tuple(detail['rule']['allowable_terms']) != RULES[inputs['note']][1] or tuple(detail['rule']['plane_interval']) != RULES[inputs['note']][2]:
            raise ValueError('Stored aligned literal source rule differs')
        if expected['status'] == 'needs_evidence' and stored.get('status') in ('met', 'aligned_depth_comparison_met'):
            raise ValueError('Unbound aligned source cannot become positive')
        bindings[identifier] = expected
    if bindings:
        expected = interval_coverage(bindings)
        if provenance_sha256(result.get('aligned_interval_coverage')) != provenance_sha256(expected):
            raise ValueError('Stored aligned interval coverage differs from required family segments')
        if expected['status'] == 'needs_evidence' and result.get('status') == 'met':
            raise ValueError('Incomplete aligned source intervals cannot become whole-weld met')
