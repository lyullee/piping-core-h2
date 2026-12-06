"""IP-2.2.7 stress bases using a consistent stress unit."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from dataclasses import dataclass, field
from fractions import Fraction
from .ip106_hydrostatic import _number
from collections.abc import Mapping
from .provenance import SourceSnapshot, provenance_sha256

@dataclass(frozen=True)
class DesignStressBasis:
    upper_bound: Fraction | None
    criteria: Mapping[str, Fraction | None]
    governing_criteria: tuple[str, ...]
    room_temperature_strengths: Mapping[str, Fraction] = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, 'criteria', SourceSnapshot(self.criteria))
        object.__setattr__(self, 'room_temperature_strengths', SourceSnapshot(self.room_temperature_strengths))
        object.__setattr__(self, 'governing_criteria', tuple(self.governing_criteria))

    @property
    def provenance_sha256(self):
        return provenance_sha256(self)

    def same_provenance(self, other):
        return type(other) is type(self) and self.provenance_sha256 == other.provenance_sha256

def _optional_stress(value, field):
    return None if value is None else _number(value, field, positive=True)

def calculate_room_temperature_strength_basis(*, specified_minimum_yield, specified_minimum_tensile, r_y, r_t):
    """Apply IP-2.2.7(b)(8) using the supplied dimensionless R_Y and R_T factors."""
    sy = _number(specified_minimum_yield, _piping_reference_rc3('rc3:b3112.ip227_design_stress:38:42'), positive=True)
    st = _number(specified_minimum_tensile, _piping_reference_rc3('rc3:b3112.ip227_design_stress:39:44'), positive=True)
    yield_factor = _number(r_y, 'R_Y', positive=True)
    tensile_factor = _number(r_t, 'R_T', positive=True)
    return {'yield_strength': sy * yield_factor, 'tensile_strength': Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:42:78'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:42:82')) * st * tensile_factor}

def derive_unlisted_temperature_strength(*, specified_minimum, expected_at_temperature, expected_at_room_temperature):
    """See the public API and extraction documentation."""
    return _number(specified_minimum, _piping_reference_rc3('rc3:b3112.ip227_design_stress:47:39'), positive=True) * _number(expected_at_temperature, _piping_reference_rc3('rc3:b3112.ip227_design_stress:48:47'), positive=True) / _number(expected_at_room_temperature, 'expected room-temperature strength', positive=True)

def deformation_sensitive_stress_options(*, table_ix1a_stress=None, table_y1_yield=None):
    """Return the two recommended IP-2.2.7(c) alternatives separately."""
    table = _optional_stress(table_ix1a_stress, 'IX-1A stress')
    yield_at_temperature = _optional_stress(table_y1_yield, 'Y-1 yield')
    return {'from_ix1a': None if table is None else table * Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:57:65'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:57:68')), 'from_y1': None if yield_at_temperature is None else yield_at_temperature * Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:58:93'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:58:96'))}

def _validate_design_stress_inputs(material_route, average_creep_stress, average_rupture_stress, minimum_rupture_stress):
    """Validate supplied inactive values without making their criteria applicable."""
    if type(material_route) is not str:
        raise ValueError('material_route requires a native string token')
    for value, name in ((average_creep_stress, 'average creep stress'), (average_rupture_stress, 'average rupture stress'), (minimum_rupture_stress, 'minimum rupture stress')):
        _optional_stress(value, name)

def calculate_design_stress_basis(*, material_route, creep_criteria_apply, specified_minimum_tensile=None, specified_minimum_yield=None, tensile_at_temperature=None, yield_at_temperature=None, annealed_bolting_limit=None, average_creep_stress=None, average_rupture_stress=None, minimum_rupture_stress=None, r_y=None, r_t=None) -> DesignStressBasis:
    """See the public API and extraction documentation."""
    _validate_design_stress_inputs(material_route, average_creep_stress, average_rupture_stress, minimum_rupture_stress)
    if type(creep_criteria_apply) is not bool:
        raise ValueError('creep_criteria_apply must be bool')
    if material_route not in _piping_reference('b3112.ip227_design_stress:89:29'):
        raise ValueError('Unknown IP-2.2.7 material route')
    if material_route == 'enhanced_bolting' and creep_criteria_apply:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip227_design_stress:85:25'))
    if annealed_bolting_limit is not None and material_route != 'enhanced_bolting':
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip227_design_stress:87:25'))
    st = _optional_stress(specified_minimum_tensile, _piping_reference_rc3('rc3:b3112.ip227_design_stress:88:53'))
    sy = _optional_stress(specified_minimum_yield, _piping_reference_rc3('rc3:b3112.ip227_design_stress:89:51'))
    tensile = _optional_stress(tensile_at_temperature, 'tensile at temperature')
    yield_stress = _optional_stress(yield_at_temperature, 'yield at temperature')
    two_thirds = Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:92:26'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:92:29'))

    def lower(first, second):
        return None if None in (first, second) else min(first, second)

    def scale(value, factor):
        return None if value is None else value * factor
    bolting = material_route in ('bolting', 'enhanced_bolting')
    room_temperature_strengths = {}
    if r_y is not None or r_t is not None:
        if bolting:
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip227_design_stress:104:29'))
        if r_y is None or r_t is None or sy is None or (st is None):
            raise ValueError('R_Y and R_T require both factors and both specified minimum strengths')
        room_temperature_strengths = calculate_room_temperature_strength_basis(specified_minimum_yield=sy, specified_minimum_tensile=st, r_y=r_y, r_t=r_t)
        sy = room_temperature_strengths['yield_strength']
        st = room_temperature_strengths['tensile_strength']
    if material_route == 'enhanced_bolting':
        enhanced = lower(scale(st, Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:113:44'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:113:47'))), scale(sy, Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:113:71'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:113:74'))))
        annealed = _optional_stress(annealed_bolting_limit, 'annealed bolting limit')
        criteria = {'(a)(3)': None if None in (enhanced, annealed) else max(enhanced, annealed)}
    else:
        tensile_factor = Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:117:34'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:117:37')) if bolting else Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:117:65'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:117:68'))
        yield_factor = Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:118:32'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:118:35')) if material_route == 'austenitic_or_similar_nickel' else two_thirds
        prefix = '(a)' if bolting else '(b)'
        yield_paragraph = '(3)' if yield_factor != two_thirds else '(2)'
        criteria = {prefix + '(1)': scale(lower(st, tensile), tensile_factor), prefix + yield_paragraph: lower(scale(sy, two_thirds), scale(yield_stress, yield_factor))}
    if bolting:
        criteria['(a)(4)'] = scale(yield_stress, two_thirds)
    if creep_criteria_apply:
        first = 5 if bolting else 4
        for index, field, value, factor in ((first, 'average creep stress', average_creep_stress, _piping_reference_rc3('rc3:b3112.ip227_design_stress:130:66')), (first + _piping_reference_rc3('rc3:b3112.ip227_design_stress:131:21'), 'average rupture stress', average_rupture_stress, Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:131:83'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:131:87'))), (first + _piping_reference_rc3('rc3:b3112.ip227_design_stress:132:21'), 'minimum rupture stress', minimum_rupture_stress, Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:132:83'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:132:86')))):
            criteria[f'{prefix}({index})'] = scale(_optional_stress(value, field), factor)
    if None in criteria.values():
        return DesignStressBasis(None, criteria, (), room_temperature_strengths)
    minimum = min(criteria.values())
    governing = tuple((clause for clause, value in criteria.items() if value == minimum))
    bound = minimum * Fraction(_piping_reference_rc3('rc3:b3112.ip227_design_stress:139:31'), _piping_reference_rc3('rc3:b3112.ip227_design_stress:139:35')) if material_route == 'structural_grade' else minimum
    return DesignStressBasis(bound, criteria, governing, room_temperature_strengths)

def stress_basis_assessment(wrapper, inputs, result):
    """Keep numeric availability separate from source/material authorization."""
    from inspect import signature
    if wrapper == 'calculate_ip_design_stress_basis':
        bound = signature(calculate_design_stress_basis).bind(**inputs)
        bound.apply_defaults()
        values = bound.arguments
        if type(result) is not DesignStressBasis:
            raise ValueError('Stress basis assessment requires native DesignStressBasis')
        bolting = values['material_route'] in ('bolting', 'enhanced_bolting')
        explicit = values['r_y'] is not None and values['r_t'] is not None
        complete = result.upper_bound is not None
        convention = 'not_applicable_bolting' if bolting else 'explicit_r_y_r_t' if explicit else 'legacy_omitted_r_y_r_t'
    elif wrapper == 'calculate_room_temperature_strength_basis':
        values = signature(calculate_room_temperature_strength_basis).bind(**inputs).arguments
        complete = True
        convention = 'explicit_r_y_r_t'
    else:
        raise ValueError('Unsupported stress basis assessment operation')
    pending = ['actual_material_strength_temperature_lineage', 'authorized_edition_and_source_applicability', 'independent_engineering_approval']
    if convention == 'legacy_omitted_r_y_r_t':
        pending.insert(0, 'IP227_b8_R_convention_authorized_decision')
    if not complete:
        pending.insert(0, 'applicable_design_stress_strength_or_creep_inputs')
    factors = {name: None if values.get(name) is None else _number(values[name], name, positive=True) for name in ('r_y', 'r_t')}
    return SourceSnapshot(dict(schema='b3112.design-stress-basis-assessment/1', operation=wrapper, numeric_status='calculated' if complete else 'needs_evidence', room_temperature_convention=convention, applied_factors=factors, source_interpretation_status='needs_authorized_review' if convention == 'legacy_omitted_r_y_r_t' else 'not_evaluated', qualified_allowable_status='needs_evidence', pending=tuple(pending), engineering_approval='not_evaluated'))

def design_stress_pending(result):
    if not isinstance(result, Mapping):
        return ()
    assessment = result.get('stress_basis_assessment')
    if isinstance(assessment, Mapping):
        return tuple(assessment['pending'])
    basis = result.get('result')
    if type(basis) is not DesignStressBasis:
        return ()
    pending = ['actual_material_strength_temperature_lineage', 'authorized_edition_and_source_applicability', 'independent_engineering_approval']
    if any((k.startswith('(b)') for k in basis.criteria)) and (not basis.room_temperature_strengths):
        pending.insert(0, 'IP227_b8_R_convention_authorized_decision')
    if basis.upper_bound is None:
        pending.insert(0, 'applicable_design_stress_strength_or_creep_inputs')
    return tuple(pending)

def _design_stress_link_groups(review, material_route, creep):
    bolting = material_route in ('bolting', 'enhanced_bolting')
    groups = {'503512ac004484193be07183' if bolting else '92df7a11449c0be5ff72016b': {'calculated_values': {name: getattr(review, name) for name in ('upper_bound', 'criteria', 'governing_criteria')}}}
    if material_route == 'enhanced_bolting':
        groups[_piping_reference_rc3('rc3:b3112.ip227_design_stress:188:15')] = {'calculated_values': {'criteria': review.criteria}}
    if material_route == 'structural_grade':
        groups[_piping_reference_rc3('rc3:b3112.ip227_design_stress:190:15')] = {'calculated_values': {'upper_bound': review.upper_bound}}
    strength = _piping_reference('b3112.ip227_design_stress:198:15')
    for key, (paragraph, name) in strength.items():
        if paragraph in review.criteria:
            groups[key] = {'calculated_values': {'strength_criteria': {name: review.criteria[paragraph]}}}
    if creep:
        keys = ('feca98fa02200b5010ebed1e', _piping_reference_rc3('rc3:b3112.ip227_design_stress:196:44'), '88dfc3265b27cd7cd97cccfb') if bolting else ('6ca8bca6cd8146524b56184c', '9ede57b2f86c2d8718bc3be1', 'e313b06698f68124eec88d24')
        prefix, first = ('(a)', _piping_reference_rc3('rc3:b3112.ip227_design_stress:197:32')) if bolting else ('(b)', _piping_reference_rc3('rc3:b3112.ip227_design_stress:197:59'))
        for key, index, name in zip(keys, range(first, first + 3), ('average_creep_stress', 'average_rupture_stress', 'minimum_rupture_stress')):
            groups[key] = {'calculated_values': {'creep_criteria': {name: review.criteria[f'{prefix}({index})']}}}
    if review.room_temperature_strengths:
        groups['c732bd80f5ea7b5ed95fa624'] = {'calculated_values': {'strengths': review.room_temperature_strengths}}
    return groups

def validate_design_stress_stored_case(case):
    """Replay the native basis and three related exact-arithmetic wrappers."""
    from inspect import signature
    from .codec import native_codec
    handlers = {'calculate_ip_design_stress_basis': (calculate_design_stress_basis, 'result'), 'calculate_room_temperature_strength_basis': (calculate_room_temperature_strength_basis, 'strengths'), 'deformation_sensitive_stress_options': (deformation_sensitive_stress_options, 'limits'), 'derive_unlisted_temperature_strength': (derive_unlisted_temperature_strength, 'strength')}
    wrapper, payload = (case.get('wrapper'), case.get('result'))
    if wrapper not in handlers:
        if isinstance(payload, Mapping) and isinstance(payload.get('result'), DesignStressBasis):
            raise ValueError('Design stress basis is paired with the wrong operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    handler, field = handlers[wrapper]
    output_keys = {field, 'source_lines', 'rule_evidence'}
    assessed = wrapper in ('calculate_ip_design_stress_basis', 'calculate_room_temperature_strength_basis') and isinstance(payload, Mapping) and ('stress_basis_assessment' in payload)
    if assessed:
        output_keys.add('stress_basis_assessment')
    if wrapper == 'deformation_sensitive_stress_options':
        output_keys.add('y1_external_references')
    if case.get('clause_id') != 'IP-2.2.7' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (set(payload) != output_keys) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored stress basis has invalid operation, input or output roles')
    try:
        bound = signature(handler).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored stress basis does not match the callable') from exc
    bound.apply_defaults()
    expected = handler(*args, **values)
    codec = native_codec()
    if codec.dumps(payload[field]) != codec.dumps(expected):
        raise ValueError('Stored stress basis contradicts its declared inputs')
    if assessed:
        assessment = stress_basis_assessment(wrapper, bound.arguments, expected)
        if codec.dumps(payload['stress_basis_assessment']) != codec.dumps(assessment):
            raise ValueError('Stored stress basis qualification contradicts its inputs/limitations')
    if wrapper == 'deformation_sensitive_stress_options':
        _validate_y1_external_references(payload['y1_external_references'])
    if wrapper == 'calculate_ip_design_stress_basis':
        groups = _design_stress_link_groups(expected, bound.arguments['material_route'], bound.arguments['creep_criteria_apply'])
        pages, start = _piping_reference('b3112.ip227_design_stress:260:23')
    else:
        key, start = _piping_reference('b3112.ip227_design_stress:262:21')[wrapper]
        groups = {key: {'calculated_values': {field: expected}}}
        pages = {_piping_reference_rc3('rc3:b3112.ip227_design_stress:249:75')}
    lines = payload['source_lines']
    if not isinstance(lines, (tuple, list)) or not lines or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] not in pages for line in lines)) or ({line['pdf_page'] for line in lines} != pages) or (start is not None and (not isinstance(lines[0].get('search_text'), str) or not lines[0]['search_text'].startswith(start))):
        raise ValueError('Stored stress basis lacks its applicable source pages and section')
    rows = payload['rule_evidence']
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored stress basis has an incomplete linked rule set')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if type(key) is not str or key not in groups or key in seen:
            raise ValueError('Stored stress basis has the wrong linked requirement identity')
        seen.add(key)
        sources = requirement.get('sources')
        if requirement.get('clause_id') != 'IP-2.2.7' or not isinstance(sources, (tuple, list)) or (not sources) or any((not isinstance(source, Mapping) or type(source.get('pdf_page')) is not int or source['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip227_design_stress:267:123') for source in sources)) or (codec.dumps({k: v for k, v in row.items() if k != 'requirement'}) != codec.dumps(groups[key])):
            raise ValueError('Stored stress-basis links contradict the native calculation')

def _validate_y1_external_references(rows):
    """Preserve the existing unqualified catalog reference, including edition state."""
    if not isinstance(rows, (tuple, list)) or len(rows) != 1 or (not isinstance(rows[0], Mapping)):
        raise ValueError('Stored deformation options lack their Y-1 external reference')
    row = rows[0]
    identity = _piping_reference('b3112.ip227_design_stress:295:15')
    if type(row.get('source_candidate_id')) is not int or row['source_candidate_id'] != 1910 or type(row.get('pdf_page')) is not int or (row['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip227_design_stress:279:74')) or any((row.get(key) != value for key, value in identity.items())):
        raise ValueError('Stored Y-1 reference identity or qualification state changed')
    targets = row.get('targets')
    if not isinstance(targets, (tuple, list)) or len(targets) != 1 or (not isinstance(targets[0], Mapping)):
        raise ValueError('Stored Y-1 reference lacks its catalog target')
    target = targets[0]
    if type(target.get('catalog_row')) is not int or target['catalog_row'] != 19 or type(target.get('pdf_page')) is not int or (target['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip227_design_stress:287:80')) or any((target.get(key) != value for key, value in _piping_reference('b3112.ip227_design_stress:308:62').items())):
        raise ValueError('Stored Y-1 reference target contradicts the native source')
