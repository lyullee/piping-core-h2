"""Declared physical identity and evidence for Appendix I shutdown locations.

Exact coordinates and matched references establish software consistency only.
Survey, drawing, access and operation records still require actual qualification.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import Enum
from fractions import Fraction
import re
import unicodedata
from .provenance import SourceSnapshot, ProvenanceIdentity, owned_record, provenance_sha256
from .pl25_thermal import _exact as native_exact
from .report_store import validate_release
PENDING = ('actual_shutdown_survey_and_drawing_authority', 'actual_shutdown_access_and_operation_evidence', 'independent_engineering_approval')
SCALES = {'ft': Fraction(_piping_reference_rc3('rc3:b3112.shutdown_binding:20:24')), 'in': Fraction(_piping_reference_rc3('rc3:b3112.shutdown_binding:20:42'), _piping_reference_rc3('rc3:b3112.shutdown_binding:20:44')), 'm': Fraction(_piping_reference_rc3('rc3:b3112.shutdown_binding:20:62'), _piping_reference_rc3('rc3:b3112.shutdown_binding:20:67')), 'mm': Fraction(_piping_reference_rc3('rc3:b3112.shutdown_binding:20:87'), _piping_reference_rc3('rc3:b3112.shutdown_binding:20:89'))}

def _text(value, name):
    if type(value) is not str or not value.strip() or value != value.strip():
        raise ValueError(name + ' requires nonempty canonical text')
    return value

def alias_key(value):
    if type(value) is not str or not value.strip():
        raise ValueError('Location identity requires nonempty text')
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())

def exact(value):
    if isinstance(value, Enum):
        raise ValueError('A coordinate/distance cannot be an Enum')
    return native_exact(value)

def _flag(value, name):
    if value is not None and type(value) is not bool:
        raise ValueError(name + ' requires bool or None')

def _release(value):
    result = validate_release(value)
    if any((v is not None and type(v) is not str for v in result.values())):
        raise ValueError('Release fields require literal text')
    return {k: result.get(k) for k in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

@owned_record
@dataclass(frozen=True)
class ShutdownLocationBasis(ProvenanceIdentity):
    project_id: str
    target_id: str
    station_id: str
    location_id: str
    equipment_id: str
    coordinate_frame_id: str
    coordinates: tuple
    coordinate_unit: str
    drawing_points: tuple[Mapping, ...]
    outside_hydrogen_area: bool | None
    distance_from_station_limits_ft: object | None
    accessible: bool | None
    independently_operable: bool | None
    record_refs: tuple[Mapping, ...]
    source_release: Mapping
    aliases: tuple[str, ...] = ()
    schema: str = 'b3112.shutdown-location/1'
    record_authority: str = 'not_authenticated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        for name in _piping_reference('b3112.shutdown_binding:72:20'):
            _text(getattr(self, name), name)
        if type(self.coordinate_unit) is not str or self.coordinate_unit not in SCALES:
            raise ValueError('Use declared ft/in/m/mm coordinates in a common Cartesian frame')
        if not isinstance(self.coordinates, (tuple, list)) or len(self.coordinates) not in _piping_reference('b3112.shutdown_binding:76:89'):
            raise ValueError('Declare two or three exact Cartesian coordinates')
        coords = tuple((exact(v) for v in self.coordinates))
        if len(coords) == 2:
            coords = (*coords, Fraction(_piping_reference_rc3('rc3:b3112.shutdown_binding:81:51')))
        object.__setattr__(self, 'coordinates', coords)
        for name in ('outside_hydrogen_area', 'accessible', 'independently_operable'):
            _flag(getattr(self, name), name)
        distance = self.distance_from_station_limits_ft
        if distance is not None:
            distance = exact(distance)
            if distance < 0:
                raise ValueError('Station-boundary distance cannot be negative')
            object.__setattr__(self, 'distance_from_station_limits_ft', distance)
        if not isinstance(self.aliases, (tuple, list)) or any((type(a) is not str or not a.strip() for a in self.aliases)):
            raise ValueError('Aliases require an explicit list/tuple of nonempty text')
        names = [alias_key(self.location_id), *(alias_key(a) for a in self.aliases)]
        if len(names) != len(set(names)):
            raise ValueError('Duplicate canonical location alias')
        object.__setattr__(self, 'aliases', tuple(self.aliases))
        if not isinstance(self.drawing_points, (tuple, list)) or not self.drawing_points:
            raise ValueError('A documented location requires drawing points')
        points = []
        for point in self.drawing_points:
            if not isinstance(point, Mapping) or set(point) != {'drawing_id', 'revision', 'point_id'}:
                raise ValueError('Drawing point requires drawing_id/revision/point_id')
            points.append(SourceSnapshot({k: _text(point[k], k) for k in point}))
        if len({tuple((alias_key(p[k]) for k in ('drawing_id', 'revision', 'point_id'))) for p in points}) != len(points):
            raise ValueError('Duplicate drawing point')
        object.__setattr__(self, 'drawing_points', tuple(points))
        object.__setattr__(self, 'source_release', SourceSnapshot(_release(self.source_release)))
        for name, value in _piping_reference('b3112.shutdown_binding:103:26'):
            if type(getattr(self, name)) is not str or getattr(self, name) != value:
                raise ValueError('Unsupported location schema/authority claim')
        if not isinstance(self.record_refs, (tuple, list)):
            raise ValueError('Declare location evidence references')
        refs = {}
        common = {k: getattr(self, k) for k in ('project_id', 'target_id', 'station_id', 'location_id', 'equipment_id')}
        values = {'survey': dict(coordinate_frame_id=self.coordinate_frame_id, coordinates=self.coordinates, coordinate_unit=self.coordinate_unit, outside_hydrogen_area=self.outside_hydrogen_area, distance_from_station_limits_ft=self.distance_from_station_limits_ft), 'drawing': dict(drawing_points=self.drawing_points), 'access': dict(accessible=self.accessible), 'independent_operation': dict(independently_operable=self.independently_operable)}
        for ref in self.record_refs:
            if not isinstance(ref, Mapping):
                raise ValueError('Location reference requires a mapping')
            row = dict(ref)
            role = row.get('role')
            if type(role) is not str or role not in values or role in refs:
                raise ValueError('Missing/duplicate/foreign location evidence role')
            if any((type(row.get(k)) is not str or row[k] != v for k, v in common.items())):
                raise ValueError('Location reference belongs to another target/control')
            if _release(row.get('source_release')) != dict(self.source_release):
                raise ValueError('Location reference release differs')
            _text(row.get('uri'), 'record URI')
            if type(row.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', row['sha256']) is None:
                raise ValueError('Location reference requires SHA-256')
            for key, value in (('record_authority', 'not_authenticated'), ('engineering_approval', 'not_evaluated')):
                if type(row.get(key, value)) is not str or row.get(key, value) != value:
                    raise ValueError('A declared reference cannot grant authority/approval')
            for key, value in values[role].items():
                actual = row.get(key)
                if key == 'coordinates':
                    if not isinstance(actual, (tuple, list)):
                        raise ValueError('Survey coordinates missing')
                    actual = tuple((exact(v) for v in actual))
                    if len(actual) == 2:
                        actual = (*actual, Fraction(_piping_reference_rc3('rc3:b3112.shutdown_binding:133:63')))
                elif key == 'distance_from_station_limits_ft' and actual is not None:
                    actual = exact(actual)
                elif key == 'drawing_points':
                    if not isinstance(actual, (tuple, list)):
                        raise ValueError('Drawing points missing')
                    for point in actual:
                        if not isinstance(point, Mapping) or set(point) != {'drawing_id', 'revision', 'point_id'}:
                            raise ValueError('Drawing point identity missing')
                        for text in point.values():
                            _text(text, 'drawing point')
                    actual = tuple((SourceSnapshot(p) for p in actual))
                if key in ('outside_hydrogen_area', 'accessible', 'independently_operable'):
                    _flag(actual, key)
                if type(value) is str and type(actual) is not str:
                    raise ValueError('Location reference requires literal ' + key)
                if actual != value or key not in row:
                    raise ValueError('Location reference ' + key + ' differs')
            if role == 'survey':
                boundary = row.get('station_limits_ref')
                if not isinstance(boundary, Mapping) or type(boundary.get('station_id')) is not str or boundary.get('station_id') != self.station_id:
                    raise ValueError('Survey distance requires its station-limits reference')
                _text(boundary.get('uri'), 'station-limits URI')
                if type(boundary.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', boundary['sha256']) is None:
                    raise ValueError('Station-limits reference requires SHA-256')
            refs[role] = SourceSnapshot(row)
        if set(refs) != set(values):
            raise ValueError('Survey/drawing/access/independent-operation evidence roles are required')
        object.__setattr__(self, 'record_refs', tuple((refs[k] for k in values)))

    @property
    def coordinates_ft(self):
        return tuple((v * SCALES[self.coordinate_unit] for v in self.coordinates))

    @property
    def pending(self):
        return PENDING

def assess_locations(locations, location_basis=None):
    """Validate the whole declared inventory; never infer physical uniqueness from IDs."""
    from .app_i_compressor_shutdown import ShutdownLocation
    if locations is not None and (not isinstance(locations, (tuple, list))):
        raise ValueError('Shutdown locations require a list/tuple')
    if location_basis is not None and (not isinstance(location_basis, (tuple, list))):
        raise ValueError('Location basis requires a list/tuple')
    records = tuple(location_basis or ())
    if any((type(r) is not ShutdownLocationBasis for r in records)):
        raise ValueError('Location basis requires ShutdownLocationBasis records')
    records = tuple((replace(r) for r in records))
    aliases = {}
    coordinates = set()
    equipment = set()
    drawings = set()
    scope = None
    for record in records:
        current = (record.project_id, record.target_id, record.station_id, record.coordinate_frame_id, tuple(record.source_release.items()))
        if scope is not None and scope != current:
            raise ValueError('Shutdown locations require one project/target/station/frame/release')
        scope = current
        for name in (record.location_id, *record.aliases):
            key = alias_key(name)
            if key in aliases:
                raise ValueError('Duplicate physical shutdown location alias')
            aliases[key] = record
        if record.coordinates_ft in coordinates or alias_key(record.equipment_id) in equipment:
            raise ValueError('Duplicate physical shutdown location or control equipment')
        coordinates.add(record.coordinates_ft)
        equipment.add(alias_key(record.equipment_id))
        for point in record.drawing_points:
            key = tuple((alias_key(point[k]) for k in ('drawing_id', 'revision', 'point_id')))
            if key in drawings:
                raise ValueError('Duplicate physical shutdown drawing point')
            drawings.add(key)
    identities = set()
    objects = set()
    used = set()
    qualified = unknown = 0
    resolved = []
    for location in tuple(locations or ()):
        if not isinstance(location, ShutdownLocation):
            raise ValueError('Shutdown location requires a ShutdownLocation DTO')
        name = location.location_id
        key = None if name is None else alias_key(name)
        if id(location) in objects or (key is not None and key in identities):
            raise ValueError('Duplicate shutdown location identity')
        objects.add(id(location))
        if key is not None:
            identities.add(key)
        for value in (location.outside_hydrogen_area, location.independently_operable):
            _flag(value, 'location flag')
        distance = location.distance_from_station_limits_ft
        if distance is not None:
            distance = exact(distance)
            if distance < 0:
                raise ValueError('Station-boundary distance cannot be negative')
        within = None if distance is None else distance <= 500
        basis = aliases.get(key)
        accessible = None
        if basis is not None:
            if basis.location_id in used:
                raise ValueError('Duplicate physical shutdown location through aliases')
            used.add(basis.location_id)
            if location.outside_hydrogen_area is not basis.outside_hydrogen_area or location.independently_operable is not basis.independently_operable or distance != basis.distance_from_station_limits_ft:
                raise ValueError('Location declaration differs from its evidence basis')
            accessible = basis.accessible
            resolved.append(dict(requested_id=name, canonical_location_id=basis.location_id, equipment_id=basis.equipment_id, coordinates_ft=basis.coordinates_ft, drawing_points=basis.drawing_points, basis_sha256=provenance_sha256(basis)))
        flags = (location.outside_hydrogen_area, location.independently_operable, within, accessible)
        if False not in flags:
            if None in flags or basis is None:
                unknown += 1
            else:
                qualified += 1
    if {r.location_id for r in records} != used:
        raise ValueError(_piping_reference_rc3('rc3:b3112.shutdown_binding:218:63'))
    enough = True if qualified >= 2 else None if locations is None or qualified + unknown >= 2 else False
    return dict(enough=enough, qualified_locations=qualified, unresolved_locations=unknown, resolved=tuple(resolved), location_basis=records, pending=PENDING, engineering_approval='not_evaluated')

def _selected(wrapper, inputs, args, resolved):
    if wrapper != 'evaluate_appendix_i':
        return False
    from .api import ResultRef
    entry = args[0] if args else inputs.get('entry_point')
    if not resolved and isinstance(entry, ResultRef):
        return 'location_basis' in inputs
    if 'location_basis' in inputs and entry != 'review_emergency_shutdown':
        raise ValueError('Location basis belongs to emergency shutdown review')
    return entry == 'review_emergency_shutdown'

def request_binding(wrapper, inputs, args=(), *, project_id, source_release=None, target_id=None, resolved=False, **ignored):
    if not _selected(wrapper, inputs, args, resolved):
        return
    from .api import ResultRef
    records = inputs.get('location_basis')
    if records is None or (not resolved and isinstance(records, ResultRef)):
        return
    if not isinstance(records, (tuple, list)):
        raise ValueError('Location basis requires a list/tuple')
    for record in records:
        if not resolved and isinstance(record, ResultRef):
            continue
        if type(record) is not ShutdownLocationBasis:
            raise ValueError('Location basis requires ShutdownLocationBasis')
        if project_id is not None and record.project_id != project_id:
            raise ValueError('Shutdown location belongs to another project')
        if target_id is not None and record.target_id != target_id:
            raise ValueError('Shutdown location belongs to another target')
        if source_release is not None and dict(record.source_release) != _release(source_release):
            raise ValueError('Shutdown location belongs to another release')

def validate_stored_case(case, release, project_id):
    inputs = case.get('inputs', {})
    args = case.get('args', ())
    if not _selected(case.get('wrapper'), inputs, args, True):
        result = case.get('result')
        if isinstance(result, Mapping) and 'shutdown_location_assessment' in result:
            raise ValueError('Unexpected shutdown location assessment on another operation')
        return
    request_binding(case['wrapper'], inputs, args, project_id=project_id, source_release=release, resolved=True)
    from .app_i_compressor_shutdown import review_emergency_shutdown
    values = dict(inputs)
    native_args = tuple(args[1:]) if args else ()
    if not args:
        values.pop('entry_point', None)
    expected = review_emergency_shutdown(*native_args, **values)
    result = case.get('result')
    if not isinstance(result, Mapping) or result.get('review') != expected or result.get('findings') != expected:
        raise ValueError('Stored emergency-shutdown findings differ from their inputs')
    expected_assessment = assess_locations(inputs.get('locations'), inputs.get('location_basis')) if values.get('transmission_station') is True else None
    if result.get('shutdown_location_assessment') != expected_assessment:
        raise ValueError('Stored shutdown identity/evidence assessment differs')

def shutdown_pending(result):
    if isinstance(result, Mapping) and result.get('shutdown_location_assessment') is not None:
        return PENDING
    return ()
