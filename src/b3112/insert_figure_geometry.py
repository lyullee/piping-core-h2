"""Named dimensions in the illustrated GR-3.4.3-8 insert, separate from WPS."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from fractions import Fraction
from types import SimpleNamespace
from .codec import native_codec
from .figure_metadata import PROFILE
from .figure_source_details import figure_source_details
from .pl231_reinforcement import _dimension
LABEL = 'GR-3.4.3-8'
KEY = 'insert_geometry_review'
FIELDS = frozenset(_piping_reference('b3112.insert_figure_geometry:14:17'))

def source_details(release):
    expected = dict(zip(('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256'), PROFILE))
    if not isinstance(release, Mapping) or dict(release) != expected:
        raise ValueError('Insert figure geometry requires its complete reviewed source profile')
    source = SimpleNamespace(**dict(zip(('edition', 'sha256', 'verified_catalog_sha256', 'verified_staging_sha256'), PROFILE)))
    return figure_source_details(source, LABEL)

def review(values, details):
    if not isinstance(values, Mapping) or any((type(key) is not str for key in values)) or set(values) - FIELDS:
        raise ValueError('Insert geometry requires only named W/H, unit, edge and class fields')
    unit = values.get('unit')
    if type(unit) is not str or unit not in ('mm', 'in'):
        raise ValueError('Insert geometry requires explicit native mm or in')
    width = None if values.get('width_W') is None else _dimension(values['width_W'], 'insert width W')
    height = None if values.get('height_H') is None else _dimension(values['height_H'], 'insert height H')
    edges = values.get('slight_radius_on_edges')
    insert_class = values.get('insert_class')
    if edges is not None and type(edges) is not bool:
        raise ValueError('Insert edge-radius declaration requires bool or None')
    if insert_class is not None and (type(insert_class) is not int or insert_class < 1):
        raise ValueError('Insert class requires a positive native integer or None')
    printed_width, printed_height = (Fraction(_piping_reference_rc3('rc3:b3112.insert_figure_geometry:41:43')), Fraction(_piping_reference_rc3('rc3:b3112.insert_figure_geometry:41:55'))) if unit == 'mm' else (Fraction(_piping_reference_rc3('rc3:b3112.insert_figure_geometry:41:88'), _piping_reference_rc3('rc3:b3112.insert_figure_geometry:41:90')), Fraction(_piping_reference_rc3('rc3:b3112.insert_figure_geometry:41:102'), _piping_reference_rc3('rc3:b3112.insert_figure_geometry:41:104')))
    matches = (None if width is None else width == printed_width, None if height is None else height == printed_height, edges, None if insert_class is None else insert_class == _piping_reference_rc3('rc3:b3112.insert_figure_geometry:44:67'))
    status = 'differs_from_illustration' if False in matches else 'needs_evidence' if None in matches else 'matches_illustration'
    pending = ['illustration_only_no_universal_size_or_tolerance', 'qualified_WPS_and_insert_suitability_not_established']
    for name, value in (('width_W', width), ('height_H', height), ('edge_radius', edges), ('class', insert_class)):
        if value is None:
            pending.append('insert_geometry_' + name + '_missing')
    if status == 'differs_from_illustration':
        pending.append('insert_geometry_differs_from_illustration')
    return dict(schema='b3112.insert-figure-geometry/1', unit=unit, measured_width_W=width, measured_height_H=height, printed_width_W=printed_width, printed_height_H=printed_height, width_matches_illustration=matches[0], height_matches_illustration=matches[1], slight_radius_on_edges=edges, insert_class=insert_class, illustrated_class=5, edge_radius_matches_illustration=matches[2], class_matches_illustration=matches[3], status=status, source_details=deepcopy(details), pending=tuple(pending), main_groove_radius='not_specified_by_this_inset', engineering_approval='not_evaluated')

def attach(source, result, values):
    details = source.figure_source_details(LABEL)
    expected = source_details(dict(zip(('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256'), (source.edition, source.sha256, source.verified_catalog_sha256, source.verified_staging_sha256))))
    codec = native_codec()
    if codec.dumps(details) != codec.dumps(expected):
        raise ValueError('Insert W/H source differs from the original independently reviewed figure')
    return {**result, KEY: review(values, details)}

def stored_review(values, release):
    return review(values, source_details(release))

def validate_context(values, context):
    if values is None:
        return
    if not isinstance(values, Mapping):
        raise ValueError('Insert geometry requires named dimensions')
    unit = values.get('unit')
    if type(unit) is not str or unit not in ('mm', 'in'):
        raise ValueError('Insert geometry requires explicit native mm or in')
    if unit != ('mm' if context.unit_system == 'SI' else 'in'):
        raise ValueError('Insert geometry length unit differs from the evaluation unit system')
    if context.unit_basis.get('length') not in (None, unit):
        raise ValueError('Insert geometry length conflicts with the evaluation dimension')
