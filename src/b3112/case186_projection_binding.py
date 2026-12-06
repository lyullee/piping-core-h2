"""Bind declared group projections to named indications, without inferring IDs."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from .case186_geometry import indication_frame, resolve_group_inputs
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact
from .provenance import provenance_sha256

def projected_member_binding(*, inputs, mapping, indications, members, unit, weld_thickness):
    """See the public API and extraction documentation."""
    if not isinstance(members, (tuple, list)) or len(members) < 2 or any((type(x) is not str or not x.strip() for x in members)) or (len(set(members)) != len(members)):
        raise ValueError('Projection members require distinct declared indication IDs')
    if not isinstance(inputs, Mapping) or not isinstance(indications, Mapping):
        raise ValueError('Projection inputs and indications require mappings')
    _, _, _, geometry = resolve_group_inputs(expected_count=len(members), **{key: inputs.get(key) for key in _piping_reference('b3112.case186_projection_binding:22:8')})
    if geometry['unit'] != unit or geometry['table_weld_thickness'] != _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.case186_projection_binding:25:93')):
        raise ValueError('Projection binding must share the weld unit and table thickness')
    typed = inputs.get('geometry')
    rectangles = typed.projected_rectangles if typed is not None else inputs['projected_rectangles']
    wall = geometry['physical_wall_thickness']
    missing = []
    rows = []
    if not geometry['physical_wall_declared']:
        missing.append('group_physical_wall_not_declared')
    if mapping is None:
        missing.append('projection_member_ids_not_declared')
    elif not isinstance(mapping, (tuple, list)) or len(mapping) != len(rectangles) or any((type(x) is not str or not x.strip() for x in mapping)) or (len(set(mapping)) != len(mapping)) or (set(mapping) != set(members)):
        raise ValueError('Map every projected rectangle to one distinct declared group indication')
    if mapping is not None:
        for index, (identifier, rectangle) in enumerate(zip(mapping, rectangles, strict=True)):
            item = indications.get(identifier)
            if not isinstance(item, Mapping):
                raise ValueError('Mapped projection has no declared indication record')
            left, right, near, far = map(_exact, rectangle)
            projected = dict(flaw_length=right - left, through_dimension=far - near, nearest_surface_separation=min(near, wall - far))
            raw = item.get('dimensions')
            declared = {}
            row_missing = []
            if raw is None:
                row_missing.append('dimensions')
            else:
                frame = indication_frame(raw, unit=unit, weld_thickness=weld_thickness)
                values = frame['geometry'].inputs if frame.get('geometry') is not None else frame
                basis = values.get('weld_thickness_inputs')
                if basis is not None:
                    from .case186_acceptance import resolve_weld_thickness
                    if resolve_weld_thickness(**basis)['weld_thickness'] != geometry['table_weld_thickness']:
                        raise ValueError('Mapped indication weld basis differs from the projection')
                for name, expected in projected.items():
                    value = values.get(name)
                    if value is None:
                        row_missing.append(name)
                        declared[name] = None
                    else:
                        declared[name] = _dimension(value, name, allow_zero=name == 'nearest_surface_separation')
                        if name == 'nearest_surface_separation' and (not geometry['physical_wall_declared']):
                            continue
                        if declared[name] != expected:
                            raise ValueError('Projected ' + name + ' contradicts explicitly mapped indication ' + identifier)
                actual_wall = values.get('physical_wall_thickness')
                declared['physical_wall_thickness'] = None if actual_wall is None else _dimension(actual_wall, 'member physical wall')
                if actual_wall is not None and geometry['physical_wall_declared'] and (declared['physical_wall_thickness'] != wall):
                    raise ValueError('Mapped indication and projection declare different physical walls')
            missing.extend((identifier + ':' + name for name in row_missing))
            rows.append(dict(rectangle_index=index, indication_id=identifier, rectangle=(left, right, near, far), projected_dimensions=projected, declared_dimensions=declared, missing=tuple(row_missing)))
    return dict(schema='b3112.case186-projection-member-binding/1', projection_member_ids=None if mapping is None else tuple(mapping), members=tuple(members), unit=unit, table_weld_thickness=geometry['table_weld_thickness'], physical_wall_thickness=wall, physical_wall_declared=geometry['physical_wall_declared'], projection_axes='along_surface_length;depth_from_inner_surface', rows=tuple(rows), missing=tuple(missing), status='needs_evidence' if missing else 'bound_declared_projections', measurement_authenticity='not_authenticated', engineering_approval='not_evaluated')

def validate_weld_projection_bindings(values, result):
    """Recompute from original inputs, never trust a resealed output companion."""
    groups = values.get('flaw_groups') or {}
    stored_groups = result.get('flaw_group_reviews', {})
    prerequisites = values['prerequisites']
    for identifier, group in groups.items():
        if group.get('figure_number') not in _piping_reference('b3112.case186_projection_binding:84:45'):
            continue
        stored = stored_groups.get(identifier)
        if not isinstance(stored, Mapping) or not isinstance(stored.get('review'), Mapping):
            raise ValueError('Stored projection group has no completed review')
        inputs = dict(group['inputs'])
        mapping = inputs.pop('projection_member_ids', None)
        figure_members = inputs.pop('figure_member_ids', None)
        from .case186_geometry import group_frame
        inputs = group_frame(inputs, unit=prerequisites['unit'], weld_thickness=prerequisites['weld_thickness'], member_count=len(group['indication_ids']))
        expected = projected_member_binding(inputs=inputs, mapping=mapping, indications=values.get('indications') or {}, members=group['indication_ids'], unit=prerequisites['unit'], weld_thickness=prerequisites['weld_thickness'])
        if provenance_sha256(stored['review'].get('projection_member_binding')) != provenance_sha256(expected):
            raise ValueError('Stored projection-member binding differs from original measurement inputs')
        if expected['status'] == 'needs_evidence':
            if stored.get('status') in _piping_reference('b3112.case186_projection_binding:98:39') or result.get('status') == 'met':
                raise ValueError('Unbound projection members cannot become a positive whole-group/weld status')
        if group['figure_number'] in _piping_reference('b3112.case186_projection_binding:101:37'):
            from .case186_illustrated_binding import illustrated_member_binding
            figure_expected = illustrated_member_binding(figure_number=group['figure_number'], example=inputs['example'], mapping=figure_members, inputs=inputs, projection=expected, indications=values.get('indications') or {}, members=group['indication_ids'])
            if provenance_sha256(stored['review'].get('illustrated_member_binding')) != provenance_sha256(figure_expected):
                raise ValueError('Stored illustrated source-member binding differs from original inputs')
            if figure_expected['status'] == 'needs_evidence' and (stored.get('status') in _piping_reference('b3112.case186_projection_binding:107:88') or result.get('status') == 'met'):
                raise ValueError('Unbound illustrated source members cannot become a positive whole-group/weld status')
        elif figure_members is not None:
            raise ValueError('Stored figure_member_ids applies to Figure2/4 only')
