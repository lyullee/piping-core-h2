"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
from .pl1_scope import _measurement

@owned_record
@dataclass(frozen=True)
class ComponentRatingReview:
    maximum_net_rating_thickness: Fraction | None
    findings: tuple[Finding, ...]

@owned_record
@dataclass(frozen=True)
class ComponentWallReview:
    minimum_with_allowances: Fraction | None
    findings: tuple[Finding, ...]

def review_component_wall_allowances(*, calculated_base_thickness=None, corrosion_allowance=None, erosion_allowance=None, thread_or_groove_allowance=None, available_minimum_thickness=None) -> ComponentWallReview:
    """Review IP-2.2.12 in consistent units. Explicit zero documents an absent allowance."""
    fields = (('calculated_base_thickness', calculated_base_thickness), ('corrosion_allowance', corrosion_allowance), ('erosion_allowance', erosion_allowance), ('thread_or_groove_allowance', thread_or_groove_allowance))
    values = tuple((_component_measurement(value, field, 0) for field, value in fields))
    available = _component_measurement(available_minimum_thickness, 'available minimum thickness', 0)
    if values[0] == 0 or available == 0:
        raise ValueError('Supplied base and available thicknesses must be positive')
    required = None if None in values else sum(values, Fraction())
    findings = tuple((Finding(field, 'IP-2.2.12', 'needs_evidence' if value is None else 'met', 96) for (field, _), value in zip(fields, values)))
    status = 'needs_evidence' if None in (required, available) else 'met' if available >= required else 'not_met'
    return ComponentWallReview(required, findings + (Finding('available_thickness_meets_minimum_with_allowances', 'IP-2.2.12', status, _piping_reference_rc3('rc3:b3112.ip22_component_ratings:48:90')),))

def review_component_mechanical_strength(*, additional_strength_needed=None, route=None, increased_wall_provides_required_strength=None, increasing_wall_impracticable_or_increases_risk=None, alternative_provides_required_strength=None, small_pipe_connection=None, small_connection_strength_considered=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    for field, value in (('additional_strength_needed', additional_strength_needed), ('increased_wall_provides_required_strength', increased_wall_provides_required_strength), ('increasing_wall_impracticable_or_increases_risk', increasing_wall_impracticable_or_increases_risk), ('alternative_provides_required_strength', alternative_provides_required_strength), ('small_pipe_connection', small_pipe_connection), ('small_connection_strength_considered', small_connection_strength_considered)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    if route not in (None, 'increased_wall', 'alternative'):
        raise ValueError('route must be increased_wall or alternative')
    checks = [('additional_strength_need_determined', True, True if additional_strength_needed is not None else None)]
    if route == 'increased_wall':
        checks.append(('increased_wall_provides_required_strength', additional_strength_needed, increased_wall_provides_required_strength))
    elif route == 'alternative':
        checks.extend((('increasing_wall_impracticable_or_increases_risk', additional_strength_needed, increasing_wall_impracticable_or_increases_risk), ('alternative_provides_required_strength', additional_strength_needed, alternative_provides_required_strength)))
    else:
        checks.append(('strengthening_route_identified', additional_strength_needed, None))
    checks.append(('small_connection_strength_considered', small_pipe_connection, small_connection_strength_considered))
    findings = []
    for field, applies, value in checks:
        if applies is False:
            status = 'not_applicable'
        elif applies is None or value is None:
            status = 'needs_evidence'
        elif value:
            status = 'met'
        else:
            status = 'recommended_action' if field == 'small_connection_strength_considered' else 'not_met'
        findings.append(Finding(field, 'IP-2.2.13', status, 96))
    return tuple(findings)

def review_component_rating(*, route, material_performance_factor_considered=None, rated_conditions_cover_design=None, code_limits_met=None, owner_approved_extension=None, extension_supported_by_code=None, same_allowable_stress_as_pipe=None, seamless_pipe_nominal_thickness=None, allowances=None, rating_basis_net_thickness=None, comparable_to_listed_component=None, pressure_design_verified_under_ip3=None, qualified_under_ip382=None, published_standard_conformance=None) -> ComponentRatingReview:
    """Review one rating route. All thickness values must use a common unit."""
    _validate_rating_inputs(locals())
    maximum = None
    if route == 'listed_rating':
        checks = (('rated_conditions_cover_design', 'IP-2.2.2', rated_conditions_cover_design), ('code_limits_met', 'IP-2.2.2', code_limits_met))
    elif route == 'listed_rating_extension':
        checks = (('owner_approved_extension', 'IP-2.2.2', owner_approved_extension), ('extension_supported_by_code', 'IP-2.2.2', extension_supported_by_code))
    elif route == 'listed_seamless_pipe_basis':
        nominal = _component_measurement(seamless_pipe_nominal_thickness, 'nominal seamless pipe thickness', 0)
        deductions = _component_measurement(allowances, 'total allowances', 0)
        basis = _component_measurement(rating_basis_net_thickness, 'net rating basis thickness', 0)
        if nominal == 0 or basis == 0:
            raise ValueError('Nominal thickness and net rating basis must be positive')
        if nominal is not None and deductions is not None:
            maximum = nominal * Fraction(_piping_reference_rc3('rc3:b3112.ip22_component_ratings:122:41'), _piping_reference_rc3('rc3:b3112.ip22_component_ratings:122:44')) - deductions
        within = None if maximum is None else False if maximum <= 0 else None if basis is None else basis <= maximum
        checks = (('same_allowable_stress_as_pipe', 'IP-2.2.3', same_allowable_stress_as_pipe), ('net_rating_basis_within_thickness_limit', 'IP-2.2.3', within), ('code_and_standard_limits_met', 'IP-2.2.3', code_limits_met))
    elif route == 'unlisted_published_standard':
        checks = (('published_standard_conformance', 'IP-2.2.4(a)', published_standard_conformance), ('comparable_to_listed_component', 'IP-2.2.4(a)(1)', comparable_to_listed_component), ('pressure_design_verified_under_ip3', 'IP-2.2.4(a)(2)', pressure_design_verified_under_ip3))
    elif route == 'unlisted_other':
        checks = (('qualified_under_ip382', 'IP-2.2.4(b)', qualified_under_ip382),)
    else:
        raise ValueError('Unknown component rating route')
    factor_check = ('material_performance_factor_considered', 'IP-2.2.1', material_performance_factor_considered)
    return ComponentRatingReview(maximum, tuple((_finding(*check) for check in (factor_check, *checks))))

def review_service_junction_rating(*, valve_rated_for_more_severe_service=None, remote_temperature_basis_used=None, different_temperature_supported_by_remoteness=None, valve_and_mating_flanges_rated_at_remote_temperature=None, required_pressure_tests_on_both_sides_withstood=None, each_side_designed_for_connected_service=None) -> tuple[Finding, ...]:
    """Review a valve separating services under IP-2.2.5."""
    clause = 'IP-2.2.5'
    if remote_temperature_basis_used is not None and type(remote_temperature_basis_used) is not bool:
        raise ValueError('remote_temperature_basis_used must be bool or None')
    checks = [('each_side_designed_for_connected_service', each_side_designed_for_connected_service)]
    if remote_temperature_basis_used is True:
        checks.extend((('different_temperature_supported_by_remoteness', different_temperature_supported_by_remoteness), ('valve_and_mating_flanges_rated_at_remote_temperature', valve_and_mating_flanges_rated_at_remote_temperature), ('required_pressure_tests_on_both_sides_withstood', required_pressure_tests_on_both_sides_withstood)))
    elif remote_temperature_basis_used is False:
        checks.append(('valve_rated_for_more_severe_service', valve_rated_for_more_severe_service))
    else:
        checks.append(('temperature_basis_identified', None))
    return tuple((_finding(field, clause, value) for field, value in checks))

def _finding(field, clause, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return Finding(field, clause, statuses[value], 90 if clause == 'IP-2.2.1' else 91)

def _component_measurement(value, field, minimum=None, maximum=None):
    if isinstance(value, Enum):
        raise ValueError(f'{field} requires an exact quantity outside Enum domains')
    return _measurement(value, field, minimum, maximum)

def _validate_rating_inputs(values):
    route = values['route']
    if not isinstance(route, str) or isinstance(route, Enum) or route not in _piping_reference('b3112.ip22_component_ratings:177:77'):
        raise ValueError('Select a native component rating route')
    for name in _piping_reference('b3112.ip22_component_ratings:179:16'):
        value = values[name]
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    if route != 'listed_seamless_pipe_basis':
        for name in ('seamless_pipe_nominal_thickness', 'allowances', 'rating_basis_net_thickness'):
            value = _component_measurement(values[name], name, 0)
            if name != 'allowances' and value == 0:
                raise ValueError('Supplied nominal and net rating thickness must be positive')

def _component_link_groups(wrapper, values, expected):
    if wrapper == 'review_component_wall_allowances':
        return {_piping_reference_rc3('rc3:b3112.ip22_component_ratings:194:16'): ('IP-2.2.12', ('minimum_with_allowances',), expected.findings)}
    groups = {_piping_reference_rc3('rc3:b3112.ip22_component_ratings:195:14'): ('IP-2.2.1', None, expected.findings[:_piping_reference_rc3('rc3:b3112.ip22_component_ratings:195:80')])}
    route = values['route']
    if route in ('listed_rating', 'listed_rating_extension'):
        groups['594144bd9394da0c14741406'] = ('IP-2.2.2', None, expected.findings[_piping_reference_rc3('rc3:b3112.ip22_component_ratings:198:82'):])
    elif route == 'listed_seamless_pipe_basis':
        groups[_piping_reference_rc3('rc3:b3112.ip22_component_ratings:200:15')] = ('IP-2.2.3', ('maximum_net_rating_thickness',), expected.findings[_piping_reference_rc3('rc3:b3112.ip22_component_ratings:200:111'):])
    elif route == 'unlisted_published_standard':
        groups.update({_piping_reference_rc3('rc3:b3112.ip22_component_ratings:202:23'): ('IP-2.2.4', None, expected.findings[_piping_reference_rc3('rc3:b3112.ip22_component_ratings:202:88'):_piping_reference_rc3('rc3:b3112.ip22_component_ratings:202:90')]), 'e38d815b8717f2cb83995149': ('IP-2.2.4', None, expected.findings[_piping_reference_rc3('rc3:b3112.ip22_component_ratings:203:88'):]), '6626e225eaad5d4856ecac44': ('IP-2.2.4', None, expected.findings[_piping_reference_rc3('rc3:b3112.ip22_component_ratings:204:88'):_piping_reference_rc3('rc3:b3112.ip22_component_ratings:204:90')])})
    else:
        groups['a2d315a339d40f88905fc53b'] = ('IP-2.2.4', None, expected.findings[_piping_reference_rc3('rc3:b3112.ip22_component_ratings:206:82'):])
    return groups

def _validate_component_links(rows, groups, expected, codec):
    from collections.abc import Mapping
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored component review lacks applicable linked rules')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen:
            raise ValueError('Stored component review has the wrong linked rule identity')
        seen.add(key)
        clause, names, findings = groups[key]
        if requirement.get('clause_id') != clause:
            raise ValueError('Stored component review has the wrong linked clause')
        page = 90 if clause == 'IP-2.2.1' else 96 if clause == 'IP-2.2.12' else 91
        sources = requirement.get('sources')
        if not isinstance(sources, (tuple, list)) or not sources or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != page for line in sources)):
            raise ValueError('Stored component linked rule lacks its applicable source page')
        values = None if names is None else {name: getattr(expected, name) for name in names}
        if codec.dumps(row.get('calculated_values')) != codec.dumps(values) or codec.dumps(row.get('findings')) != codec.dumps(findings):
            raise ValueError('Stored component linked values/findings contradict the native review')

def _validate_component_sources(payload, wrapper, values, expected):
    from collections.abc import Mapping
    sources = payload.get('source_lines')
    if wrapper == 'review_component_wall_allowances':
        groups = {'IP-2.2.12': sources}
    else:
        clauses = set((f.clause.split('(')[0] for f in expected.findings))
        if not isinstance(sources, Mapping) or set(sources) != clauses:
            raise ValueError('Stored component rating has the wrong source-clause set')
        groups = sources
    for clause, lines in groups.items():
        page = 90 if clause == 'IP-2.2.1' else 96 if clause == 'IP-2.2.12' else 91
        if not isinstance(lines, (tuple, list)) or not lines or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != page for line in lines)):
            raise ValueError('Stored component review lacks its applicable source page')
    needs_refs = wrapper == 'review_component_rating' and values['route'] in ('listed_rating_extension', 'unlisted_published_standard', 'unlisted_other')
    if not needs_refs:
        if 'appendix_ix_rating_references' in payload:
            raise ValueError('Stored component review has unrelated Appendix IX references')
        return
    refs = payload.get('appendix_ix_rating_references')
    contracts = _piping_reference('b3112.ip22_component_ratings:250:16')
    if not isinstance(refs, (tuple, list)) or len(refs) != 3:
        raise ValueError('Stored component rating lacks its Appendix IX references')
    seen = set()
    for row in refs:
        key = row.get('id') if isinstance(row, Mapping) else None
        if not isinstance(key, str) or key not in contracts or key in seen:
            raise ValueError('Stored component rating has the wrong Appendix IX identity')
        seen.add(key)
        table, page = contracts[key]
        points = row.get('sources')
        if row.get('table_label') != table or not isinstance(points, (tuple, list)) or (not points) or any((not isinstance(point, Mapping) or type(point.get('pdf_page')) is not int or point['pdf_page'] != page for point in points)):
            raise ValueError('Stored component rating lacks its Appendix IX source binding')

def validate_component_stored_case(case):
    """Replay both existing component reviews and their route-specific sources/links."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload, wrapper = (case.get('result'), case.get('wrapper'))
    handlers = {'review_component_rating': review_component_rating, 'review_component_wall_allowances': review_component_wall_allowances}
    if wrapper not in handlers:
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), (ComponentRatingReview, ComponentWallReview)):
            raise ValueError('Component review is paired with the wrong stored operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    clauses = ('IP-2.2.1', 'IP-2.2.2', 'IP-2.2.3', 'IP-2.2.4') if wrapper == 'review_component_rating' else ('IP-2.2.12',)
    if case.get('clause_id') not in clauses or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored component review has the wrong clause/input/result/provider roles')
    handler = handlers[wrapper]
    try:
        signature(handler).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored component inputs do not match the callable') from exc
    expected = handler(*args, **values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored component review contradicts its declared inputs')
    _validate_component_links(payload.get('rule_evidence'), _component_link_groups(wrapper, values, expected), expected, codec)
    _validate_component_sources(payload, wrapper, values, expected)
