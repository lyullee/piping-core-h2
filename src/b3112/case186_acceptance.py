"""Code Case 186 flaw limits and indication classification."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from bisect import bisect_left
from fractions import Fraction
from enum import Enum
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact
from .ip34_design_evidence import Finding
from .case186_validation import assessed

class FlawType(str, Enum):
    SURFACE = 'surface'
    SUBSURFACE = 'subsurface'

def normalize_flaw_type(value):
    try:
        return coerce_enum(FlawType, value, field='value')
    except (ValueError, TypeError) as error:
        raise ValueError('Select a registered surface or subsurface flaw type') from error

def resolve_weld_thickness(*, weld_body_thickness=None, butt_member_thicknesses=None, fillet_throat=None, geometry=None):
    """Resolve the table thickness from net weld body or butt-member dimensions."""
    if geometry is not None:
        from .case186_geometry import WeldGeometry
        if not isinstance(geometry, WeldGeometry):
            raise ValueError('geometry must be WeldGeometry')
        if any((value is not None for value in (weld_body_thickness, butt_member_thicknesses, fillet_throat))):
            raise ValueError('Typed weld geometry and scalar thickness inputs are mutually exclusive')
        return {**geometry.resolved, 'unit': geometry.unit, 'geometry': geometry}
    if (weld_body_thickness is None) == (butt_member_thicknesses is None):
        raise ValueError('Provide the net weld body thickness or both butt-member thicknesses')
    if butt_member_thicknesses is not None:
        if not isinstance(butt_member_thicknesses, (tuple, list)) or len(butt_member_thicknesses) != 2:
            raise ValueError('Provide exactly two butt-member thicknesses')
        first, second = butt_member_thicknesses
        base = min(_dimension(first, 'first member thickness'), _dimension(second, 'second member thickness'))
        basis = 'thinner_butt_member'
    else:
        base = _dimension(weld_body_thickness, 'weld body thickness excluding reinforcement')
        basis = 'net_weld_body'
    throat = Fraction() if fillet_throat is None else _dimension(fillet_throat, 'fillet throat')
    return {'weld_thickness': base + throat, 'base_thickness': base, 'fillet_throat': throat, 'basis': basis}

def review_ut_data_records(*, route, level_iii_review_completed=None, initial_level_ii_qualified_and_completed=None, final_level_iii_qualified_and_completed=None, level_iii_flawed_specimen_exam_met=None, t491_records_available=None, t492_records_available=None, applicable_appendix_records_available=None, ip1012_requirements_met=None):
    """Review Case 186(j) data-review routes and required record availability."""
    routes = {'level_iii_review': {'level_iii_review_completed': level_iii_review_completed}, 'staged_interpretation': {'initial_level_ii_qualified_and_completed': initial_level_ii_qualified_and_completed, 'final_level_iii_qualified_and_completed': final_level_iii_qualified_and_completed, 'level_iii_flawed_specimen_exam_met': level_iii_flawed_specimen_exam_met}}
    if route not in routes:
        raise ValueError('Select level_iii_review or staged_interpretation')
    checks = {**routes[route], 't491_records_available': t491_records_available, 't492_records_available': t492_records_available, 'applicable_appendix_records_available': applicable_appendix_records_available, 'ip1012_requirements_met': ip1012_requirements_met}
    if any((value is not None and type(value) is not bool for value in checks.values())):
        raise ValueError('Data review evidence must be boolean or unknown')
    labels = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = tuple((Finding(field, 'Case 186 (j)', labels[value], 262) for field, value in checks.items()))
    states = checks.values()
    status = 'not_met' if False in states else 'needs_evidence' if None in states else 'met'
    return {'status': status, 'route': route, 'findings': findings}

def review_ut_procedure_qualification(*, technique, written_procedure_conforms=None, qualification_block_conforms=None, block_preparation=None, flaw_positions=None, block_can_be_flipped=None, fusion_line_orientation_met=None, flaw_sizes_met=None, demonstration_complete=None, responses=None):
    """See the public API and extraction documentation."""
    if technique not in ('amplitude', 'nonamplitude'):
        raise ValueError('Select amplitude or nonamplitude')
    positions = None if flaw_positions is None else tuple(flaw_positions)
    required = {'od_surface', 'id_surface', 'subsurface'}
    layout = None
    if positions is not None:
        if set(positions) - required:
            raise ValueError('Unknown qualification flaw position')
        present = set(positions)
        layout = required <= present
        if not layout and 'subsurface' in present and present & {'od_surface', 'id_surface'}:
            layout = block_can_be_flipped
    performance = None
    if responses is not None:
        comparisons = []
        for observed, reference in responses:
            observed = _dimension(observed, 'observed response', allow_zero=True)
            reference = _dimension(reference, 'reference response')
            comparisons.append(observed > reference if technique == 'amplitude' else observed >= reference)
        performance = all(comparisons) if comparisons else None
    checks = {'written_procedure_conforms': written_procedure_conforms, 'qualification_block_conforms': qualification_block_conforms, 'block_preparation': None if block_preparation is None else block_preparation in ('welded', 'hip'), 'block_can_be_flipped': block_can_be_flipped, 'required_flaw_positions': layout, 'fusion_line_orientation_met': fusion_line_orientation_met, 'flaw_sizes_met': flaw_sizes_met, 'demonstration_complete': demonstration_complete, 'demonstration_performance': performance}
    if any((value is not None and type(value) is not bool for value in checks.values())):
        raise ValueError('Qualification evidence must be boolean or unknown')
    del checks['block_can_be_flipped']
    labels = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = tuple((Finding(field, 'Case 186 (c)', labels[value], 260) for field, value in checks.items()))
    states = checks.values()
    met = False if False in states else None if None in states else True
    return {'status': labels[met], 'qualified_procedure_met': met, 'findings': findings}

def review_ut_scan_plan(*, documented_plan=None, transducer_placement=None, transducer_movement=None, component_coverage=None, repeatable_method=None, beam_angle=None, beam_directions_relative_to_weld_centerline=None, examined_volume_for_each_weld=None, available_to_owners_inspector=None):
    """See the public API and extraction documentation."""
    evidence = {'documented_plan': documented_plan, 'transducer_placement': transducer_placement, 'transducer_movement': transducer_movement, 'component_coverage': component_coverage, 'repeatable_method': repeatable_method, 'beam_angle': beam_angle, 'beam_directions_relative_to_weld_centerline': beam_directions_relative_to_weld_centerline, 'examined_volume_for_each_weld': examined_volume_for_each_weld, 'available_to_owners_inspector': available_to_owners_inspector}
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, value in evidence.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        findings.append(Finding(field, 'Case 186 (b)', statuses[value], 260))
    values = evidence.values()
    met = False if False in values else None if None in values else True
    return {'status': statuses[met], 'scan_plan_met': met, 'findings': tuple(findings)}

def review_ut_personnel(*, personnel, roster_complete=None):
    """Review each operator's assigned UT roles under Case 186(f)–(h)."""
    if roster_complete is not None and type(roster_complete) is not bool:
        raise ValueError('roster_complete must be boolean or unknown')
    findings = []
    seen = set()
    covered = set()
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    fields = {'f': [], 'g': [], 'h': []}
    for record in personnel:
        identifier = record['id']
        if not isinstance(identifier, str) or not identifier.strip() or identifier in seen:
            raise ValueError('Provide unique nonempty personnel identifiers')
        seen.add(identifier)
        roles = set(record['roles'])
        if not roles or roles - {'acquire', 'analyze', 'interpret'}:
            raise ValueError('Select acquire, analyze or interpret roles')
        covered.update(roles)
        level = record.get('level')
        if level is not None and level not in ('I', 'II', 'III'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.case186_acceptance:171:29'))
        checks = {'f': {'employer_qualification_and_certification': record.get('employer_certified'), 'asnt_guideline': record.get('asnt_guideline_used')}, 'g': {'owners_inspector_approval': record.get('inspector_approved')}, 'h': {}}
        if roles & {'analyze', 'interpret'}:
            checks['f']['level_ii_or_iii'] = None if level is None else level in ('II', 'III')
        checks['h'] = {'equipment_training': record.get('equipment_trained'), 'demonstration_participation': record.get('demonstration_participated')}
        for clause, evidence in checks.items():
            for field, value in evidence.items():
                if value is not None and type(value) is not bool:
                    raise ValueError(f'{field} must be boolean or unknown')
                fields[clause].append(value)
                findings.append({'personnel_id': identifier, 'finding': Finding(field, f'Case 186 ({clause})', statuses[value], _piping_reference_rc3('rc3:b3112.case186_acceptance:188:100'))})
    roster_met = False if roster_complete is False else True if roster_complete and 'acquire' in covered and covered & {'analyze', 'interpret'} else None
    summaries = {}
    for clause, key in _piping_reference('b3112.case186_acceptance:190:23'):
        values = [roster_met, *fields[clause]]
        summaries[key] = False if False in values else None if None in values else True
    met = False if False in summaries.values() else None if None in summaries.values() else True
    return {'status': statuses[met], **summaries, 'roster_met': roster_met, 'personnel_findings': tuple(findings)}

def review_ut_acquisition(*, automatic_computer_acquisition=None, straight_beam_route=None, straight_beam_exam_met=None, reflector_detection_demonstrated=None, complete_exam_volume_recorded=None, unprocessed_record=None, no_gating=None, no_filtering=None, no_thresholding=None):
    """Review the acquisition and original data requirements in Case 186(d)–(e)."""
    routes = (None, 'manual', 'prior_manufacturing', 'automatic_ut')
    if straight_beam_route not in routes:
        raise ValueError('Unknown straight-beam examination route')
    checks = (('d', {'automatic_computer_acquisition': automatic_computer_acquisition, 'straight_beam_route': None if straight_beam_route is None else True, 'straight_beam_exam_met': straight_beam_exam_met, 'reflector_detection_demonstrated': reflector_detection_demonstrated}), ('e', {'complete_exam_volume_recorded': complete_exam_volume_recorded, 'unprocessed_record': unprocessed_record, 'no_gating': no_gating, 'no_filtering': no_filtering, 'no_thresholding': no_thresholding}))
    labels = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    summaries = {}
    for (clause, evidence), summary in zip(checks, ('acquisition_met', 'unprocessed_record_met'), strict=True):
        values = evidence.values()
        if any((value is not None and type(value) is not bool for value in values)):
            raise ValueError('Acquisition evidence must be boolean or unknown')
        summaries[summary] = False if False in values else None if None in values else True
        findings.extend((Finding(field, f'Case 186 ({clause})', labels[value], 260) for field, value in evidence.items()))
    states = summaries.values()
    met = False if False in states else None if None in states else True
    return {'status': labels[met], **summaries, 'straight_beam_route': straight_beam_route, 'findings': tuple(findings)}

def review_alternative_ut_prerequisites(*, weld_thickness, unit, weld_volume_covered=None, side_coverage=None, scan_plan_met=None, qualified_procedure_met=None, acquisition_met=None, unprocessed_record_met=None, personnel_met=None, inspector_approval_met=None, equipment_training_and_demo_met=None):
    """Review Case 186(a)–(h) before applying the alternative flaw criteria."""
    thresholds = _piping_reference('b3112.case186_acceptance:243:17')
    if unit not in thresholds:
        raise ValueError('Select mm or in')
    side_minimum = min(_dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.case186_acceptance:247:50')), thresholds[unit])
    sides = (None, None) if side_coverage is None else tuple(side_coverage)
    if len(sides) != 2:
        raise ValueError(_piping_reference_rc3('rc3:b3112.case186_acceptance:250:25'))
    sides = tuple((None if value is None else _dimension(value, 'side coverage', allow_zero=True) for value in sides))
    checks = (('weld_volume_covered', 'a', _piping_reference_rc3('rc3:b3112.case186_acceptance:254:37'), weld_volume_covered), ('first_side_covered', 'a', _piping_reference_rc3('rc3:b3112.case186_acceptance:255:36'), None if sides[_piping_reference_rc3('rc3:b3112.case186_acceptance:255:55')] is None else sides[_piping_reference_rc3('rc3:b3112.case186_acceptance:255:77')] >= side_minimum), ('second_side_covered', 'a', _piping_reference_rc3('rc3:b3112.case186_acceptance:256:37'), None if sides[_piping_reference_rc3('rc3:b3112.case186_acceptance:256:56')] is None else sides[_piping_reference_rc3('rc3:b3112.case186_acceptance:256:78')] >= side_minimum), ('scan_plan_met', 'b', _piping_reference_rc3('rc3:b3112.case186_acceptance:257:31'), scan_plan_met), ('qualified_procedure_met', 'c', _piping_reference_rc3('rc3:b3112.case186_acceptance:258:41'), qualified_procedure_met), ('acquisition_met', 'd', _piping_reference_rc3('rc3:b3112.case186_acceptance:259:33'), acquisition_met), ('unprocessed_record_met', 'e', _piping_reference_rc3('rc3:b3112.case186_acceptance:260:40'), unprocessed_record_met), ('personnel_met', 'f', _piping_reference_rc3('rc3:b3112.case186_acceptance:261:31'), personnel_met), ('inspector_approval_met', 'g', _piping_reference_rc3('rc3:b3112.case186_acceptance:262:40'), inspector_approval_met), ('equipment_training_and_demo_met', 'h', _piping_reference_rc3('rc3:b3112.case186_acceptance:263:49'), equipment_training_and_demo_met))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, clause, page, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        findings.append(Finding(field, f'Case 186 ({clause})', statuses[value], page))
    states = {finding.status for finding in findings}
    status = 'not_met' if 'not_met' in states else 'needs_evidence' if 'needs_evidence' in states else 'met'
    return {'status': status, 'required_coverage_each_side': side_minimum, 'side_coverage': sides, 'unit': unit, 'findings': tuple(findings)}

def review_geometric_indication(*, origin=None, route='procedure_review', reflector_area_interpreted=None, coordinates_plotted_and_verified=None, cross_section_display_provided=None, drawings_reviewed=None, alternative_nde_supports_classification=None, applicable_nde_requirements_met=None, maximum_amplitude_recorded=None, location_recorded=None):
    """Review classification and recording under Case 186 (i)(2)."""
    if origin not in (None, 'surface_configuration', 'metallurgical_variation', 'flaw'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.case186_acceptance:285:25'))
    if route not in ('procedure_review', 'alternative_nde'):
        raise ValueError('Select the geometric classification route')
    if origin == 'flaw':
        return _piping_reference('b3112.case186_acceptance:288:15')
    checks = [('geometric_or_metallurgical_origin', '(-a)', _piping_reference_rc3('rc3:b3112.case186_acceptance:290:60'), None if origin is None else True)]
    if route == 'procedure_review':
        checks.extend((('reflector_area_interpreted', '(-b)(-1)', _piping_reference_rc3('rc3:b3112.case186_acceptance:293:55'), reflector_area_interpreted), ('coordinates_plotted_and_verified', '(-b)(-2)', _piping_reference_rc3('rc3:b3112.case186_acceptance:294:61'), coordinates_plotted_and_verified), ('cross_section_display_provided', '(-b)(-2)', _piping_reference_rc3('rc3:b3112.case186_acceptance:295:59'), cross_section_display_provided), ('drawings_reviewed', '(-b)(-3)', _piping_reference_rc3('rc3:b3112.case186_acceptance:296:46'), drawings_reviewed)))
    else:
        checks.extend((('alternative_nde_supports_classification', '(-c)', _piping_reference_rc3('rc3:b3112.case186_acceptance:300:64'), alternative_nde_supports_classification), ('applicable_nde_requirements_met', '(-c)', _piping_reference_rc3('rc3:b3112.case186_acceptance:301:56'), applicable_nde_requirements_met)))
    checks.extend((('maximum_amplitude_recorded', '(-a)(-3)', _piping_reference_rc3('rc3:b3112.case186_acceptance:304:51'), maximum_amplitude_recorded), ('location_recorded', '(-a)(-3)', _piping_reference_rc3('rc3:b3112.case186_acceptance:305:42'), location_recorded)))
    findings = []
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    for field, suffix, page, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        findings.append(Finding(field, 'Case 186 (i)(2)' + suffix, statuses[value], page))
    states = {finding.status for finding in findings}
    status = 'geometric_requirements_not_met' if 'not_met' in states else 'needs_evidence' if 'needs_evidence' in states else 'geometric_requirements_met'
    exempt = False if status == 'geometric_requirements_met' else None
    return {'status': status, 'table_comparison_required': exempt, 'flaw_sizing_required': exempt, 'findings': tuple(findings)}

def review_indication_investigation(*, technique, amplitude_percent=None, weld_thickness=None, indicated_length=None, unit=None):
    """Apply the strict investigation thresholds in Case 186 (i)(1)."""
    clause = 'Case 186 (i)(1)'
    if technique == 'amplitude':
        if any((value is not None for value in (weld_thickness, indicated_length, unit))):
            raise ValueError('Provide only amplitude evidence for this technique')
        observed = amplitude_percent
        limit = Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:329:25'))
        field, unit, clause = ('amplitude_percent', '%', clause + '(-a)')
    elif technique == 'nonamplitude':
        if amplitude_percent is not None or unit not in ('mm', 'in'):
            raise ValueError('Provide nonamplitude evidence in mm or in')
        clause += '(-b)'
        if weld_thickness is None:
            return {'status': 'needs_evidence', 'missing_inputs': ('weld_thickness',), 'investigation_required': None, 'clause': clause, 'pdf_page': _piping_reference_rc3('rc3:b3112.case186_acceptance:337:82')}
        thickness = _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.case186_acceptance:338:47'))
        lower, upper, first, second = (_piping_reference_rc3('rc3:b3112.case186_acceptance:339:40'), _piping_reference_rc3('rc3:b3112.case186_acceptance:339:44'), Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:339:57')), Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:339:74'))) if unit == 'mm' else (Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:340:53')), Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:340:70')), Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:340:87')), Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:340:105')))
        if thickness >= upper:
            return {'status': 'threshold_not_tabulated', 'investigation_required': None, 'clause': clause, 'pdf_page': _piping_reference_rc3('rc3:b3112.case186_acceptance:343:50')}
        limit = first if thickness <= lower else second
        clause += '(-1)' if thickness <= lower else '(-2)'
        observed, field = (indicated_length, 'indicated_length')
    else:
        raise ValueError('Select amplitude or nonamplitude')
    observed = None if observed is None else _dimension(observed, field, allow_zero=True)
    required = None if observed is None else observed > limit
    status = 'needs_evidence' if required is None else 'investigation_required' if required else 'threshold_not_exceeded'
    return {'status': status, 'investigation_required': required, 'observed': observed, 'threshold': limit, 'unit': unit, 'missing_inputs': (field,) if observed is None else (), 'clause': clause, 'pdf_page': _piping_reference_rc3('rc3:b3112.case186_acceptance:354:42')}

def review_illustrated_flaw_spacing(rules, *, spacings, depths):
    """See the public API and extraction documentation."""
    comparisons = []
    for rule in rules:
        key = rule['spacing_key']
        spacing = spacings.get(key)
        terms = rule['depth_terms']
        known_depths = [_dimension(depths[term], term) for term in terms if depths.get(term) is not None]
        minimum_limit = max(known_depths, default=None)
        limit = minimum_limit if len(known_depths) == len(terms) else None
        if spacing is not None:
            spacing = _dimension(spacing, key, allow_zero=True)
        met = None
        if spacing is not None and minimum_limit is not None:
            if spacing <= minimum_limit:
                met = True
            elif limit is not None:
                met = False
        comparisons.append({'rule': rule, 'spacing': spacing, 'limit': limit, 'minimum_possible_limit': minimum_limit, 'met': met})
    states = [item['met'] for item in comparisons]
    return {'spacing_checks_met': False if False in states else None if None in states else True, 'comparisons': comparisons}

def review_illustrated_surface_clearances(rules, *, clearances, depths):
    """Evaluate the illustrated minimum separation from the indicated surfaces."""
    comparisons = []
    for rule in rules:
        key, term = (rule['clearance_key'], rule['depth_term'])
        clearance, depth = (clearances.get(key), depths.get(term))
        if clearance is not None:
            clearance = _dimension(clearance, key, allow_zero=True)
        limit = None if depth is None else _dimension(depth, term) * Fraction(rule['multiplier'])
        met = None if clearance is None or limit is None else clearance >= limit
        comparisons.append({'rule': rule, 'clearance': clearance, 'limit': limit, 'met': met})
    states = [item['met'] for item in comparisons]
    return {'surface_clearance_checks_met': False if False in states else None if not states or None in states else True, 'surface_clearance_comparisons': comparisons}

def review_parallel_flaw_spacing(*, plane_spacing, unit):
    """Compare adjacent primarily parallel flaw planes under Fig. 3."""
    limits = {'mm': Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:401:29')), 'in': Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:401:49'), _piping_reference_rc3('rc3:b3112.case186_acceptance:401:52'))}
    if unit not in limits:
        raise ValueError('Select mm or in')
    spacing = _dimension(plane_spacing, 'adjacent plane spacing', allow_zero=True)
    limit = limits[unit]
    return {'combine_as_single_flaw': spacing <= limit, 'plane_spacing': spacing, 'spacing_limit': limit, 'unit': unit, 'clause': 'Case 186 (i)(4)(-b)(-2)', 'pdf_page': _piping_reference_rc3('rc3:b3112.case186_acceptance:408:24')}

def parallel_flaw_envelope(*, plane_spacing, unit, projected_rectangles, weld_thickness):
    """Size two primarily parallel flaws projected into a common section."""
    result = review_parallel_flaw_spacing(plane_spacing=plane_spacing, unit=unit)
    dimensions = flaw_envelope(projected_rectangles, weld_thickness=weld_thickness, expected_count=2)
    if not result['combine_as_single_flaw']:
        return {**result, 'envelope': None}
    return {**result, **dimensions}

def flaw_envelope(projected_rectangles, *, weld_thickness, expected_count):
    """Size the enclosing rectangle of an already established flaw group."""
    if type(expected_count) is not int or expected_count < 1:
        raise ValueError('expected_count must be a positive integer inventory size')
    wall = _dimension(weld_thickness, 'projection wall thickness')
    rectangles = []
    for left, right, near, far in projected_rectangles:
        left, right = (_exact(left), _exact(right))
        near = _dimension(near, 'near edge depth', allow_zero=True)
        far = _dimension(far, 'far edge depth')
        if left >= right or not near < far <= wall:
            raise ValueError('Invalid projected flaw rectangle')
        rectangles.append((left, right, near, far))
    if len(rectangles) != expected_count:
        raise ValueError(f'Provide {expected_count} projected flaw rectangles')
    left = min((rect[0] for rect in rectangles))
    right = max((rect[1] for rect in rectangles))
    near = min((rect[2] for rect in rectangles))
    far = max((rect[3] for rect in rectangles))
    return {'envelope': (left, right, near, far), 'flaw_length': right - left, 'through_dimension': far - near, 'nearest_surface_separation': min(near, wall - far), 'sizing_clause': 'Case 186 (i)(3)'}

def review_surface_connection(flaw_type, *, ut_confirms_not_connected=None, method=None, procedure_met=None, acceptance_met=None):
    """Evaluate the additional surface examination under Case 186 (i)(4)(-a)."""
    flaw_type = normalize_flaw_type(flaw_type)
    for value in (ut_confirms_not_connected, procedure_met, acceptance_met):
        if value is not None and type(value) is not bool:
            raise ValueError('Surface examination evidence must be boolean or unknown')
    methods = {'MT': 'IP-10.4.5.5', 'PT': 'IP-10.4.5.4'}
    if method is not None and method not in methods:
        raise ValueError(_piping_reference_rc3('rc3:b3112.case186_acceptance:453:25'))
    required = flaw_type == 'surface' and ut_confirms_not_connected is not True
    if not required:
        status = 'not_required'
    elif False in (procedure_met, acceptance_met):
        status = 'not_met'
    elif method is None or None in (procedure_met, acceptance_met):
        status = 'needs_evidence'
    else:
        status = 'met'
    return {'status': status, 'required': required, 'method': method, 'method_clause': methods.get(method), 'clause': 'Case 186 (i)(4)(-a)', 'pdf_page': _piping_reference_rc3('rc3:b3112.case186_acceptance:464:95'), 'flaw_type_enum': flaw_type, 'evidence_applied': required, 'unused_evidence': {} if required else {'ut_confirms_not_connected': ut_confirms_not_connected, 'method': method, 'procedure_met': procedure_met, 'acceptance_met': acceptance_met}}

def review_flaw_sizing(*, route, demonstration_met=None, enclosing_rectangle_used=None, length_parallel_to_inside_surface=None):
    """Review the sizing method and geometric evidence under (i)(3)."""
    if route not in ('procedure', 'supplemental_manual'):
        raise ValueError('Select procedure or supplemental_manual')
    clause = 'Case 186 (i)(3)'
    checks = (('demonstration_met', clause, demonstration_met), ('enclosing_rectangle_used', clause, enclosing_rectangle_used), ('length_parallel_to_inside_surface', clause + '(-a)', length_parallel_to_inside_surface))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, label, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        findings.append(Finding(field, label, statuses[value], 262))
    return tuple(findings)

def classify_single_indication(*, through_dimension, nearest_surface_separation):
    """Apply the Fig. 1 surface classification boundary using consistent units."""
    dimension = _dimension(through_dimension, _piping_reference_rc3('rc3:b3112.case186_acceptance:492:46'))
    separation = _dimension(nearest_surface_separation, 'nearest surface separation', allow_zero=True)
    if separation == 0:
        return {'flaw_type': 'surface', 'flaw_type_enum': FlawType.SURFACE, 'figure_panel': 'a'}
    if 2 * separation <= dimension:
        return {'flaw_type': 'surface', 'flaw_type_enum': FlawType.SURFACE, 'figure_panel': 'b'}
    return {'flaw_type': 'subsurface', 'flaw_type_enum': FlawType.SUBSURFACE, 'figure_panel': 'c'}

@assessed('table')
def table1_limits(rows, *, weld_thickness, unit, flaw_type, validation_basis=None):
    """Return both Table 1 limits for a classified indication in a thin weld."""
    flaw_type = normalize_flaw_type(flaw_type)
    thresholds = _piping_reference('b3112.case186_acceptance:505:17')
    if unit not in thresholds or flaw_type not in ('surface', 'subsurface'):
        raise ValueError('Select mm or in and surface or subsurface')
    thickness = _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.case186_acceptance:508:43'))
    if thickness >= thresholds[unit]:
        raise ValueError('Weld thickness is outside Table 1')
    row, = (row for row in rows if row['flaw_type'] == flaw_type)
    ratio = Fraction(row['max_depth_ratio'])
    return {'depth_ratio': ratio, 'allowable_depth': ratio * thickness, 'allowable_length': Fraction(row[f'max_length_{unit}']), 'source_rows': [row], 'unit': unit}

@assessed('table')
def table2_length_at_depth(rows, *, weld_thickness, unit, flaw_type, evaluated_depth, validation_basis=None):
    """Invert the tabulated depth-ratio curve at a fixed evaluated depth."""
    flaw_type = normalize_flaw_type(flaw_type)
    depth = _dimension(evaluated_depth, 'evaluated flaw depth')
    thickness = _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.case186_acceptance:523:43'))
    target = depth / thickness
    points = []
    for row in sorted(rows, key=lambda item: Fraction(item['aspect_ratio'])):
        aspect = Fraction(row['aspect_ratio'])
        basis = table2_depth_limit(rows, weld_thickness=thickness, unit=unit, flaw_type=flaw_type, aspect_ratio=aspect)
        points.append((aspect, basis['depth_ratio'], row))
    if not points or any((left[1] > right[1] for left, right in zip(points, points[1:]))):
        raise ValueError('Expected a nondecreasing Table 2 depth-ratio curve')
    index = bisect_left([ratio for _, ratio, _ in points], target)
    if index == 0:
        return {'status': 'no_finite_table_length_limit', 'source_rows': [points[_piping_reference_rc3('rc3:b3112.case186_acceptance:535:81')][_piping_reference_rc3('rc3:b3112.case186_acceptance:535:84')]]}
    if index == len(points):
        return {'status': 'depth_above_table_range', 'source_rows': [points[-_piping_reference_rc3('rc3:b3112.case186_acceptance:537:77')][_piping_reference_rc3('rc3:b3112.case186_acceptance:537:80')]]}
    lo_aspect, lo_ratio, lo_row = points[index - 1]
    hi_aspect, hi_ratio, hi_row = points[index]
    aspect = lo_aspect + (hi_aspect - lo_aspect) * (target - lo_ratio) / (hi_ratio - lo_ratio)
    length = depth / aspect
    minimum = Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:542:23') if unit == 'mm' else _piping_reference_rc3('rc3:b3112.case186_acceptance:542:50'))
    return {'status': 'calculated', 'table_length_limit': length, 'note_c_length': minimum, 'note_c_available': length < minimum, 'source_rows': [lo_row, hi_row]}

@assessed('table')
def table2_depth_limit(rows, *, weld_thickness, unit, flaw_type, aspect_ratio, validation_basis=None):
    """Evaluate the Table 2 bands and permitted linear interpolation."""
    flaw_type = normalize_flaw_type(flaw_type)
    if unit not in ('mm', 'in') or flaw_type not in ('surface', 'subsurface'):
        raise ValueError('Select mm or in and surface or subsurface')
    thickness = _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.case186_acceptance:554:43'))
    aspect = _dimension(aspect_ratio, _piping_reference_rc3('rc3:b3112.case186_acceptance:555:38'), allow_zero=True)
    rows = sorted(rows, key=lambda row: Fraction(row['aspect_ratio']))
    axis = [Fraction(row['aspect_ratio']) for row in rows]
    if not axis or aspect < axis[0] or aspect > axis[-1]:
        raise ValueError('Aspect ratio is outside Table 2')
    index = bisect_left(axis, aspect)
    if axis[index] == aspect:
        selected = rows[index:index + 1]
        aspect_weight = Fraction()
    else:
        selected = rows[index - 1:index + 1]
        aspect_weight = (aspect - axis[index - 1]) / (axis[index] - axis[index - 1])
    first = selected[0]
    low_start, low_end = map(Fraction, first['lower_band'][f'thickness_{unit}'])
    high_start, high_end = map(Fraction, first['upper_band'][f'thickness_{unit}'])
    if not low_start <= thickness <= high_end:
        raise ValueError('Weld thickness is outside Table 2')
    if thickness <= low_end:
        thickness_weight = Fraction()
    elif thickness >= high_start:
        thickness_weight = Fraction(_piping_reference_rc3('rc3:b3112.case186_acceptance:575:36'))
    else:
        thickness_weight = (thickness - low_end) / (high_start - low_end)

    def band_value(band):
        low = Fraction(selected[_piping_reference_rc3('rc3:b3112.case186_acceptance:580:32')][band][flaw_type])
        high = Fraction(selected[-_piping_reference_rc3('rc3:b3112.case186_acceptance:581:34')][band][flaw_type])
        return low + aspect_weight * (high - low)
    lower = band_value('lower_band')
    upper = band_value('upper_band')
    ratio = lower + thickness_weight * (upper - lower)
    return {'depth_ratio': ratio, 'allowable_depth': ratio * thickness, 'aspect_weight': aspect_weight, 'thickness_weight': thickness_weight, 'source_rows': selected, 'unit': unit}
