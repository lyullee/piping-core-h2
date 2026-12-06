"""Declared IP-3.4 branch identity and credited-metal provenance.

This contract binds exact native calculations to declared drawing objects and
captured provider calls. It cannot authenticate a drawing, qualify an engine,
prove spatial containment or grant engineering approval. Missing declarations
stay pending; contradictory supplied declarations are rejected.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from fractions import Fraction as F
import re
from .provenance import SourceSnapshot, provenance_sha256
from .evaluation import Evaluation, CheckResult, boolean_status
from .codec import native_codec
from .evidence_store import Evidence
from .repositories import normalized_release as _normalized_release
VERSION = 'b3112.branch-reinforcement-basis/1'
ASSESSMENT = 'b3112.branch-reinforcement-assessment/1'
WRAPPERS = ('review_ip_branch_reinforcement', 'review_ip_branch_external_pressure')
AUTHORITY = ('actual_branch_geometry_and_source_authority', 'actual_weld_added_metal_eligibility', 'independent_engineering_approval')

def normalized_release(value):
    value = _normalized_release(value)
    return {k: value[k] for k in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

def _text(value, name):
    if type(value) is not str or not value.strip() or value != value.strip():
        raise ValueError(name + ' requires canonical native text')
    return value

def _same(left, right):
    codec = native_codec()
    return codec.dumps(left) == codec.dumps(right)

def _inventory(values, name):
    if not isinstance(values, (tuple, list)):
        raise ValueError(name + ' requires an explicit sequence')
    values = tuple((_text(v, name) for v in values))
    if len(set(values)) != len(values):
        raise ValueError('Duplicate ' + name)
    return values

def branch_reinforcement_basis(context, *, joint_id, zone_id, member_ids, records=(), expected_zone_ids=(), inventory_complete=None):
    """Own a versioned record bundle without changing existing core DTOs."""
    value = dict(schema=VERSION, context=context, joint_id=joint_id, zone_id=zone_id, member_ids=member_ids, records=records, expected_zone_ids=expected_zone_ids, inventory_complete=inventory_complete, engineering_approval='not_evaluated')
    return _basis(value)

def _basis(value):
    from .application import EvalContext
    keys = _piping_reference('b3112.branch_binding:61:11')
    if not isinstance(value, Mapping) or set(value) != keys or type(value['schema']) is not str or (value['schema'] != VERSION) or (type(value['engineering_approval']) is not str) or (value['engineering_approval'] != 'not_evaluated'):
        raise ValueError('Invalid branch reinforcement basis schema/approval')
    ctx = value['context']
    if type(ctx) is not EvalContext:
        raise ValueError('Branch basis requires EvalContext')
    if _text(value['joint_id'], 'joint ID') != ctx.target_id:
        raise ValueError('Joint ID differs from evaluation target')
    zone = _text(value['zone_id'], 'zone ID')
    members = value['member_ids']
    if not isinstance(members, Mapping) or set(members) != {'run', 'branch'}:
        raise ValueError('Both member identities are required')
    if len({_text(v, 'member ID') for v in members.values()}) != 2:
        raise ValueError(_piping_reference_rc3('rc3:b3112.branch_binding:78:25'))
    zones = _inventory(value['expected_zone_ids'], 'expected zone ID')
    if zones and zone not in zones:
        raise ValueError('Zone is outside the expected inventory')
    flag = value['inventory_complete']
    if flag is not None and type(flag) is not bool:
        raise ValueError('Inventory completeness requires bool or None')
    if flag is True and (not zones):
        raise ValueError('An asserted complete inventory cannot be empty')
    if not isinstance(value['records'], (tuple, list)):
        raise ValueError('Branch records require a sequence')
    ids = []
    for record in value['records']:
        if type(record) is not Evidence or record.kind not in ('branch_geometry', 'branch_member', 'branch_added_metal'):
            raise ValueError('Unsupported branch evidence kind')
        _text(record.evidence_id, 'evidence ID')
        ids.append(record.evidence_id)
        if record.evidence_id not in ctx.evidence_ids:
            raise ValueError('Branch record is outside the context evidence inventory')
        for key, expected in dict(project_id=ctx.project_id, snapshot_id=ctx.snapshot_id, target_id=ctx.target_id, joint_id=value['joint_id'], zone_id=zone).items():
            if _text(record.payload.get(key), key) != expected:
                raise ValueError('Branch evidence differs in ' + key)
        if normalized_release(record.payload.get('source_release')) != dict(ctx.release):
            raise ValueError('Branch evidence release differs from context')
        _text(record.payload.get('record_revision'), 'record revision')
        for ref in record.external_refs:
            if set(ref) != {'uri', 'sha256', 'revision'} or type(ref.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', ref['sha256']) is None:
                raise ValueError('Branch source reference requires URI/SHA-256/revision')
            _text(ref['uri'], 'source URI')
            _text(ref['revision'], 'source revision')
        for ref in record.source_refs:
            from .source_binding import SourceRef
            source = SourceRef(**dict(ref))
            if normalized_release(source.release) != dict(ctx.release):
                raise ValueError('Branch positioned source uses a different release')
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate branch evidence ID')
    return SourceSnapshot({**value, 'records': tuple(value['records']), 'expected_zone_ids': zones})

def request_binding(wrapper, inputs, args=(), *, project_id=None, target_id=None, source_release=None, unit_basis=None, context=None, resolved=False):
    if wrapper not in WRAPPERS:
        return
    value = inputs.get('reinforcement_basis')
    if value is None:
        return
    from .api import ResultRef, _map_refs
    refs = []
    _map_refs(value, lambda ref, path: refs.append(ref), rebuild=False)
    if refs and (not resolved):
        ctx = value.get('context') if isinstance(value, Mapping) else None
    else:
        if refs:
            raise ValueError('Unresolved branch evidence reference')
        ctx = _basis(value)['context']
    from .application import EvalContext
    if type(ctx) is not EvalContext:
        raise ValueError('Branch basis requires EvalContext')
    if context is not None and (not _same(ctx, context)):
        raise ValueError('Branch context differs from the actual caller context')
    for name, expected in (('project_id', project_id), ('target_id', target_id)):
        if expected is not None and getattr(ctx, name) != expected:
            raise ValueError('Branch context differs in ' + name)
    if source_release is not None and dict(ctx.release) != normalized_release(source_release):
        raise ValueError('Branch context release differs from the executing source')
    if unit_basis is not None and dict(ctx.unit_basis) != dict(unit_basis):
        raise ValueError('Branch context unit frame differs from the caller')

def _drawing(value):
    if value is None:
        return None
    if not isinstance(value, Mapping) or set(value) != {'drawing_id', 'revision', 'object_id', 'coordinate_frame_id'}:
        raise ValueError('Geometry identity requires drawing/revision/object/coordinate frame')
    return tuple((_text(value[k], k) for k in ('drawing_id', 'revision', 'object_id', 'coordinate_frame_id')))

def _quantity(value, ctx, dimension, role):
    from .boundary import Quantity
    if type(value) is not Quantity:
        raise ValueError(role + ' requires an exact Quantity')
    unit = ctx.unit_basis.get('length') + '^2' if dimension == 'area' and ctx.unit_basis.get('length') else ctx.unit_basis.get(dimension)
    if dimension == 'dimensionless':
        unit = '1'
    if unit is None:
        raise ValueError('Branch context has no consuming ' + dimension + ' unit')
    return value.to_core(unit=unit, dimension=dimension, role=role)

def _external(packet, ctx, member, wall, diameter):
    """Pure provider request/result replay: never call a live engine on read."""
    if not isinstance(packet, Mapping) or set(packet) != {'schema', 'project_id', 'source_release', 'case', 'engineering_approval'}:
        raise ValueError('Invalid captured external-pressure evidence')
    if packet['schema'] != 'b3112.external-pressure-evidence/1' or packet['engineering_approval'] != 'not_evaluated':
        raise ValueError('Unsupported external-pressure evidence version/approval')
    if packet['project_id'] is not None and packet['project_id'] != ctx.project_id:
        raise ValueError('External pressure evidence belongs to another project')
    if normalized_release(packet['source_release']) != dict(ctx.release):
        raise ValueError('External pressure evidence uses another source release')
    case = packet['case']
    if not isinstance(case, Mapping) or case.get('wrapper') != 'review_ip_external_pressure':
        raise ValueError('Wrong external-pressure evidence operation')
    from .ip32_external_pressure import validate_stored_case
    validate_stored_case(case, packet['source_release'])
    review = case['result']['review']
    if review.request is None or review.result is None:
        return None
    design = review.request.design
    if F(design.trial_wall_t) != wall or F(design.outside_diameter) != diameter:
        raise ValueError('External pressure trial wall/diameter differs from its member')
    binding = case.get('provider_bindings', {}).get('engine')
    if binding is None:
        return None
    units = binding['descriptor'].unit_basis
    for dimension in ('length', 'pressure', 'stress'):
        if ctx.unit_basis.get(dimension) != units[dimension]:
            raise ValueError('External pressure provider unit frame differs from branch')
    declared = member.get('external_design')
    if not _same(declared, design):
        raise ValueError('External pressure design is not bound to the declared member')
    if design.ix1a_allowable_stress is not None and _quantity(member['S'], ctx, 'stress', 'basic_allowable_stress') != F(design.ix1a_allowable_stress):
        raise ValueError('External pressure material stress differs from its member S')
    if packet['project_id'] is None:
        return None
    return review.status == 'trial_meets'

def capture_external_pressure(case, *, project_id, release):
    from .ip32_external_pressure import validate_stored_case
    validate_stored_case(case, release)
    return SourceSnapshot(dict(schema='b3112.external-pressure-evidence/1', project_id=project_id, source_release=normalized_release(release), case=case, engineering_approval='not_evaluated'))

def assess_branch(request, review, pressure_wall_basis, reinforcement_basis, *, release=None, work_controls=None):
    """Bind declared numeric credits; retain actual authority obligations."""
    from .gr52_operations import _work_control_finding
    names = ('ring_width_constant', 'vent_hole_per_gr349g', 'reinforcement_material_differs', 'reinforcement_material_compatible')
    controls = dict.fromkeys(names) if work_controls is None else dict(work_controls)
    if set(controls) != set(names):
        raise ValueError('Unexpected branch work-control inventory')
    findings = tuple((_work_control_finding(name, 'IP-3.4.2', request.ring_thickness > 0, controls[name], page=102) for name in names[:2]))
    findings += (_work_control_finding('reinforcement_material_compatible', 'IP-3.4.2', controls[names[_piping_reference_rc3('rc3:b3112.branch_binding:212:99')]], controls[names[_piping_reference_rc3('rc3:b3112.branch_binding:212:118')]], page=_piping_reference_rc3('rc3:b3112.branch_binding:212:127')),)

    def native_checks(target):
        return tuple((CheckResult(target, 'native:' + f.field, f.status, 'Captured native branch work control') for f in findings))
    if reinforcement_basis is None:
        return SourceSnapshot(dict(schema=ASSESSMENT, context=None, zone_id=None, basis=None, evaluation=Evaluation('IP-3.4 reinforcement declarations', ('unidentified_branch',), (CheckResult('unidentified_branch', 'numeric_area', boolean_status(review.area_meets), 'Numeric area balance only'), CheckResult('unidentified_branch', 'identity', 'needs_evidence', 'Joint/zone/member/source evidence not supplied'), *native_checks('unidentified_branch'))), allocations=(), pending=('branch_identity_and_source_evidence', *AUTHORITY), engineering_approval='not_evaluated'))
    basis = _basis(reinforcement_basis)
    ctx = basis['context']
    zone = basis['zone_id']
    checks = []
    allocations = []
    if release is not None and dict(ctx.release) != normalized_release(release):
        raise ValueError('Branch basis release differs from the executing source')
    from dataclasses import replace
    from .ip34_welded_branch import _calculate_reinforcement, _exact_calculated_pressure_walls
    from .ip32_straight_pipe import calculate_straight_pipe
    from .exact import decimal_exact
    straight = {}
    for role, calculation in pressure_wall_basis.get('straight_pipe_inputs', {}).items():
        if role not in ('run', 'branch') or request.external_pressure:
            raise ValueError('Invalid pressure-wall calculation role')
        E = F(pressure_wall_basis['base_quality_factors'][role])
        W = F(pressure_wall_basis['weld_strength_reduction_factors'].get(role, _piping_reference_rc3('rc3:b3112.branch_binding:231:132')))
        straight[role] = calculate_straight_pipe(replace(calculation, quality_factor=decimal_exact(E * W)))
        if not _same(straight[role], pressure_wall_basis['straight_pipe_reviews'][role]):
            raise ValueError('Pressure-wall review differs from its S/E/W calculation')
        if straight[role].pressure_design_wall != pressure_wall_basis['applied_' + role + '_pressure_wall']:
            raise ValueError('Applied pressure wall differs from its actual calculation')
    if not _same(_exact_calculated_pressure_walls(straight), pressure_wall_basis.get('exact_calculated_pressure_walls', {})):
        raise ValueError('Exact pressure wall differs from its calculation')
    applied = replace(request, **{role + '_pressure_wall': pressure_wall_basis['applied_' + role + '_pressure_wall'] for role in ('run', 'branch')})
    recomputed = _calculate_reinforcement(applied, exact_pressure_walls=pressure_wall_basis.get('exact_calculated_pressure_walls', {}))
    if not _same(recomputed, review):
        raise ValueError('Branch review differs from its applied wall/geometry calculation')

    def check(name, value, detail='Declared check only'):
        checks.append(CheckResult(zone, name, boolean_status(value), detail))
    check('numeric_area', review.area_meets, 'Numeric area balance only')
    checks.extend(native_checks(zone))
    check('inventory_complete', basis['inventory_complete'], 'Expected governing-zone inventory authority remains separate')
    records = basis['records']
    geometry = []
    members = {}
    metals = {}
    common = {'project_id', 'snapshot_id', 'target_id', 'joint_id', 'zone_id', 'source_release', 'record_revision'}
    for record in records:
        row = record.payload
        check('source:' + record.evidence_id, True if record.external_refs else None, 'Declared source reference required')
        if record.kind == 'branch_geometry':
            if set(row) - common != {'request_sha256', 'geometry_identity', 'quantities', 'angle_degrees'}:
                raise ValueError('Unexpected branch geometry evidence fields')
            geometry.append(record)
            if row['request_sha256'] != provenance_sha256(request):
                raise ValueError('Geometry evidence differs from the original request')
            check('geometry_object', True if _drawing(row['geometry_identity']) else None, 'Actual drawing geometry is not authenticated')
            values = dict(run_od=request.branch.run_od, run_wall=request.branch.run_wall, branch_od=request.branch.branch_od, branch_wall=request.branch_wall, allowance=request.allowance)
            if not isinstance(row['quantities'], Mapping) or set(row['quantities']) != set(values):
                raise ValueError('Geometry quantity inventory differs')
            for key, value in values.items():
                if _quantity(row['quantities'][key], ctx, 'length', key) != F(value):
                    raise ValueError('Geometry quantity differs in ' + key)
            from decimal import Decimal
            if type(row['angle_degrees']) is not Decimal or row['angle_degrees'] != request.branch.angle_degrees:
                raise ValueError('Geometry angle differs from request')
        elif record.kind == 'branch_member':
            allowed = _piping_reference('b3112.branch_binding:264:20')
            if set(row) - common != allowed:
                raise ValueError('Unexpected branch member evidence fields')
            role = row['member_role']
            if type(role) is not str or role not in ('run', 'branch') or role in members:
                raise ValueError('Duplicate/invalid branch member role')
            members[role] = record
            if _text(row['member_id'], 'member ID') != basis['member_ids'][role]:
                raise ValueError('Wrong branch member identity')
            S = _quantity(row['S'], ctx, 'stress', 'basic_allowable_stress')
            E = _quantity(row['E'], ctx, 'dimensionless', 'joint_factor')
            W = _quantity(row['W'], ctx, 'dimensionless', 'weld_strength_reduction_factor')
            wall = _quantity(row['pressure_wall'], ctx, 'length', 'pressure_wall')
            if S != F(getattr(request, role + '_allowable_stress')) or not 0 < E <= 1 or (not 0 < W <= 1) or (wall < 0):
                raise ValueError('Member S/E/W/wall contradicts its numeric contract')
            exact = pressure_wall_basis.get('exact_calculated_pressure_walls', {})
            expected = exact.get(role + '_pressure_wall', F(pressure_wall_basis['applied_' + role + '_pressure_wall']))
            if wall != expected:
                raise ValueError('Member pressure-wall evidence differs from the applied exact wall')
            mode = row['stress_basis']
            required = pressure_wall_basis[role + '_stress_basis']
            if type(mode) is not str or mode not in ('S', 'SEW'):
                raise ValueError('Declare S or SEW pressure-wall stress basis')
            if mode == 'S' and (E != 1 or W != 1 or required == 'SEW_required'):
                raise ValueError('S-only pressure wall conflicts with required factors')
            check(role + ':intersection_basis', None if required == 'intersection_evidence_required' else True, 'Longitudinal weld intersection must be established')
            origin = row['wall_origin']
            if type(origin) is not str or origin not in ('internal_calculation', 'external_engine', 'supplied_unverified'):
                raise ValueError('Unknown pressure-wall origin')
            calc = pressure_wall_basis.get('straight_pipe_inputs', {}).get(role)
            if origin == 'internal_calculation':
                if request.external_pressure:
                    raise ValueError('Internal-pressure equation is not an external-pressure wall qualification')
                if calc is None:
                    raise ValueError('Declared internal wall has no recorded calculation')
                actualE = pressure_wall_basis['base_quality_factors'][role]
                actualW = pressure_wall_basis['weld_strength_reduction_factors'].get(role, 1)
                if S != F(calc.allowable_stress) or E != F(actualE) or W != F(actualW):
                    raise ValueError('Member S/E/W differs from the actual wall calculation')
                temp = row['design_temperature']
                if temp is None:
                    check(role + ':temperature', None, 'Member design-temperature evidence missing')
                else:
                    from .boundary import Quantity
                    if type(temp) is not Quantity or temp.to_core(unit=calc.temperature_unit.value, dimension='temperature', role='design_temperature') != F(calc.temperature):
                        raise ValueError('Member temperature differs from its wall calculation')
                if row['external_pressure_evidence'] is not None or row['external_design'] is not None:
                    raise ValueError('Unused external wall evidence')
                check(role + ':wall_trace', True)
            elif origin == 'external_engine':
                if not request.external_pressure:
                    raise ValueError('External-pressure trial cannot qualify an internal-pressure wall')
                if calc is not None:
                    raise ValueError(_piping_reference_rc3('rc3:b3112.branch_binding:303:53'))
                if row['external_pressure_evidence'] is None:
                    check(role + ':wall_trace', None, 'External-pressure provider evidence missing')
                else:
                    check(role + ':wall_trace', _external(row['external_pressure_evidence'], ctx, row, wall, F(getattr(request.branch, role + '_od'))), 'Trial wall verification only; engine qualification remains open')
                    design = row['external_design']
                    temp = row['design_temperature']
                    if temp is None:
                        check(role + ':temperature', None, 'Member design-temperature evidence missing')
                    elif design is None:
                        raise ValueError('External wall temperature has no design')
                    else:
                        from .boundary import Quantity
                        if type(temp) is not Quantity or temp.to_core(unit=design.temperature_unit.value if hasattr(design.temperature_unit, 'value') else design.temperature_unit, dimension='temperature', role='design_temperature') != F(design.design_temperature):
                            raise ValueError('Member temperature differs from external-pressure design')
                check(role + ':engine_qualification', None, 'Actual external engine and trial-wall applicability require technical qualification')
            else:
                if calc is not None or row['external_pressure_evidence'] is not None or row['external_design'] is not None:
                    raise ValueError('Supplied unverified wall has unused calculation evidence')
                if row['design_temperature'] is not None:
                    raise ValueError('Unverified wall cannot consume design-temperature evidence')
                check(role + ':wall_trace', None, _piping_reference_rc3('rc3:b3112.branch_binding:319:46'))
        else:
            allowed = _piping_reference('b3112.branch_binding:320:20')
            if set(row) - common != allowed:
                raise ValueError('Unexpected added-metal evidence fields')
            index = row['index']
            if type(index) is not int or not 0 <= index < len(request.added_metal) or index in metals:
                raise ValueError('Duplicate/unused added-metal allocation index')
            metals[index] = record
            item = request.added_metal[index]
            for name in ('allocation_id', 'metal_id', 'weld_id', 'region_id'):
                _text(row[name], name)
            if _quantity(row['area'], ctx, 'area', 'added_area') != F(item.area) or _quantity(row['allowable_stress'], ctx, 'stress', 'added_allowable_stress') != F(item.allowable_stress):
                raise ValueError('Added-metal evidence differs from its credited area/stress')
            drawing = _drawing(row['geometry_identity'])
            check('metal:' + str(index) + ':geometry', True if drawing else None, 'Actual credited geometry requires independent verification')
            for flag in ('within_zone', 'attached', 'weld_dimensions_valid'):
                check('metal:' + str(index) + ':' + flag, row[flag], 'Declared eligibility; physical evidence authority remains open')
            allocations.append(dict(index=index, allocation_id=row['allocation_id'], metal_id=row['metal_id'], weld_id=row['weld_id'], region_id=row['region_id'], geometry_identity=drawing))
    if len(geometry) > 1:
        raise ValueError('Duplicate branch geometry record')
    if not geometry:
        check('geometry_record', None, 'Geometry identity and request binding missing')
    for role in ('run', 'branch'):
        if role not in members:
            check(role + ':record', None, 'Member identity and S/E/W/wall sources missing')
    if len(members) == 2:
        designs = [members[r].payload['external_design'] for r in ('run', 'branch')]
        if all((d is not None for d in designs)):
            from .boundary import Quantity
            a, b = designs
            ta = Quantity(a.design_temperature, a.temperature_unit.value if hasattr(a.temperature_unit, 'value') else a.temperature_unit, 'temperature', 'design_temperature')
            tb = Quantity(b.design_temperature, b.temperature_unit.value if hasattr(b.temperature_unit, 'value') else b.temperature_unit, 'temperature', 'design_temperature')
            if F(a.external_design_pressure) != F(b.external_design_pressure) or a.bpvc_edition != b.bpvc_edition or ta.to_core(unit='K', dimension='temperature', role='design_temperature') != tb.to_core(unit='K', dimension='temperature', role='design_temperature'):
                raise ValueError('External member joint pressure/temperature/BPVC edition conflict')
    for index in range(len(request.added_metal)):
        if index not in metals:
            check('metal:' + str(index) + ':record', None, 'Credited added-metal allocation evidence missing')
    for name in ('allocation_id', 'region_id'):
        if len({row[name] for row in allocations}) != len(allocations):
            raise ValueError('Duplicate added-metal ' + name)
    drawings = [row['geometry_identity'] for row in allocations if row['geometry_identity'] is not None]
    check('physical_region_unique', len(drawings) == len(set(drawings)), 'Repeated physical drawing object cannot be credited twice')
    for name in AUTHORITY:
        check(name, None, 'Actual records, technical review and approval are external obligations')
    evaluation = Evaluation('IP-3.4 reinforcement declarations', (zone,), tuple(checks))
    pending = tuple((c.check_id for c in checks if c.status == 'needs_evidence'))
    return SourceSnapshot(dict(schema=ASSESSMENT, context=ctx, zone_id=zone, basis=basis, request=request, review=review, pressure_wall_basis=pressure_wall_basis, work_controls=controls, evaluation=evaluation, allocations=tuple(allocations), pending=pending, engineering_approval='not_evaluated'))

def evaluate_branch_coverage(expected_zone_ids, assessments, *, project_id, release):
    """Compare the explicit governing-zone inventory; never infer empty success."""
    zones = _inventory(expected_zone_ids, 'expected zone ID')
    _text(project_id, 'project ID')
    if not isinstance(assessments, (tuple, list)):
        raise ValueError('Assessments require an explicit sequence')
    checks = []
    seen = set()
    regions = set()
    drawings = set()
    for result in assessments:
        if not isinstance(result, Mapping) or result.get('schema') != ASSESSMENT or result.get('engineering_approval') != 'not_evaluated':
            raise ValueError('Invalid branch coverage assessment')
        basis = result.get('basis')
        ctx = result.get('context')
        zone = result.get('zone_id')
        if basis is None or ctx is None:
            raise ValueError('Coverage requires an identified branch assessment')
        _basis(basis)
        regenerated = assess_branch(result['request'], result['review'], result['pressure_wall_basis'], basis, release=release, work_controls=result['work_controls'])
        if not _same(result, regenerated):
            raise ValueError('Coverage assessment contradicts its declared record bundle')
        if ctx.project_id != project_id or dict(ctx.release) != normalized_release(release):
            raise ValueError('Mixed project/release coverage')
        if zone not in zones or zone in seen:
            raise ValueError('Duplicate/extra governing-zone result')
        if basis['expected_zone_ids'] != zones:
            raise ValueError('Branch and coverage governing inventories differ')
        seen.add(zone)
        duplicate = False
        for row in result['allocations']:
            region = (ctx.project_id, row['region_id'])
            drawing = row['geometry_identity']
            if region in regions or (drawing is not None and drawing in drawings):
                duplicate = True
            regions.add(region)
            if drawing is not None:
                drawings.add(drawing)
        status = 'not_met' if duplicate else result['evaluation'].status
        checks.append(CheckResult(zone, 'governing_zone', status, 'Repeated credited physical region' if duplicate else 'Declared branch assessment; external authority retained'))
    return Evaluation('IP-3.4 governing zone coverage', zones, tuple(checks))

def branch_pending(result):
    assessment = result.get('branch_assessment') if isinstance(result, Mapping) else None
    return tuple(assessment['pending']) if isinstance(assessment, Mapping) else ()
