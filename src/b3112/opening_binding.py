"""Declared IP-3.5 area scope; never authenticates BPVC or physical geometry."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from fractions import Fraction
from inspect import signature
import re
from .branch_binding import _text, _inventory, _same, _drawing, _quantity, normalized_release
from .provenance import SourceSnapshot, provenance_sha256
from .evidence_store import Evidence
from .evaluation import Evaluation, CheckResult, boolean_status
VERSION = 'b3112.closure-opening-basis/1'
AUTHORITY = ('actual_opening_geometry_and_source_authority', 'independent_engineering_approval')

def normalized_inputs(inputs):
    from .ip35_openings import review_closure_opening
    bound = signature(review_closure_opening).bind(**inputs)
    bound.apply_defaults()
    return SourceSnapshot(bound.arguments)

def closure_opening_basis(context, *, zone_id, material_id, expected_regions, records=(), inventory_complete=None):
    """expected_regions maps every governing plane to left/right region IDs."""
    return _basis(dict(schema=VERSION, context=context, zone_id=zone_id, material_id=material_id, expected_regions=expected_regions, records=records, inventory_complete=inventory_complete, engineering_approval='not_evaluated'))

def _basis(value):
    from .application import EvalContext
    keys = {'schema', 'context', 'zone_id', 'material_id', 'expected_regions', 'records', 'inventory_complete', 'engineering_approval'}
    if not isinstance(value, Mapping) or set(value) != keys or value['schema'] != VERSION or (value['engineering_approval'] != 'not_evaluated') or (type(value['context']) is not EvalContext):
        raise ValueError('Invalid closure opening basis/context/approval')
    ctx = value['context']
    for name in ('zone_id', 'material_id'):
        _text(value[name], name)
    expected = value['expected_regions']
    if not isinstance(expected, Mapping):
        raise ValueError('Expected planes require a mapping')
    for plane, sides in expected.items():
        _text(plane, 'plane ID')
        if not isinstance(sides, Mapping) or set(sides) != {'left', 'right'}:
            raise ValueError('Each plane requires both side inventories')
        ids = tuple((x for side in ('left', 'right') for x in _inventory(sides[side], 'region ID')))
        if len(set(ids)) != len(ids):
            raise ValueError(_piping_reference_rc3('rc3:b3112.opening_binding:49:54'))
    flag = value['inventory_complete']
    boolean_status(flag)
    records = value['records']
    if not isinstance(records, (tuple, list)):
        raise ValueError('Opening records require an explicit sequence')
    seen = set()
    for record in records:
        if type(record) is not Evidence or record.kind not in ('opening_request', 'opening_plane', 'opening_region'):
            raise ValueError('Unsupported opening evidence record')
        if record.evidence_id in seen:
            raise ValueError('Duplicate opening evidence ID')
        seen.add(record.evidence_id)
        p = record.payload
        for name in ('project_id', 'snapshot_id', 'target_id'):
            if p.get(name) != getattr(ctx, name):
                raise ValueError('Opening record differs in ' + name)
        if normalized_release(p.get('source_release')) != dict(ctx.release):
            raise ValueError('Opening source release differs')
        for name in ('zone_id', 'material_id'):
            if p.get(name) != value[name]:
                raise ValueError('Opening record differs in ' + name)
        _text(p.get('record_revision'), 'record revision')
        if not record.source_refs and (not record.external_refs):
            raise ValueError('Opening record needs declared source references')
        for ref in record.external_refs:
            if set(ref) != {'uri', 'sha256', 'revision'} or type(ref.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', ref['sha256']) is None:
                raise ValueError('Opening external source requires URI/SHA-256/revision')
            _text(ref['uri'], 'source URI')
            _text(ref['revision'], 'source revision')
        for ref in record.source_refs:
            from .source_binding import SourceRef
            source = SourceRef(**dict(ref))
            if normalized_release(source.release) != dict(ctx.release):
                raise ValueError('Opening positioned source release differs')
        if _drawing(p.get('geometry')) is None:
            raise ValueError('Opening geometry identity is required')
    return SourceSnapshot(value)

def capture_bpvc_plane(request_payload, *, plane_id, provider_id, provider_version, required_area=None, status='calculated'):
    """See the public API and extraction documentation."""
    for name, value in (('plane ID', plane_id), ('provider ID', provider_id), ('provider version', provider_version)):
        _text(value, name)
    if plane_id not in request_payload['expected_regions']:
        raise ValueError('BPVC plane outside original inventory')
    request = dict(original_request_sha256=provenance_sha256(request_payload), plane_id=plane_id, inputs=request_payload['external_inputs'], method=request_payload['bpvc_method'], edition=request_payload['bpvc_edition'], unit_basis=request_payload.get('external_unit_basis'), provider_id=provider_id, provider_version=provider_version)
    if type(status) is not str or status not in ('calculated', 'needs_evidence', 'error'):
        raise ValueError('Unsupported BPVC calculation status')
    if (status == 'calculated') != (required_area is not None):
        raise ValueError('BPVC output must agree with calculation status')
    return SourceSnapshot(dict(schema='b3112.bpvc-opening-plane-capture/1', request=request, result=dict(request_sha256=provenance_sha256(request), status=status, required_area=required_area), engineering_approval='not_evaluated'))

def _bpvc_status(capture, original, plane, area, ctx):
    if capture is None:
        return 'needs_evidence'
    if not isinstance(capture, Mapping) or set(capture) != {'schema', 'request', 'result', 'engineering_approval'} or capture['schema'] != 'b3112.bpvc-opening-plane-capture/1' or (capture['engineering_approval'] != 'not_evaluated'):
        raise ValueError('Invalid BPVC opening capture schema/approval')
    request, result = (capture['request'], capture['result'])
    if not isinstance(request, Mapping) or set(request) != _piping_reference('b3112.opening_binding:103:56'):
        raise ValueError('Invalid BPVC captured request')
    if not isinstance(result, Mapping) or set(result) != {'request_sha256', 'status', 'required_area'}:
        raise ValueError('Invalid BPVC captured result')
    expected = capture_bpvc_plane(original, plane_id=plane, provider_id=request['provider_id'], provider_version=request['provider_version'], required_area=result['required_area'], status=result['status'])
    if not _same(capture, expected):
        raise ValueError('BPVC capture differs from original request/result digest')
    if result['status'] == 'calculated':
        consumed = _quantity(result['required_area'], ctx, 'area', 'required_area')
        if consumed < 0 or consumed != area:
            raise ValueError('BPVC captured result differs from consumed plane area')
        units = request['unit_basis']
        if units is None or (isinstance(units, Mapping) and (not units)):
            return 'needs_evidence'
        from .boundary import UNITS
        if not isinstance(units, Mapping) or any((type(d) is not str or d not in UNITS or type(u) is not str or (u not in UNITS[d]) for d, u in units.items())):
            raise ValueError('BPVC captured input unit frame is invalid')
        return 'met'
    return result['status']

def request_binding(wrapper, inputs, args=(), *, project_id=None, source_release=None, context=None, resolved=False):
    if wrapper != 'review_ip_closure_opening' or inputs.get('opening_basis') is None:
        return
    value = inputs['opening_basis']
    from .api import _map_refs
    refs = []
    _map_refs(value, lambda ref, path: refs.append(ref), rebuild=False)
    if refs and resolved:
        raise ValueError('Unresolved opening evidence reference')
    ctx = value.get('context') if refs and isinstance(value, Mapping) else _basis(value)['context']
    from .application import EvalContext
    if type(ctx) is not EvalContext:
        raise ValueError('Opening basis requires EvalContext')
    if project_id is not None and ctx.project_id != project_id:
        raise ValueError('Opening project differs')
    if source_release is not None and dict(ctx.release) != normalized_release(source_release):
        raise ValueError('Opening executing release differs')
    if context is not None and (not _same(ctx, context)):
        raise ValueError('Opening caller context differs')

def assess_opening(inputs, review, basis, *, release=None):
    """Bind declared area inputs and complete inventories, independently of local math."""
    checks = []
    pending = []
    target = 'unidentified_opening'

    def add(name, value, detail):
        status = boolean_status(value)
        checks.append(CheckResult(target, name, status, detail))
        if status == 'needs_evidence':
            pending.append(name)
    captured = None
    if basis is None:
        add('opening_identity_and_source_evidence', None, 'Original request and whole-plane/region records absent')
    else:
        captured = _basis(basis)
        ctx = captured['context']
        target = ctx.target_id
        if release is not None and dict(ctx.release) != normalized_release(release):
            raise ValueError('Opening release differs from execution')
        records = captured['records']
        expected = captured['expected_regions']
        requests = [r for r in records if r.kind == 'opening_request']
        if len(requests) > 1:
            raise ValueError('Opening has duplicate original requests')
        request = requests[0].payload if requests else None
        digest = None
        if request is not None:
            if not _same(request.get('inputs'), normalized_inputs(inputs)):
                raise ValueError('Opening original request differs from consumed inputs')
            if not _same(request.get('expected_regions'), expected):
                raise ValueError('Opening inventory differs from original request')
            if review.route == 'area_review':
                if not isinstance(request.get('external_inputs'), Mapping) or not request['external_inputs']:
                    raise ValueError('BPVC original input inventory is required')
                _text(request.get('bpvc_method'), 'BPVC method')
                _text(request.get('bpvc_edition'), 'BPVC edition')
            digest = provenance_sha256(request)
        add('original_request', True if request is not None else None, 'Captured original request; no engine qualification implied')
        actual = {p.plane_id: p for p in inputs.get('planes', ())}
        if set(actual) - set(expected):
            raise ValueError('Consumed plane outside governing inventory')
        if review.route == 'area_review':
            if captured['inventory_complete'] is True and (not expected):
                raise ValueError('Complete governing-plane inventory cannot be empty')
            add('whole_plane_inventory', True if expected and set(actual) == set(expected) else None, 'All declared governing planes must be consumed')
        else:
            checks.append(CheckResult(target, 'whole_plane_inventory', 'not_applicable', 'Native route does not use the area-replacement plane check'))
        add('inventory_complete', captured['inventory_complete'], 'Physical completeness remains externally reviewable')
        plane_records = {}
        regions = {}
        zones = {}
        from .opening_zone_binding import zone_limits, region_extent_status
        for r in records:
            if r.kind == 'opening_plane':
                plane = r.payload.get('plane_id')
                if plane in zones:
                    raise ValueError('Duplicate governing plane record')
                zones[plane] = zone_limits(r.payload, inputs, ctx)
        for r in records:
            if r.kind == 'opening_request':
                continue
            p = r.payload
            plane = p.get('plane_id')
            if plane not in expected:
                raise ValueError('Opening evidence plane outside inventory')
            if digest is None or p.get('request_sha256') != digest:
                raise ValueError(_piping_reference_rc3('rc3:b3112.opening_binding:188:82'))
            if _drawing(p['geometry']) != _drawing(request['geometry']):
                raise ValueError('Opening geometry frame/object differs')
            if r.kind == 'opening_plane':
                if plane in plane_records:
                    raise ValueError('Duplicate governing plane record')
                area = _quantity(p.get('required_area'), ctx, 'area', 'required_area')
                if area < 0:
                    raise ValueError('Negative required area')
                if plane in actual and area != Fraction(actual[plane].bpvc_required):
                    raise ValueError('BPVC required area differs from plane')
                status = _bpvc_status(p.get('bpvc_calculation'), request, plane, area, ctx)
                name = plane + ':bpvc_calculation'
                checks.append(CheckResult(target, name, status, 'Offline request/result binding; BPVC correctness and provider qualification remain external'))
                if status in ('needs_evidence', 'error'):
                    pending.append(name)
                zone = zones[plane]
                name = plane + ':zone_calculation'
                status = 'needs_evidence' if zone is None else zone['producer_status']
                checks.append(CheckResult(target, name, status, 'Native IP-3.4.2/3 zone calculation; header-to-closure measurements bound'))
                if status == 'needs_evidence':
                    pending.append(name)
                add(plane + ':surface_contour', None if zone is None else zone['contour'], 'Curved closure dimensions follow declared surface frame and contour')
                plane_records[plane] = p
            else:
                side = p.get('side')
                region = p.get('region_id')
                if side not in ('left', 'right') or region not in expected[plane][side]:
                    raise ValueError('Region outside expected side inventory')
                key = (plane, side, region)
                if key in regions:
                    raise ValueError('Duplicate credited region')
                area = _quantity(p.get('credited_area'), ctx, 'area', 'credited_area')
                if area < 0:
                    raise ValueError('Negative region credit')
                regions[key] = area
                for flag in ('eligible', 'within_zone'):
                    add(':'.join((*key, flag)), p.get(flag), 'Declared region eligibility/zone; physical authority remains open')
                name = ':'.join((*key, 'surface_bounds'))
                status = region_extent_status(p, ctx, zones.get(plane))
                checks.append(CheckResult(target, name, status, 'Exact/bounded enclosure check in declared surface coordinates; CAD identity/shape authority remains external'))
                if status == 'needs_evidence':
                    pending.append(name)
        for plane, sides in expected.items():
            add(plane + ':required_area', True if plane in plane_records else None, 'Required area must have captured BPVC provenance')
            for side, ids in sides.items():
                complete = bool(ids) and all(((plane, side, i) in regions for i in ids))
                add(plane + ':' + side + ':regions', True if complete else None, 'Every declared credited region is required')
                if complete and plane in actual:
                    total = sum((regions[plane, side, i] for i in ids), Fraction(_piping_reference_rc3('rc3:b3112.opening_binding:226:78')))
                    if total != Fraction(getattr(actual[plane], side + '_credited')):
                        raise ValueError('Region credits differ from consumed side area')
        if review.route == 'inherent_reinforcement':
            producer = None if request is None else request.get('outlet_request')
            if producer is not None:
                from .ip34_branch_route import review_branch_route
                if not _same(review_branch_route(producer), inputs.get('outlet')):
                    raise ValueError('Opening inherent outlet differs from its native producer request')
            add('inherent_outlet_producer', True if producer is not None else None, 'Exact native upstream branch routing; physical qualification remains external')
        elif review.route != 'area_review':
            add('recommended_route_design_qualification', None, 'Size recommendation does not execute flange/reducer design')
        count = inputs.get('opening_count', 1)
        multiple_request = None if request is None else request.get('multiple_inputs')
        if multiple_request is not None:
            from .ip34_multiple_openings import review_multiple_openings
            if not isinstance(multiple_request, Mapping):
                raise ValueError('Multiple-opening producer inputs require a mapping')
            produced = review_multiple_openings(**multiple_request)
            if not _same(produced, inputs.get('multiple')):
                raise ValueError('Multiple-opening result differs from original producer inputs')
            identifiers = _inventory(request.get('expected_opening_ids'), 'expected opening ID')
            if len(identifiers) != count or ctx.target_id not in identifiers:
                raise ValueError('Multiple-opening project/target inventory differs')
            evaluation = produced.evaluate_area_requirements(expected_opening_ids=identifiers)
            name = 'multiple_opening_scope'
            checks.append(CheckResult(target, name, evaluation.status, 'Original producer request and complete expected opening/pair inventory'))
            if evaluation.status in ('needs_evidence', 'error'):
                pending.append(name)
        if count > 1:
            add('multiple_opening_producer', True if multiple_request is not None else None, 'Original multiple-opening calculation inputs are required')
    for i, f in enumerate(review.findings):
        checks.append(CheckResult(target, 'native:' + str(i) + ':' + f.field, f.status, 'Captured native closure-opening finding'))
    evaluation = Evaluation('IP-3.5 declared opening scope', (target,), tuple(checks))
    return SourceSnapshot(dict(schema='b3112.closure-opening-assessment/1', basis=captured, evaluation=evaluation, pending=tuple(dict.fromkeys((*pending, *AUTHORITY))), engineering_approval='not_evaluated'))

def opening_pending(result):
    if not isinstance(result, Mapping):
        return ()
    assessment = result.get('opening_assessment')
    return tuple(assessment['pending']) if isinstance(assessment, Mapping) else ()
