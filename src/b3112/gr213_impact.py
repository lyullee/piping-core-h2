"""Charpy test-temperature and acceptance rules under GR-2.1.3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from .pl1_scope import _measurement
from .gr52_operations import _work_control_finding
PRODUCT_SPECIFICATIONS = {'pipe': 'A333', 'tube': 'A334', 'fittings': 'A420', 'forgings': 'A350', 'castings': 'A352', 'bolting': 'A320', 'plate': 'A20'}
A5_LOWER_THICKNESS_MULTIPLIER = '0.5'
A5_UPPER_OFFSET = _piping_reference('b3112.gr213_impact:17:18')

def review_production_weld_impact_exemption(*, tested_during_weld_procedure_qualification: bool | None=None, meets_table_gr2111: bool | None=None):
    """Assess whether qualification impact testing can satisfy GR-2.1.2(b)."""
    evidence = (tested_during_weld_procedure_qualification, meets_table_gr2111)
    if any((value is not None and type(value) is not bool for value in evidence)):
        raise ValueError('Weld qualification evidence must be bool or None')
    eligible = False if False in evidence else None if None in evidence else True
    return _work_control_finding('production_weld_impact_retest_exemption_eligible', 'GR-2.1.3', True, eligible, page=35)

def validate_production_weld_impact_stored_result(case):
    """See the public API and extraction documentation."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .ip34_design_evidence import Finding
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    values = case.get('inputs')
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    scoped = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'production_weld_exemption') or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'production_weld_exemption') or (isinstance(review, Finding) and review.field == 'production_weld_impact_retest_exemption_eligible') or (isinstance(values, Mapping) and any((name in values for name in ('tested_during_weld_procedure_qualification', 'meets_table_gr2111'))))
    if not scoped:
        return
    if args != ('production_weld_exemption',) or type(review) is not Finding or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'production_weld_exemption'):
        raise ValueError('Stored production-weld exemption requires its exact invocation, native Finding and assessment')
    inputs = dict(values)
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        inputs.pop(key, None)
    expected = review_production_weld_impact_exemption(**inputs)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored production-weld Finding contradicts original qualification and table evidence')

def review_low_stress_impact_exemption(*, units, design_minimum_temperature=None, stress_ratio=None):
    """See the public API and extraction documentation."""
    temperatures = _piping_reference('b3112.gr213_impact:69:19')
    if type(units) is not str or units not in temperatures:
        raise ValueError('Supply a printed unit system')
    lower, upper = temperatures[units]
    temperature = _measurement(design_minimum_temperature, _piping_reference_rc3('rc3:b3112.gr213_impact:75:59'))
    ratio = _measurement(stress_ratio, _piping_reference_rc3('rc3:b3112.gr213_impact:76:39'), 0)
    limit = Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:77:21'), _piping_reference_rc3('rc3:b3112.gr213_impact:77:24'))
    if temperature is not None and (not lower <= temperature < upper):
        status = 'not_applicable'
    elif ratio is not None and ratio > limit:
        status = 'stress_ratio_condition_not_met'
    elif temperature is None or ratio is None:
        status = 'needs_evidence'
    else:
        status = 'exemption_applies'
    return {'status': status, 'temperature_lower_inclusive': lower, 'temperature_upper_exclusive': upper, 'maximum_stress_ratio': limit, 'stress_ratio': ratio, 'unit_system': units}

def validate_low_stress_impact_stored_result(case, release, project_id):
    """Replay Note2 and validate its optional nested exact stress-ratio calculation."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    low_stress_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'low_stress_impact_exemption') or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'low_stress_impact_exemption') or (isinstance(review, Mapping) and 'maximum_stress_ratio' in review) or (isinstance(payload, Mapping) and 'stress_ratio_review' in payload)
    if not low_stress_scope:
        return
    if args != ('low_stress_impact_exemption',) or type(review) is not dict or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'low_stress_impact_exemption'):
        raise ValueError('Stored low-stress exemption requires its exact invocation, native dictionary and assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    if 'stress_ratio_inputs' in values:
        if 'stress_ratio' in values:
            raise ValueError('Provide stress_ratio or stress_ratio_inputs')
        ratio_inputs = values.pop('stress_ratio_inputs')
        nested = payload.get('stress_ratio_review')
        if not isinstance(ratio_inputs, Mapping) or not isinstance(nested, Mapping):
            raise ValueError('Stored derived stress ratio requires its original inputs and nested material review')
        from .material_runtime import validate_stored_case as validate_material_case
        validate_material_case(dict(wrapper='calculate_stress_ratio', args=(), inputs=ratio_inputs, result=nested), release, project_id)
        values['stress_ratio'] = nested['exact_ratio_basis']['value']
    elif 'stress_ratio_review' in payload:
        raise ValueError('Stored scalar stress ratio has an unbound nested material review')
    expected = review_low_stress_impact_exemption(**values)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored low-stress exemption contradicts original temperature and exact ratio inputs')

def review_small_specimen_exemption(*, units, maximum_obtainable_width=None, design_minimum_temperature=None, material_minimum_temperature=None, applicable_note=3):
    """See the public API and extraction documentation."""
    limits = {'metric': (Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:137:34')), -_piping_reference_rc3('rc3:b3112.gr213_impact:137:43')), 'customary': (Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:137:71')), -_piping_reference_rc3('rc3:b3112.gr213_impact:137:82'))}
    if type(units) is not str or units not in limits:
        raise ValueError('Supply a printed unit system')
    if type(applicable_note) is not int or applicable_note not in _piping_reference('b3112.gr213_impact:138:66'):
        raise ValueError('Select applicable Note (3) or Note (4)')
    width_limit, fallback_temperature = limits[units]
    width = _measurement(maximum_obtainable_width, 'maximum obtainable specimen width', 0)
    if width == 0:
        raise ValueError('Maximum obtainable specimen width must be positive')
    design = _measurement(design_minimum_temperature, _piping_reference_rc3('rc3:b3112.gr213_impact:146:54'))
    material = _measurement(material_minimum_temperature, _piping_reference_rc3('rc3:b3112.gr213_impact:147:58'))
    floor = None if applicable_note == 4 or material is None else min(material, fallback_temperature)
    if width is None:
        status = 'needs_evidence'
    elif width >= width_limit:
        status = 'not_applicable'
    elif applicable_note == 4:
        status = 'exemption_applies'
    elif floor is None or design is None:
        status = 'needs_evidence'
    else:
        status = 'exemption_applies' if design >= floor else 'temperature_condition_not_met'
    return {'status': status, 'width_limit': width_limit, 'minimum_permitted_temperature': floor, 'unit_system': units}

def _validate_small_specimen_lookup(lookup):
    from collections.abc import Mapping
    if not isinstance(lookup, Mapping):
        raise ValueError('IX-1A minimum lookup requires an explicit mapping')
    spec = lookup.get('spec')
    if type(spec) is not str or not spec.strip():
        raise ValueError('IX-1A minimum lookup requires a native specification string')
    for name in ('pdf_page', 'row_in_block'):
        value = lookup.get(name)
        if type(value) is not int or value <= 0:
            raise ValueError('IX-1A minimum lookup requires positive integer page and row identities')
    if lookup.get('row_verified') is not None and type(lookup['row_verified']) is not bool:
        raise ValueError('row_verified must be bool or None')

def _verify_small_specimen_source_rows(lookup, rows):
    """Check the complete selected inventory against the local extraction profile."""
    from .charpy_profile import SMALL_SPECIMEN_IX1A_ROWS
    from .provenance import provenance_sha256
    _validate_small_specimen_lookup(lookup)
    identity = (lookup['spec'].strip().upper(), lookup['pdf_page'], lookup['row_in_block'])
    expected = sorted((row[3] for row in SMALL_SPECIMEN_IX1A_ROWS if row[:3] == identity))
    if sorted((provenance_sha256(row) for row in rows)) != expected:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:186:25'))

def _small_specimen_minimum_inputs(inputs, minimum_review):
    """Preserve printed Celsius points and the existing bounding-floor policy."""
    from copy import deepcopy
    values = dict(inputs)
    selected = deepcopy(minimum_review)
    minimum = selected['minimum_temperature_f']
    if minimum is not None:
        if values.get('units') == 'metric':
            minimum = selected.get('minimum_temperature_c', Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:197:69'), _piping_reference_rc3('rc3:b3112.gr213_impact:197:72')) * (minimum - 32))
        values['material_minimum_temperature'] = minimum
    else:
        bracket = selected.get('curve_minimum_review', {})
        if bracket.get('status') == 'between_printed_rows':
            column = {'metric': 'temperature_c', 'customary': 'temperature_f'}.get(values.get('units'))
            if column is not None:
                bounds = tuple((Fraction(row[column]) for row in bracket['rows']))
                boundary_reviews = tuple((review_small_specimen_exemption(**values, material_minimum_temperature=value) for value in bounds))
                selected['boundary_reviews'] = boundary_reviews
                floors = {review['minimum_permitted_temperature'] for review in boundary_reviews}
                if len(floors) == 1:
                    values['material_minimum_temperature'] = min(bounds)
                    selected['status'] = 'exemption_floor_resolved_from_bounds'
    return (values, selected)

def validate_small_specimen_stored_result(case):
    """Replay Note3/4 and canonical row/curve selection without reading a database."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from copy import deepcopy
    from types import SimpleNamespace
    from .charpy_evidence import CharpyAssessment
    from .charpy_profile import SMALL_SPECIMEN_IX1A_ROWS
    from .material_profile import PROFILE
    from .provenance import provenance_sha256 as sha
    from .snapshot import Snapshot
    payload = case.get('result')
    args = case.get('args', ())
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    scoped = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'small_specimen_exemption') or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'small_specimen_exemption') or (isinstance(review, Mapping) and 'width_limit' in review) or (isinstance(payload, Mapping) and 'material_minimum_review' in payload)
    if not scoped:
        return
    if args != ('small_specimen_exemption',) or type(review) is not dict or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'small_specimen_exemption'):
        raise ValueError('Stored small-specimen exemption requires its exact invocation, dictionary and assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    if 'ix1a_minimum_lookup' in values:
        if values.get('applicable_note', 3) != 3 or 'material_minimum_temperature' in values:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:246:29'))
        lookup = values.pop('ix1a_minimum_lookup')
        _validate_small_specimen_lookup(lookup)
        nested = payload.get('material_minimum_review')
        if not isinstance(nested, Mapping):
            raise ValueError('Stored IX-1A minimum lookup requires its nested source review')
        identity = (lookup['spec'].strip().upper(), lookup['pdf_page'], lookup['row_in_block'])
        selected = [row for row in SMALL_SPECIMEN_IX1A_ROWS if row[:3] == identity]
        if len(selected) == 1:
            rows = [nested.get('source_row')]
            _verify_small_specimen_source_rows(lookup, rows)
        else:
            rows = [None] * len(selected)
        reader = SimpleNamespace(stress_rows=lambda *args, **kwargs: deepcopy(rows), minimum_temperature_table=lambda curve: [deepcopy(row) for row in PROFILE['datasets']['gr_minimum_temperatures'] if row['curve'] == curve], minimum_temperature_notes=lambda kind=None: [deepcopy(row) for row in PROFILE['datasets']['gr_minimum_temperature_notes'] if kind is None or row['kind'] == kind])
        reader.minimum_temperature_bracket = lambda *args, **kwargs: Snapshot.minimum_temperature_bracket(reader, *args, **kwargs)
        if len(selected) == 1:
            expected_minimum = Snapshot._charpy_ix1a_minimum(reader, **lookup)
        else:
            from inspect import signature
            signature(Snapshot._charpy_ix1a_minimum).bind(reader, **lookup)
            expected_minimum = dict(status='ambiguous' if selected else 'no_match', minimum_temperature_f=None)
        values, expected_minimum = _small_specimen_minimum_inputs(values, expected_minimum)
        if sha(nested) != sha(expected_minimum):
            raise ValueError('Stored IX-1A minimum, curve bounds or floor contradict its canonical source and inputs')
    elif 'material_minimum_review' in payload:
        raise ValueError('Stored scalar minimum has an unbound nested IX-1A review')
    expected = review_small_specimen_exemption(**values)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored small-specimen exemption contradicts original width, note and minimum temperature')

def weld_test_piece_thickness_range(thickness, *, units):
    """See the public API and extraction documentation."""
    if type(units) is not str or units not in A5_UPPER_OFFSET:
        raise ValueError('Supply a printed unit system')
    actual = _required(thickness, 'test piece thickness', 0)
    if actual <= 0:
        raise ValueError('Test piece thickness must be positive')
    return (actual * Fraction(A5_LOWER_THICKNESS_MULTIPLIER), actual + Fraction(A5_UPPER_OFFSET[units]))

@owned_record
@dataclass(frozen=True)
class MaterialTestReview:
    minimum_tests: int | None
    expected_testing_party: str
    findings: tuple

def review_material_impact_tests(*, column, product_specification_minimum=None, material_specification_minimum=None, actual_test_count=None, testing_party=None, specimen_location_and_orientation_met=None, manufacturer_certified_report_obtained=None, manufacturer_specimens_representative=None, use_haz_tests=False, welding_used=None):
    """See the public API and extraction documentation."""
    parties = {'A': {'manufacturer'}, 'B': {'fabricator', 'erector'}}
    if type(column) is not str or column not in parties:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:314:25'))
    if type(use_haz_tests) is not bool or (welding_used is not None and type(welding_used) is not bool):
        raise ValueError('Use Boolean HAZ route and welding evidence')
    if testing_party is not None and (type(testing_party) is not str or testing_party not in parties['A'] | parties['B']):
        raise ValueError('Unknown testing party')
    for value in (product_specification_minimum, material_specification_minimum, actual_test_count):
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError('Test counts must be nonnegative integers')
    specified = (product_specification_minimum, material_specification_minimum) if column == 'A' else (product_specification_minimum,)
    minimum = None if None in specified else max(specified)
    count_ok = None if actual_test_count is None or minimum is None else actual_test_count >= minimum
    if use_haz_tests and welding_used is not True:
        count_ok = None
    checks = (('minimum_material_test_count_met', f"{column}{_piping_reference_rc3('rc3:b3112.gr213_impact:330:54:f1')}", True, count_ok), ('specimen_location_and_orientation_met', 'A-2', True, specimen_location_and_orientation_met), ('testing_party_matches_column', f"{column}{_piping_reference_rc3('rc3:b3112.gr213_impact:332:51:f1')}", True, None if testing_party is None else testing_party in parties[column]), ('manufacturer_certified_report_obtained', 'Note (1)', column == 'A', manufacturer_certified_report_obtained), ('manufacturer_specimens_representative', 'Note (1)', column == 'A', manufacturer_specimens_representative))
    findings = tuple((_work_control_finding(field, f'Table GR-2.1.3-1 {item}', applies, value, page=39) for field, item, applies, value in checks))
    if use_haz_tests:
        findings += (_work_control_finding('haz_tests_may_replace_base_material_tests', _piping_reference_rc3('rc3:b3112.gr213_impact:342:88'), True, welding_used, page=_piping_reference_rc3('rc3:b3112.gr213_impact:343:68')),)
    return MaterialTestReview(minimum, 'manufacturer' if column == 'A' else 'fabricator_or_erector', findings)

def validate_material_impact_tests_stored_result(case):
    """Replay the three native material fields, all findings and their table links."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .charpy_profile import STRUCTURED_ROWS
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    material_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'material_tests') or isinstance(review, MaterialTestReview) or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'material_tests')
    if not material_scope:
        return
    if args != ('material_tests',) or type(review) is not MaterialTestReview or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'material_tests'):
        raise ValueError('Stored material impact tests require their exact invocation, native result and assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    expected = review_material_impact_tests(**values)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored material impact fields or findings contradict original inputs')
    rows = {row['item']: row for row in STRUCTURED_ROWS['GR-2.1.3-1']}
    expected_links = [dict(finding=finding, table_row=rows[finding.clause.removeprefix('Table GR-2.1.3-1 ')]) for finding in expected.findings if finding.status != 'not_applicable']
    if sha(payload.get('table_rule_evidence')) != sha(expected_links):
        raise ValueError('Stored material impact findings contradict their required table rows')

def _validate_weld_piece_input_shapes(values):
    """Preserve raw sequence and mapping roles before Snapshot materialization."""
    from collections.abc import Mapping
    if not isinstance(values, Mapping):
        raise ValueError('Weld-piece inputs require a mapping')
    for name in ('test_piece_thicknesses', 'material_thicknesses', 'b5_required_lot_ids'):
        value = values.get(name)
        if value is None:
            continue
        if isinstance(value, (Mapping, str, bytes, bytearray, memoryview)):
            raise ValueError(f'{name} requires a collection of values')
        try:
            iter(value)
        except TypeError as error:
            raise ValueError(f'{name} requires a collection of values') from error
    for name in ('b5_alternate_evidence', 'a5_reuse_evidence', 'b5_lot_piece_counts'):
        value = values.get(name)
        if value is not None and (not isinstance(value, Mapping) or any((type(key) is not str for key in value))):
            raise ValueError(f'{name} requires a mapping with native string keys')

def review_weld_impact_pieces(*, column, combination_coverage=None, representative_heat_treatment=None, thickness_coverage=None, lot_coverage=None, a5_reuse_or_qualification_verified=None, weld_metal_specimens=None, haz_required=None, haz_specimens=None, weld_metal_notch_location_and_axis_met=None, haz_notch_location_and_axis_met=None, haz_notch_in_etched_zone=None, haz_notch_axis_normal=None, haz_fracture_area_maximized=None, weld_specimen_face_distance=None, units='metric', testing_party=None, test_piece_thicknesses=None, material_thicknesses=None, b5_alternate_evidence=None, a5_reuse_evidence=None, b5_lot_piece_counts=None, b5_required_lot_ids=None, b5_lot_definition_verified=None):
    """See the public API and extraction documentation."""
    _validate_weld_piece_input_shapes(locals())
    if type(column) is not str or column not in ('A', 'B') or type(units) is not str or (units not in TEMPERATURE_REDUCTION):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:423:25'))
    if a5_reuse_or_qualification_verified is not None and type(a5_reuse_or_qualification_verified) is not bool:
        raise ValueError('a5_reuse_or_qualification_verified must be bool or None')
    for count in (weld_metal_specimens, haz_specimens):
        if count is not None and (type(count) is not int or count < 0):
            raise ValueError('Specimen counts must be nonnegative integers')
    if testing_party is not None and (type(testing_party) is not str or testing_party not in ('manufacturer', 'fabricator', 'erector')):
        raise ValueError('Unknown testing party')
    distance = _measurement(weld_specimen_face_distance, 'weld specimen face distance', 0)
    alternate_checks = ()
    if b5_alternate_evidence is not None:
        if column != 'B' or a5_reuse_or_qualification_verified is not None:
            raise ValueError('Supply B-5(b) evidence for column B or an alternate qualification summary')
        required_fields = ('b1_test_count_met', 'b2_specimen_location_and_orientation_met')
        if b5_alternate_evidence.keys() - set(required_fields):
            raise ValueError('Unknown B-5(b) evidence')
        alternate_checks = tuple(((field, 'B-5(b)', True, b5_alternate_evidence.get(field)) for field in required_fields))
    use_a5 = column == 'A' or a5_reuse_or_qualification_verified is True or b5_alternate_evidence is not None
    lot_definition_checks = ()
    if b5_lot_definition_verified is not None:
        if use_a5:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:445:29'))
        lot_definition_checks = (('b5_lot_definition_verified', 'Note (4)', True, b5_lot_definition_verified),)
    lot_checks = ()
    if b5_required_lot_ids is not None and b5_lot_piece_counts is None:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:449:25'))
    if b5_lot_piece_counts is not None:
        if use_a5 or lot_coverage is not None:
            raise ValueError('Supply lot piece counts on the B-5(a) route without a coverage summary')
        if isinstance(b5_required_lot_ids, (str, bytes)):
            raise ValueError('Supply a collection of required lot identifiers')
        lot_ids = tuple(b5_lot_piece_counts if b5_required_lot_ids is None else b5_required_lot_ids)
        if not lot_ids:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:457:29'))
        if any((type(lot_id) is not str or not lot_id.strip() for lot_id in lot_ids)):
            raise ValueError('Supply nonempty lot identifiers')
        if len(set(lot_ids)) != len(lot_ids) or b5_lot_piece_counts.keys() - set(lot_ids):
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:461:29'))
        lot_checks = []
        for lot_id in lot_ids:
            count = b5_lot_piece_counts.get(lot_id)
            if count is not None and (type(count) is not int or count < 0):
                raise ValueError('Lot piece counts must be nonnegative integers or None')
            lot_checks.append((f'lot_piece_count.{lot_id}', 'B-5(a)', True, None if count is None else count >= _piping_reference_rc3('rc3:b3112.gr213_impact:467:112')))
        states = [check[3] for check in lot_checks]
        lot_coverage = False if False in states else None if None in states else True
    reuse_checks = ()
    if a5_reuse_evidence is not None:
        if not use_a5:
            raise ValueError('A-5(b) reuse requires the A-5 route')
        reuse_fields = _piping_reference('b3112.gr213_impact:472:23')
        if a5_reuse_evidence.keys() - set(reuse_fields):
            raise ValueError('Unknown A-5(b) evidence')
        reuse_checks = tuple(((field, 'A-5(b)', True, a5_reuse_evidence.get(field)) for field in reuse_fields))
    if test_piece_thicknesses is not None or material_thicknesses is not None:
        if not use_a5 or thickness_coverage is not None:
            raise ValueError('Supply measured thicknesses only on the A-5 route and without a prior verdict')
        if test_piece_thicknesses is None or material_thicknesses is None:
            raise ValueError('Both test piece and material thicknesses are required')
        ranges = tuple((weld_test_piece_thickness_range(value, units=units) for value in test_piece_thicknesses))
        required = tuple((_required(value, _piping_reference_rc3('rc3:b3112.gr213_impact:484:42'), 0) for value in material_thicknesses))
        if not required or min(required) <= 0:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:486:29'))
        thickness_coverage = all((any((lower <= value <= upper for lower, upper in ranges)) for value in required))
    haz_details = (('haz_notch_in_etched_zone', haz_notch_in_etched_zone), ('haz_notch_axis_normal', haz_notch_axis_normal), ('haz_fracture_area_maximized', haz_fracture_area_maximized))
    haz_values = tuple((value for _, value in haz_details))
    if any((value is not None and type(value) is not bool for value in haz_values)):
        raise ValueError('HAZ specimen evidence must be bool or None')
    detail_met = False if False in haz_values else True if all(haz_values) else None
    if detail_met is not None:
        if haz_notch_location_and_axis_met is not None and haz_notch_location_and_axis_met is not detail_met:
            raise ValueError('Combined HAZ specimen evidence conflicts with individual checks')
        haz_notch_location_and_axis_met = detail_met
    checks = (('procedure_filler_and_flux_combinations_covered', 'A-4', True, combination_coverage), ('representative_heat_treatment', 'A-4', True, representative_heat_treatment), ('a5_thickness_ranges_covered', 'A-5', use_a5, thickness_coverage), ('b5_lots_covered', 'B-5', column == 'B' and (not use_a5), lot_coverage), ('three_weld_metal_specimens_available', 'Note (3)', True, None if weld_metal_specimens is None else weld_metal_specimens >= _piping_reference_rc3('rc3:b3112.gr213_impact:507:75')), ('three_haz_specimens_available', 'Note (3)', haz_required, None if haz_specimens is None else haz_specimens >= _piping_reference_rc3('rc3:b3112.gr213_impact:509:61')), ('weld_metal_notch_location_and_axis_met', '6(a)', True, weld_metal_notch_location_and_axis_met), ('weld_specimen_face_distance_within_limit', '6(a)', True, None if distance is None else distance <= (Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:512:61'), _piping_reference_rc3('rc3:b3112.gr213_impact:512:64')) if units == 'metric' else Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:512:102'), _piping_reference_rc3('rc3:b3112.gr213_impact:512:105')))), ('haz_notch_location_and_axis_met', '6(b)', haz_required, haz_notch_location_and_axis_met), ('fabricator_or_erector_tested', _piping_reference_rc3('rc3:b3112.gr213_impact:514:41'), True, None if testing_party is None else testing_party in ('fabricator', 'erector')))
    if any((value is not None for _, value in haz_details)):
        checks += tuple(((field, '6(b)', haz_required, value) for field, value in haz_details))
    return tuple((_work_control_finding(field, f'Table GR-2.1.3-1 {item}', applies, value, page=39) for field, item, applies, value in (*checks, *alternate_checks, *reuse_checks, *lot_checks, *lot_definition_checks)))

def validate_weld_impact_pieces_stored_result(case):
    """Replay the complete native tuple and active A5/B5 table links."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .charpy_profile import STRUCTURED_ROWS
    from .ip34_design_evidence import Finding
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    weld_clauses = {'Table GR-2.1.3-1 ' + suffix for suffix in ('A-4', 'A-5', 'B-5', 'Note (3)', '6(a)', '6(b)', _piping_reference_rc3('rc3:b3112.gr213_impact:539:70'), 'A-5(b)', 'B-5(a)', 'B-5(b)', 'Note (4)')}
    weld_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'weld_test_pieces') or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'weld_test_pieces') or (isinstance(review, (tuple, list)) and any((isinstance(item, Finding) and item.clause in weld_clauses for item in review)))
    if not weld_scope:
        return
    if args != ('weld_test_pieces',) or type(review) is not tuple or any((type(item) is not Finding for item in review)) or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'weld_test_pieces'):
        raise ValueError('Stored weld-piece review requires its exact invocation, native tuple and assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    expected = review_weld_impact_pieces(**values)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored weld-piece findings contradict original inputs')
    rows = {row['item']: row for row in STRUCTURED_ROWS['GR-2.1.3-1']}
    aliases = {'A-5': 'A-5(a)', 'B-5': 'B-5(a)'}
    expected_links = []
    for finding in expected:
        if finding.status != 'not_applicable':
            label = finding.clause.removeprefix('Table GR-2.1.3-1 ')
            expected_links.append(dict(finding=finding, table_row=rows[aliases.get(label, label)]))
    if sha(payload.get('table_rule_evidence')) != sha(expected_links):
        raise ValueError('Stored weld-piece findings contradict their required table rows')

def _validate_bolting_limit_maps(strength_limits, size_limits):
    """Validate every supplied pure-core threshold without changing valid value types."""
    from collections.abc import Mapping
    for name, values in (('strength limits', strength_limits), (_piping_reference_rc3('rc3:b3112.gr213_impact:571:64'), size_limits)):
        if values is None:
            continue
        if not isinstance(values, Mapping) or not values or any((type(key) is not str or not key.strip() for key in values)):
            raise ValueError(f'{name} require a nonempty mapping of native unit strings')
        for value in values.values():
            if _required(value, name, 0) <= 0:
                raise ValueError(f'{name} must contain positive exact numeric thresholds')

def review_bolting_impact_basis(*, nominal_size=None, unit='mm', strength_level_applies=None, astm_a320_selected=None, applicable_requirements_met=None, carbon_or_low_alloy_steel=None, specified_minimum_tensile_strength=None, strength_unit='MPa', strength_limits=None, size_limits=None):
    """See the public API and extraction documentation."""
    from .pl1_scope import _measurement
    _validate_bolting_limit_maps(strength_limits, size_limits)
    limits = _piping_reference('b3112.gr213_impact:589:13') if size_limits is None else size_limits
    if strength_limits is None:
        strength_limits = _piping_reference('b3112.gr213_impact:591:26')
    if type(strength_unit) is not str or strength_unit not in strength_limits:
        raise ValueError('Select MPa or ksi')
    if type(unit) is not str or unit not in limits:
        raise ValueError('Select mm or in')
    for value in (strength_level_applies, astm_a320_selected, applicable_requirements_met, carbon_or_low_alloy_steel):
        if value is not None and type(value) is not bool:
            raise ValueError('Bolting impact evidence must be bool or None')
    size = _measurement(nominal_size, 'nominal bolting size', minimum=0)
    if size == 0:
        raise ValueError('Nominal bolting size must be positive')
    strength = _measurement(specified_minimum_tensile_strength, _piping_reference_rc3('rc3:b3112.gr213_impact:603:64'), minimum=0)
    if strength == 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:605:25'))
    strength_threshold = strength_limits[strength_unit]
    if strength is not None or carbon_or_low_alloy_steel is not None:
        if strength_level_applies is not None:
            raise ValueError('Provide either material and strength data or strength_level_applies')
        from .gr52_operations import _both_conditions
        strength_level_applies = _both_conditions(carbon_or_low_alloy_steel, None if strength is None else strength >= strength_threshold)
    limit = limits[unit]
    a320_permitted = None if strength_level_applies is not True or size is None else size <= limit
    basis = None
    met = applicable_requirements_met
    if a320_permitted is False or (a320_permitted is True and astm_a320_selected is False):
        basis = 'GR-2.1.3-3'
        if astm_a320_selected is True:
            met = False
    elif a320_permitted is True and astm_a320_selected is True:
        basis = 'ASTM A320'
    finding = _work_control_finding('bolting_impact_basis_met', _piping_reference_rc3('rc3:b3112.gr213_impact:625:36'), strength_level_applies, met if basis is not None else None, page=41)
    return {'findings': (finding,), 'basis': basis, 'astm_a320_permitted': a320_permitted, 'size_limit': limit, 'unit': unit, 'strength_threshold': strength_threshold, 'strength_unit': strength_unit, 'strength_level_applies': strength_level_applies}

def validate_bolting_impact_basis_stored_result(case):
    """See the public API and extraction documentation."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .ip34_design_evidence import Finding
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    findings = review.get('findings', ()) if isinstance(review, Mapping) else ()
    bolting_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'bolting_impact_basis') or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'bolting_impact_basis') or (isinstance(review, Mapping) and 'astm_a320_permitted' in review) or (isinstance(findings, (tuple, list)) and any((isinstance(item, Finding) and item.field == 'bolting_impact_basis_met' for item in findings)))
    if not bolting_scope:
        return
    if args != ('bolting_impact_basis',) or type(review) is not dict or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'bolting_impact_basis'):
        raise ValueError('Stored bolting basis requires its exact invocation, native dictionary and assessment')
    values = dict(case['inputs'])
    selected = values.pop('include_table_data', False)
    for key in ('charpy_context', 'evidence_records'):
        values.pop(key, None)
    if type(selected) is not bool or {'strength_limits', 'size_limits'}.intersection(values):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:663:25'))
    expected = review_bolting_impact_basis(**values)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored bolting basis members contradict original inputs and printed thresholds')
    if selected:
        raw = payload.get('engine_source_tables')
        if not isinstance(raw, Mapping) or 'GR-2.1.3-3' not in raw or sha(payload.get('tables')) != sha({'GR-2.1.3-3': raw['GR-2.1.3-3']}):
            raise ValueError('Stored bolting legacy tables contradict the required source table')

def review_charpy_procedure(*, product_form, impact_testing_required=None, astm_a370_followed=None, product_specification_requirements_met=None, specimen_count=None, specimen_orientation=None, tl_obtainable=None, full_size_obtainable=None, full_size_used=None, permitted_full_thickness_or_largest_subsize_used=None, specimens_and_tongs_reached_test_temperature=None, specimens_reached_test_temperature=None, tongs_reached_test_temperature=None, table_gr2131_followed=None, methods_and_acceptance_criteria_followed=None):
    """See the public API and extraction documentation."""
    if type(product_form) is not str or product_form not in PRODUCT_SPECIFICATIONS:
        raise ValueError('Unknown Charpy product form')
    if specimen_count is not None and (type(specimen_count) is not int or specimen_count < 0):
        raise ValueError('specimen_count must be a nonnegative integer')
    if specimen_orientation is not None and (type(specimen_orientation) is not str or specimen_orientation not in ('TL', 'LT', 'other')):
        raise ValueError('specimen_orientation must be TL, LT, or other')
    if tl_obtainable is not None and type(tl_obtainable) is not bool:
        raise ValueError('tl_obtainable must be bool or None')
    if full_size_obtainable is not None and type(full_size_obtainable) is not bool:
        raise ValueError('full_size_obtainable must be bool or None')
    for value in (full_size_used, permitted_full_thickness_or_largest_subsize_used):
        if value is not None and type(value) is not bool:
            raise ValueError('Specimen size evidence must be bool or None')
    orientation_ok = {None: None, 'TL': True, 'LT': None if tl_obtainable is None else not tl_obtainable, 'other': False}[specimen_orientation]
    size_ok = full_size_used if full_size_obtainable is True else permitted_full_thickness_or_largest_subsize_used if full_size_obtainable is False else None
    temperature_evidence = (specimens_reached_test_temperature, tongs_reached_test_temperature)
    if any((value is not None and type(value) is not bool for value in temperature_evidence)):
        raise ValueError('Specimen and tong temperature evidence must be bool or None')
    temperatures_met = False if False in temperature_evidence else True if all(temperature_evidence) else None
    if temperatures_met is not None:
        if specimens_and_tongs_reached_test_temperature is not None and specimens_and_tongs_reached_test_temperature is not temperatures_met:
            raise ValueError('Combined Charpy temperature evidence conflicts with individual checks')
        specimens_and_tongs_reached_test_temperature = temperatures_met
    specification = PRODUCT_SPECIFICATIONS[product_form]
    checks = (('astm_a370_followed', '(b)', astm_a370_followed, _piping_reference_rc3('rc3:b3112.gr213_impact:713:58')), (f'astm_{specification.lower()}_requirements_met_subject_to_code_precedence', '(b)', product_specification_requirements_met, _piping_reference_rc3('rc3:b3112.gr213_impact:715:49')), ('three_specimens_per_set', '(c)', None if specimen_count is None else specimen_count == _piping_reference_rc3('rc3:b3112.gr213_impact:716:97'), _piping_reference_rc3('rc3:b3112.gr213_impact:716:100')), ('tl_or_permitted_lt_orientation', '(c)', orientation_ok, _piping_reference_rc3('rc3:b3112.gr213_impact:717:66')), ('required_specimen_size_used', '(c)', size_ok, _piping_reference_rc3('rc3:b3112.gr213_impact:718:56')), ('specimens_and_tongs_reached_test_temperature', '(d)', specimens_and_tongs_reached_test_temperature, _piping_reference_rc3('rc3:b3112.gr213_impact:719:110')), ('table_gr2131_followed', '(a)', table_gr2131_followed, _piping_reference_rc3('rc3:b3112.gr213_impact:720:64')), ('methods_and_acceptance_criteria_followed', '(a)', methods_and_acceptance_criteria_followed, _piping_reference_rc3('rc3:b3112.gr213_impact:721:102')))
    if any((value is not None for value in temperature_evidence)):
        checks += (('specimens_reached_test_temperature', '(d)', specimens_reached_test_temperature, _piping_reference_rc3('rc3:b3112.gr213_impact:725:94')), ('tongs_reached_test_temperature', '(d)', tongs_reached_test_temperature, _piping_reference_rc3('rc3:b3112.gr213_impact:726:86')))
    return tuple((_work_control_finding(field, 'GR-2.1.3' + item, impact_testing_required, value, page=page) for field, item, value, page in checks))

def validate_charpy_procedure_stored_result(case):
    """Replay the complete procedure tuple and its exact selected product source."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .ip34_design_evidence import Finding
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    clauses = {'GR-2.1.3' + suffix for suffix in ('(a)', '(b)', '(c)', '(d)')}
    procedure_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'procedure') or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'procedure') or (isinstance(payload, Mapping) and 'product_specification_source' in payload) or (isinstance(review, (tuple, list)) and any((isinstance(item, Finding) and item.clause in clauses for item in review)))
    if not procedure_scope:
        return
    if args != ('procedure',) or type(review) is not tuple or any((type(item) is not Finding for item in review)) or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'procedure'):
        raise ValueError('Stored Charpy procedure requires its exact invocation, native tuple and assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    values.pop('api5l_annex_g', None)
    expected = review_charpy_procedure(**values)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored Charpy procedure findings contradict original inputs')
    lines = payload.get('source_lines')
    if not isinstance(lines, (tuple, list)):
        raise ValueError('Stored Charpy procedure requires its positioned source lines')
    form = values['product_form']
    selected = [row for row in lines if isinstance(row, Mapping) and row.get('pdf_page') == 40 and (type(row.get('search_text')) is str) and (row['search_text'].casefold() == f'{form} {PRODUCT_SPECIFICATIONS[form]}'.casefold())]
    if len(selected) != 1 or sha(payload.get('product_specification_source')) != sha(selected[0]):
        raise ValueError('Stored Charpy procedure product specification differs from its selected source row')
TEMPERATURE_REDUCTION_ROWS = _piping_reference('b3112.gr213_impact:775:29')
TEMPERATURE_REDUCTION = {'metric': tuple(((Fraction(mm), Fraction(c)) for mm, _, c, _ in TEMPERATURE_REDUCTION_ROWS)), 'customary': tuple(((Fraction(inch), Fraction(f)) for _, inch, _, f in TEMPERATURE_REDUCTION_ROWS))}

def _required(value, field, minimum=None):
    result = _measurement(value, field, minimum)
    if result is None:
        raise ValueError(f"{field}{_piping_reference_rc3('rc3:b3112.gr213_impact:786:34:f1')}")
    return result

def _reduction(value, table):
    if value >= table[-1][0]:
        return (Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:792:24')), False)
    for (lo, a), (hi, b) in zip(table, table[1:]):
        if lo <= value <= hi:
            return (a + (b - a) * (value - lo) / (hi - lo), lo < value < hi)
    raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:796:21'))

@owned_record
@dataclass(frozen=True)
class TemperatureReview:
    reduction: Fraction
    maximum_test_temperature: Fraction
    status: str
    thickness_at_least_full_size: bool = False
    interpolated_dimensions: tuple[str, ...] = ()

def review_charpy_temperature(*, units, material_thickness, specimen_width, design_minimum_temperature, lateral_expansion_required, test_temperature=None):
    """See the public API and extraction documentation."""
    if type(units) is not str or units not in TEMPERATURE_REDUCTION or type(lateral_expansion_required) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:814:25'))
    thickness = _required(material_thickness, _piping_reference_rc3('rc3:b3112.gr213_impact:815:46'), 0)
    width = _required(specimen_width, _piping_reference_rc3('rc3:b3112.gr213_impact:816:38'), 0)
    design = _required(design_minimum_temperature, _piping_reference_rc3('rc3:b3112.gr213_impact:817:51'))
    test = _measurement(test_temperature, _piping_reference_rc3('rc3:b3112.gr213_impact:818:42'))
    if thickness <= 0 or not 0 < width <= thickness:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:820:25'))
    table = TEMPERATURE_REDUCTION[units]
    if width > table[-1][0]:
        raise ValueError('Specimen width exceeds the printed full-size width')
    reduction = Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:824:25'))
    interpolated_dimensions = []
    if not lateral_expansion_required:
        full_size_thickness = thickness >= table[-1][0]
        if full_size_thickness or width < Fraction(_piping_reference_rc3('rc3:b3112.gr213_impact:828:51'), _piping_reference_rc3('rc3:b3112.gr213_impact:828:54')) * thickness:
            reduction, width_interpolated = _reduction(width, table)
            if width_interpolated:
                interpolated_dimensions.append('specimen_width')
            if not full_size_thickness:
                thickness_reduction, thickness_interpolated = _reduction(thickness, table)
                reduction -= thickness_reduction
                if thickness_interpolated:
                    interpolated_dimensions.append('material_thickness')
    maximum = design - reduction
    return TemperatureReview(reduction, maximum, 'needs_evidence' if test is None else 'met' if test <= maximum else 'not_met', thickness_at_least_full_size=thickness >= table[-1][0], interpolated_dimensions=tuple(interpolated_dimensions))

def validate_charpy_temperature_stored_result(case):
    """Recompute all five temperature fields; preserve other Charpy route contracts."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    temperature_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'temperature') or (isinstance(payload, Mapping) and isinstance(payload.get('review'), TemperatureReview)) or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'temperature')
    if not temperature_scope:
        return
    if args != ('temperature',) or not isinstance(payload, Mapping) or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'temperature'):
        raise ValueError('Stored Charpy temperature review requires its exact invocation and native assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    expected = review_charpy_temperature(**values)
    if sha(payload.get('review')) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored Charpy temperature fields contradict original inputs')

def _lateral_reading_iterator(values):
    """Reject mapping keys and binary data before treating values as measurements."""
    from collections.abc import Mapping
    if isinstance(values, (Mapping, str, bytes, bytearray, memoryview)):
        raise ValueError('Lateral-expansion readings require three exact numeric values')
    try:
        return iter(values)
    except TypeError as error:
        raise ValueError('Lateral-expansion readings require three exact numeric values') from error

def review_charpy_lateral_expansion(*, units, initial, retest=None, after_reheat=None, heat_treated_material=False, include_details=False):
    """Review a three-specimen result and the regular retest/reheat paths."""
    limits = _piping_reference('b3112.gr213_impact:898:13')
    if type(units) is not str or units not in limits or type(heat_treated_material) is not bool or (type(include_details) is not bool):
        raise ValueError('Supply a printed unit system and a Boolean heat-treatment flag')
    minimum, retest_floor = map(Fraction, limits[units])

    def readings(values):
        result = tuple((_required(value, _piping_reference_rc3('rc3:b3112.gr213_impact:893:40'), 0) for value in _lateral_reading_iterator(values)))
        if len(result) != 3:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:895:29'))
        return result
    first = readings(initial)
    second = None if retest is None else readings(retest)
    third = None if after_reheat is None else readings(after_reheat)
    initial_met = min(first) >= minimum
    eligible = sum((value < minimum for value in first)) == 1 and min(first) >= retest_floor and (sum(first) >= 3 * minimum)
    retest_met = None if second is None else min(second) >= minimum
    reheat_met = None if third is None else min(third) >= minimum
    may_reheat = not initial_met and retest_met is not True and heat_treated_material and (second is not None or not eligible)

    def outcome(status):
        if not include_details:
            return status
        return {'status': status, 'initial_met': initial_met, 'minimum': minimum, 'unit_system': units, 'retest_floor': retest_floor, 'regular_retest_eligible': eligible, 'regular_retest_met': retest_met, 'reheat_eligible': may_reheat, 'reheat_retest_met': reheat_met}
    if initial_met:
        if second is not None or third is not None:
            raise ValueError('A passing initial set needs no retest')
        return outcome('met')
    if second is not None and (not eligible):
        raise ValueError('Initial results do not qualify for a regular retest')
    if retest_met:
        if third is not None:
            raise ValueError('A passing retest needs no reheat')
        return outcome('met')
    if third is not None:
        if not may_reheat:
            raise ValueError('Results do not qualify for reheat and retest')
        return outcome('met' if reheat_met else 'not_met')
    if eligible and second is None:
        return outcome('retest_permitted')
    return outcome('reheat_and_retest_permitted' if may_reheat else 'not_met')

def validate_charpy_lateral_stored_result(case):
    """Replay the status and all nine detailed members from the original three sets."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    lateral_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'lateral_expansion') or (isinstance(payload, Mapping) and 'lateral_expansion_review' in payload) or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'lateral_expansion')
    if not lateral_scope:
        return
    if args != ('lateral_expansion',) or not isinstance(payload, Mapping) or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'lateral_expansion'):
        raise ValueError('Stored lateral-expansion review requires its exact invocation and native assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    if 'include_details' in values:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:957:25'))
    expected = review_charpy_lateral_expansion(**values, include_details=True)
    if sha(payload.get('review')) != sha(expected['status']) or sha(assessment.review) != sha(expected['status']) or sha(payload.get('lateral_expansion_review')) != sha(expected):
        raise ValueError('Stored lateral-expansion status or detailed results contradict original inputs')
ENERGY_LIMITS = _piping_reference('b3112.gr213_impact:979:16')

@owned_record
@dataclass(frozen=True)
class EnergyReview:
    minimum_average: Fraction | None
    minimum_single: Fraction | None
    initial_average: Fraction
    status: str
    initial_minimum: Fraction | None = None
    specimen_width_ratio: Fraction | None = None
    regular_retest_required: bool | None = None
    retest_minimum: Fraction | None = None

@owned_record
@dataclass(frozen=True)
class WeldImpactBasis:
    base_index: int | None
    status: str
    strength_differences: tuple[Fraction, Fraction] | None = None

def _weld_basis_iterator(values):
    """Require a measurement sequence rather than mapping keys or binary bytes."""
    from collections.abc import Mapping
    if isinstance(values, (Mapping, str, bytes, bytearray, memoryview)):
        raise ValueError('Base-metal strengths require two exact numeric values')
    try:
        return iter(values)
    except TypeError as error:
        raise ValueError('Base-metal strengths require two exact numeric values') from error

def select_weld_impact_basis(*, weld_minimum_tensile_strength, base_minimum_tensile_strengths):
    """See the public API and extraction documentation."""
    weld = _required(weld_minimum_tensile_strength, _piping_reference_rc3('rc3:b3112.gr213_impact:1009:52'), 0)
    bases = tuple((_required(value, _piping_reference_rc3('rc3:b3112.gr213_impact:1010:35'), 0) for value in _weld_basis_iterator(base_minimum_tensile_strengths)))
    if len(bases) != 2 or min(weld, *bases) <= 0:
        raise ValueError('Supply two positive base strengths and a positive weld strength')
    first, second = (abs(value - weld) for value in bases)
    if first == second:
        return WeldImpactBasis(None, 'needs_evidence', (first, second))
    return WeldImpactBasis(0 if first < second else 1, 'selected', (first, second))

def validate_weld_impact_basis_stored_result(case):
    """See the public API and extraction documentation."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    basis_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'weld_energy_basis') or isinstance(review, WeldImpactBasis) or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'weld_energy_basis')
    if not basis_scope:
        return
    if args != ('weld_energy_basis',) or type(review) is not WeldImpactBasis or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'weld_energy_basis'):
        raise ValueError('Stored weld impact basis requires its exact invocation, native result and assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    expected = select_weld_impact_basis(**values)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:1046:25'))

def review_erratic_impact_result(*, erratic_result=None, defective_specimen_caused_result=None, test_procedure_uncertain=None):
    """Return retest eligibility under GR-2.1.3(e)(4)(-c)."""
    flags = (erratic_result, defective_specimen_caused_result, test_procedure_uncertain)
    if any((flag is not None and type(flag) is not bool for flag in flags)):
        raise ValueError('Erratic result evidence must be bool or None')
    causes = flags[1:]
    if erratic_result is False:
        return 'not_applicable'
    if causes == (False, False):
        return 'retest_not_permitted_under_erratic_result_rule'
    if erratic_result is True and True in causes:
        return 'retest_permitted'
    return 'needs_evidence'

def validate_erratic_impact_stored_result(case):
    """See the public API and extraction documentation."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    values = case.get('inputs')
    review = payload.get('review') if isinstance(payload, Mapping) else None
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    scoped = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'erratic_result') or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'erratic_result') or (type(review) is str and review == 'retest_not_permitted_under_erratic_result_rule') or (isinstance(values, Mapping) and any((name in values for name in ('erratic_result', 'defective_specimen_caused_result', 'test_procedure_uncertain'))))
    if not scoped:
        return
    if args != ('erratic_result',) or type(review) is not str or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'erratic_result'):
        raise ValueError('Stored erratic-result review requires its exact invocation, native status and assessment')
    inputs = dict(values)
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        inputs.pop(key, None)
    expected = review_erratic_impact_result(**inputs)
    if sha(review) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored retest permission contradicts original erratic result and cause evidence')

def _energy_reading_iterator(values):
    """A measurement set is an iterable of numbers, not mapping keys or binary data."""
    from collections.abc import Mapping
    if isinstance(values, (Mapping, str, bytes, bytearray, memoryview)):
        raise ValueError('Energy readings require an iterable of three exact numeric values')
    try:
        return iter(values)
    except TypeError as error:
        raise ValueError('Energy readings require an iterable of three exact numeric values') from error

def review_charpy_energy(*, units, specified_minimum_tensile_strength, fully_deoxidized, specimen_width, initial, retest=None):
    """See the public API and extraction documentation."""
    if type(units) is not str or units not in ENERGY_LIMITS or type(fully_deoxidized) is not bool:
        raise ValueError('Supply a printed unit system and Boolean deoxidation classification')
    strength = _required(specified_minimum_tensile_strength, _piping_reference_rc3('rc3:b3112.gr213_impact:1112:61'), 0)
    width = _required(specimen_width, _piping_reference_rc3('rc3:b3112.gr213_impact:1113:38'), 0)
    full_width = TEMPERATURE_REDUCTION[units][-1][0]
    if strength <= 0 or not 0 < width <= full_width:
        raise ValueError('Strength and specimen width must be positive and width cannot exceed full size')

    def readings(values):
        result = tuple((_required(value, _piping_reference_rc3('rc3:b3112.gr213_impact:1119:40'), 0) for value in _energy_reading_iterator(values)))
        if len(result) != 3:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr213_impact:1121:29'))
        return result
    first = readings(initial)
    second = None if retest is None else readings(retest)
    average = sum(first) / 3
    (low, mid, high), killed, other = ENERGY_LIMITS[units]
    if strength >= high:
        return EnergyReview(None, None, average, 'lateral_expansion_required')
    band = 0 if strength <= low else 1 if strength <= mid else 2
    pair = (killed if fully_deoxidized else other)[band]
    if pair is None:
        return EnergyReview(None, None, average, 'no_tabulated_energy_criterion')
    required_average, minimum = (Fraction(value) * width / full_width for value in pair)
    below_average = sum((value < required_average for value in first))
    below_minimum = sum((value < minimum for value in first))
    if average >= required_average and below_average <= 1 and (below_minimum == 0):
        status = 'met'
    elif average >= minimum and below_average > 1 or below_minimum == 1:
        status = 'retest_required'
    else:
        status = 'not_met'
    retest_required = status == 'retest_required'
    retest_minimum = None
    if retest is not None:
        if not retest_required:
            raise ValueError('Initial results do not trigger the regular energy retest')
        retest_minimum = min(second)
        status = 'met' if retest_minimum >= required_average else 'not_met'
    return EnergyReview(required_average, minimum, average, status, min(first), width / full_width, retest_required, retest_minimum)

def validate_charpy_energy_stored_result(case):
    """Recompute eight energy fields and reject kind/assessment-removal bypasses."""
    if case.get('wrapper') != 'review_gr_charpy':
        return
    from collections.abc import Mapping
    from .charpy_evidence import CharpyAssessment
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    args = case.get('args', ())
    assessment = payload.get('charpy_assessment') if isinstance(payload, Mapping) else None
    energy_scope = isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'energy') or (isinstance(payload, Mapping) and isinstance(payload.get('review'), EnergyReview)) or (isinstance(assessment, CharpyAssessment) and assessment.kind == 'energy')
    if not energy_scope:
        return
    if args != ('energy',) or not isinstance(payload, Mapping) or (not isinstance(assessment, CharpyAssessment)) or (assessment.kind != 'energy'):
        raise ValueError('Stored Charpy energy review requires its exact invocation and native assessment')
    values = dict(case['inputs'])
    for key in ('charpy_context', 'evidence_records', 'include_table_data'):
        values.pop(key, None)
    expected = review_charpy_energy(**values)
    if sha(payload.get('review')) != sha(expected) or sha(assessment.review) != sha(expected):
        raise ValueError('Stored Charpy energy fields contradict original inputs')
