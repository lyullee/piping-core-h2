"""IP-3.5(c)(5) declared surface-coordinate handoff to native IP-3.4.2/3."""
from collections.abc import Mapping
from fractions import Fraction as F
from .branch_binding import _same, _quantity
from .evaluation import boolean_status


def zone_limits(payload, inputs, ctx):
    """Replay the native zone producer and bind declared closure measurements."""
    capture=payload.get('zone_calculation')
    if capture is None:return None
    keys={'method','request','result','measurements','surface_frame','follows_contour','engineering_approval'}
    if not isinstance(capture,Mapping) or set(capture)!=keys or capture['engineering_approval']!='not_evaluated':
        raise ValueError('Invalid opening zone calculation schema/approval')
    method=capture['method'];request=capture['request']
    if method=='IP-3.4.2':
        from .ip34_welded_branch import calculate_reinforcement,reinforcement_zone_limits
        expected=calculate_reinforcement(request);limits=reinforcement_zone_limits(request)
        branch=request.branch;wall=request.branch_wall;allowance=request.allowance
        status=('not_met' if expected.wall_deficiencies else 'needs_evidence'
                if 'opening_geometry_boundary' in expected.numeric_pending else 'met')
    elif method=='IP-3.4.3':
        from .ip34_extruded_outlet import review_extruded_outlet
        expected=review_extruded_outlet(request)
        if request.length_unit!=ctx.unit_basis.get('length'):raise ValueError('Extruded zone consuming length unit differs')
        branch=request.branch;wall=request.branch_wall;allowance=request.allowance
        
        limits=(None if expected.exact_area_balance is None else dict(
            half_width=(F(request.opening_id),F(request.opening_id)),
            height_squared=expected.exact_area_balance.radicand,
            depth=(F(branch.run_wall)-F(allowance),)*2))
        status=('needs_evidence' if expected.status=='needs_evidence' else 'not_met' if limits is None or
                any(i in expected.issues for i in ('run_wall','branch_wall','outlet_lip')) else 'met')
    else:raise ValueError('Unsupported native opening zone method')
    if not _same(capture['result'],expected):raise ValueError('Opening zone result differs from its native producer')
    values=dict(closure_inside_diameter=inputs['closure_inside_diameter'],
        opening_dimension_ug36=inputs['opening_dimension_ug36'],header_equivalent_od=branch.run_od,
        closure_wall=branch.run_wall,branch_od=branch.branch_od,branch_wall=wall,allowance=allowance)
    measurements=capture['measurements']
    if not isinstance(measurements,Mapping) or set(measurements)!=set(values):raise ValueError('Opening zone measurement inventory differs')
    for role,value in values.items():
        if _quantity(measurements[role],ctx,'length',role)!=F(value):raise ValueError('Opening zone measurement differs in '+role)
    if capture['surface_frame']!=payload['geometry']['coordinate_frame_id']:
        raise ValueError('Opening zone surface frame differs from declared geometry')
    flag=capture['follows_contour'];boolean_status(flag)
    return dict(limits=limits,contour=True if inputs['flat'] else flag,
                producer_status=status)


def region_extent_status(payload,ctx,zone):
    """Check an enclosing surface-coordinate box, not an inferred CAD shape."""
    bounds=payload.get('surface_bounds')
    if bounds is None:return 'needs_evidence'
    if not isinstance(bounds,Mapping) or set(bounds)!={'parallel','perpendicular'}:raise ValueError('Opening region requires both surface-coordinate bounds')
    captured={}
    for dimension,pair in bounds.items():
        if not isinstance(pair,(tuple,list)) or len(pair)!=2:raise ValueError('Opening region bounds require exact endpoint pairs')
        values=tuple(_quantity(q,ctx,'length','surface_'+dimension) for q in pair)
        if values[0]>values[1]:raise ValueError('Opening region surface bounds are reversed')
        captured[dimension]=values
    lo,hi=captured['parallel'];bottom,top=captured['perpendicular']
    if payload['side']=='left' and hi>0 or payload['side']=='right' and lo<0:
        raise ValueError('Opening region coordinates cross the credited side')
    if zone is None or zone['limits'] is None:return 'needs_evidence'
    limits=zone['limits'];distance=max(abs(lo),abs(hi));width=limits['half_width']
    if distance>width[1] or bottom < -limits['depth'][1]:return 'not_met'
    uncertain=distance>width[0] or bottom < -limits['depth'][0]
    if 'height_squared' in limits:
        if top>0 and top*top>limits['height_squared']:return 'not_met'
    else:
        if top>limits['height'][1]:return 'not_met'
        uncertain=uncertain or top>limits['height'][0]
    return 'needs_evidence' if uncertain else 'met'
