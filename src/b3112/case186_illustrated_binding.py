"""2014 Fig2/4 source ordinals and axis gaps bound to declared projections."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from fractions import Fraction as F
from .case186_geometry import indication_frame
from .case186_acceptance import classify_single_indication
from .pl231_reinforcement import _dimension
from .provenance import provenance_sha256
_PAIRS = _piping_reference('b3112.case186_illustrated_binding:10:7')
_CLEARANCES = _piping_reference('b3112.case186_illustrated_binding:20:12')
_INTERNAL3 = {f'2d{i}': (i, 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:27:47'))) for i in _piping_reference('b3112.case186_illustrated_binding:27:60')}
_DEPTHS = {_piping_reference('b3112.case186_illustrated_binding:29:4'): {'2d1': (_piping_reference('b3112.case186_illustrated_binding:29:20'), 'surface_evaluated', F(_piping_reference('b3112.case186_illustrated_binding:29:44'))), '2d2': (_piping_reference('b3112.case186_illustrated_binding:29:55'), 'surface_evaluated', F(_piping_reference('b3112.case186_illustrated_binding:29:79')))}, _piping_reference('b3112.case186_illustrated_binding:30:4'): {**_INTERNAL3, 'a': (None, 'combined_through', F(_piping_reference('b3112.case186_illustrated_binding:30:57'), _piping_reference('b3112.case186_illustrated_binding:30:59')))}, _piping_reference('b3112.case186_illustrated_binding:31:4'): {**_INTERNAL3, 'd1': (_piping_reference('b3112.case186_illustrated_binding:31:32'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:31:57'), _piping_reference('b3112.case186_illustrated_binding:31:59'))), 'd3': (_piping_reference('b3112.case186_illustrated_binding:31:69'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:31:94'), _piping_reference('b3112.case186_illustrated_binding:31:96')))}, _piping_reference('b3112.case186_illustrated_binding:32:4'): {'2d1': (_piping_reference('b3112.case186_illustrated_binding:32:20'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:32:45'))), '2d2': (_piping_reference('b3112.case186_illustrated_binding:32:56'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:32:81'))), 'd1': (_piping_reference('b3112.case186_illustrated_binding:33:14'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:33:39'), _piping_reference('b3112.case186_illustrated_binding:33:41'))), 'd2': (_piping_reference('b3112.case186_illustrated_binding:33:51'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:33:76'), _piping_reference('b3112.case186_illustrated_binding:33:78')))}, _piping_reference('b3112.case186_illustrated_binding:34:4'): {'2d1': (_piping_reference('b3112.case186_illustrated_binding:34:20'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:34:45'))), 'd2': (_piping_reference('b3112.case186_illustrated_binding:34:55'), 'surface_evaluated', F(_piping_reference('b3112.case186_illustrated_binding:34:79')))}, _piping_reference('b3112.case186_illustrated_binding:35:4'): {'d1': (_piping_reference('b3112.case186_illustrated_binding:35:19'), 'surface_evaluated', F(_piping_reference('b3112.case186_illustrated_binding:35:43'))), '2d2': (_piping_reference('b3112.case186_illustrated_binding:35:54'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:35:79')))}, _piping_reference('b3112.case186_illustrated_binding:36:4'): {**_INTERNAL3, 'd1': (_piping_reference('b3112.case186_illustrated_binding:36:32'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:36:57'), _piping_reference('b3112.case186_illustrated_binding:36:59'))), 'd3': (_piping_reference('b3112.case186_illustrated_binding:36:69'), 'subsurface_through', F(_piping_reference('b3112.case186_illustrated_binding:36:94'), _piping_reference('b3112.case186_illustrated_binding:36:96')))}}

def illustrated_member_binding(*, figure_number, example, mapping, inputs, projection, indications, members):
    key = (figure_number, example)
    if key not in _PAIRS:
        raise ValueError('Unknown Fig2/4 source construction')
    if not isinstance(inputs, Mapping) or not isinstance(indications, Mapping):
        raise ValueError('Illustrated source binding requires mappings')
    missing = []
    depths = []
    spacings = []
    clearances = []
    if mapping is None:
        missing.append('figure_member_ids_not_declared')
    elif not isinstance(mapping, (tuple, list)) or len(mapping) != len(members) or any((type(item) is not str or not item.strip() for item in mapping)) or (len(set(mapping)) != len(mapping)) or (set(mapping) != set(members)):
        raise ValueError('Map every original figure ordinal to a distinct declared group indication')
    if projection.get('status') != 'bound_declared_projections':
        missing.append('projection_members_not_bound')
    result = dict(schema='b3112.case186-illustrated-member-binding/1', figure_number=figure_number, example=example, figure_member_ids=None if mapping is None else tuple(mapping), projection_binding_sha256=provenance_sha256(projection), depth_comparisons=depths, spacing_comparisons=spacings, clearance_comparisons=clearances, pressure_reference='declared_native_inner_surface_or_clad_base_interface', measurement_authenticity='not_authenticated', engineering_approval='not_evaluated')
    if not missing:
        boxes = {row['indication_id']: row['rectangle'] for row in projection['rows']}
        wall = projection['physical_wall_thickness']
        source_ids = {i + 1: name for i, name in enumerate(mapping)}
        supplied_depths = inputs.get('depths')
        supplied_gaps = inputs.get('spacings')
        supplied_clearances = inputs.get('surface_clearances')
        if not isinstance(supplied_depths, Mapping) or not isinstance(supplied_gaps, Mapping):
            raise ValueError('Depths and spacings require their declared term mappings')
        if supplied_clearances is None:
            supplied_clearances = {}
        if not isinstance(supplied_clearances, Mapping):
            raise ValueError('Surface clearances require a mapping')

        def compare(target, name, expected, provided, **evidence):
            actual = provided.get(name)
            if actual is not None:
                actual = _dimension(actual, name, allow_zero=target is not depths)
            if expected is None or actual is None:
                missing.append(name)
            elif actual != expected:
                raise ValueError('Illustrated ' + name + ' contradicts its bound source member/pair/reference')
            target.append(dict(key=name, expected=expected, declared=actual, **evidence))
        for term, (ordinal, basis, multiplier) in _DEPTHS[key].items():
            identifier = None if ordinal is None else source_ids[ordinal]
            if ordinal is None:
                amount = max((box[3] for box in boxes.values())) - min((box[2] for box in boxes.values()))
            else:
                raw = indications[identifier].get('dimensions')
                frame = indication_frame(raw, unit=projection['unit'], weld_thickness=projection['table_weld_thickness'])
                values = frame['geometry'].inputs if frame.get('geometry') is not None else frame
                through = _dimension(values['through_dimension'], 'member through dimension')
                classification = classify_single_indication(through_dimension=through, nearest_surface_separation=values['nearest_surface_separation'])
                if basis == 'surface_evaluated' and classification['flaw_type'] != 'surface':
                    raise ValueError('Figure surface ordinal requires a native surface depth evaluation')
                if basis == 'subsurface_through' and _dimension(values['nearest_surface_separation'], 'physical surface ligament', allow_zero=True) == 0:
                    raise ValueError('Figure embedded ordinal cannot be a physically surface-connected flaw')
                if basis == 'surface_evaluated' and classification['figure_panel'] == 'b':
                    value = values.get('evaluated_surface_depth')
                    amount = None if value is None else _dimension(value, 'evaluated surface depth')
                else:
                    amount = through
            compare(depths, term, None if amount is None else amount * multiplier, supplied_depths, indication_id=identifier, source_ordinal=ordinal, basis=basis, multiplier=multiplier)
        for name, (axis, one, two, terms) in _PAIRS[key].items():
            first, second = (boxes[source_ids[one]], boxes[source_ids[two]])
            low, high = _piping_reference('b3112.case186_illustrated_binding:94:21') if axis == 'length' else _piping_reference('b3112.case186_illustrated_binding:94:50')
            gap = max(F(_piping_reference_rc3('rc3:b3112.case186_illustrated_binding:83:22')), max(first[low], second[low]) - min(first[high], second[high]))
            compare(spacings, name, gap, supplied_gaps, axis=axis, indication_ids=(source_ids[one], source_ids[two]), depth_terms=terms)
        for name, (side, ordinal, term) in _CLEARANCES.get(key, {}).items():
            selected = list(boxes.values()) if ordinal is None else [boxes[source_ids[ordinal]]]
            gap = min((box[2] for box in selected)) if side == 'inner' else wall - max((box[3] for box in selected))
            compare(clearances, name, gap, supplied_clearances, reference=side, source_ordinal=ordinal, depth_term=term)
    result.update(depth_comparisons=tuple(depths), spacing_comparisons=tuple(spacings), clearance_comparisons=tuple(clearances), missing=tuple(dict.fromkeys(missing)), status='needs_evidence' if missing else 'bound_declared_illustrated_members')
    return result
