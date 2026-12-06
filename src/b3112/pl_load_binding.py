"""PL-2.6 native load provenance; declarations do not approve a structure.

The native signed upper bound, both biaxial fibers, exact squared utilization
and component display remain unchanged. This mapping contract checks the
declared frame, simultaneous combination and unit/source assignment around
those calculations. It never rotates a load or invents a concurrent case.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from fractions import Fraction as F
from inspect import signature
import re
from .provenance import SourceSnapshot, provenance_sha256
from .codec import native_codec
from .evaluation import Evaluation, CheckResult, boolean_status
from .evidence_store import Evidence
from .repositories import normalized_release as _normalized_release
VERSION = 'b3112.pl-load-basis/1'
RESULT = 'b3112.pl-load-assessment/1'
SIGN = 'PL-2.6-native-signed/1'
PENDING = ('actual_load_sources_and_simultaneity_authority', 'compression_stability_and_other_design_checks', 'independent_engineering_approval')

def normalized_release(value):
    value = _normalized_release(value)
    return {k: value[k] for k in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

def handlers():
    from . import pl262_longitudinal as p
    return dict(axial_restraint=p.review_axial_restraint, nominal_hoop=p.nominal_hoop_stress, pressure=p.pressure_stress, thermal=p.restrained_thermal_stress, thermal_cases=p.review_restrained_thermal_stress_cases, straight_bending=p.straight_bending_stress, component_bending=p.component_bending_stress, component_bending_review=p.review_component_bending, external_axial=p.external_axial_stress, restrained=p.review_restrained_stress, unrestrained=p.review_unrestrained_stress, restrained_biaxial=p.review_restrained_biaxial, biaxial_load_cases=p.review_biaxial_load_cases, local_circumferential=p.review_local_circumferential_stress)

def _same(a, b):
    return native_codec().dumps(a) == native_codec().dumps(b)

def _text(v, n):
    if type(v) is not str or not v.strip() or v != v.strip():
        raise ValueError(n + ' requires canonical native text')
    return v

def _ids(v, n):
    if not isinstance(v, (tuple, list)):
        raise ValueError(n + ' requires an explicit sequence')
    result = tuple((_text(x, n) for x in v))
    if len(set(result)) != len(result):
        raise ValueError('Duplicate ' + n)
    return result

def parameters(operation, inputs, args=()):
    if type(operation) is not str:
        raise ValueError('Load operation requires native text')
    if operation in handlers():
        bound = signature(handlers()[operation]).bind(*args, **inputs)
    elif operation == 'longitudinal_load_case':
        from .snapshot import Snapshot
        target = getattr(Snapshot, '_review_pl_longitudinal_load_case', Snapshot.review_pl_longitudinal_load_case)
        bound = signature(target).bind(None, *args, **inputs)
    else:
        raise ValueError('Unsupported PL load basis operation')
    bound.apply_defaults()
    return {k: v for k, v in bound.arguments.items() if k != 'self'}

def pl_load_basis(context, *, operation, inputs, args=(), component_id, load_case_id, combination_id, coordinate_frame_id, event_ids=(), expected_case_ids=(), inventory_complete=None, records=(), subcase_inventory=None):
    """Capture the original typed inputs; Quantity records never coerce them."""
    return _basis(dict(schema=VERSION, context=context, operation=operation, request_sha256=provenance_sha256(parameters(operation, inputs, args)), component_id=component_id, load_case_id=load_case_id, combination_id=combination_id, coordinate_frame_id=coordinate_frame_id, event_ids=event_ids, expected_case_ids=expected_case_ids, inventory_complete=inventory_complete, records=records, subcase_inventory=subcase_inventory, engineering_approval='not_evaluated'))

def _basis(value):
    from .application import EvalContext
    keys = _piping_reference('b3112.pl_load_binding:79:9')
    if not isinstance(value, Mapping) or set(value) != keys or type(value['schema']) is not str or (value['schema'] != VERSION) or (type(value['engineering_approval']) is not str) or (value['engineering_approval'] != 'not_evaluated'):
        raise ValueError('Invalid PL load basis version/keys/approval')
    ctx = value['context']
    if type(ctx) is not EvalContext:
        raise ValueError('PL load basis requires EvalContext')
    for name in _piping_reference('b3112.pl_load_binding:86:16'):
        _text(value[name], name)
    if value['component_id'] != ctx.target_id:
        raise ValueError('Load component differs from context target')
    if value['operation'] not in (*handlers(), 'longitudinal_load_case'):
        raise ValueError('Unsupported load operation')
    if type(value['request_sha256']) is not str or re.fullmatch('[0-9a-f]{64}', value['request_sha256']) is None:
        raise ValueError('Load request requires typed SHA-256')
    events = _ids(value['event_ids'], 'load event ID')
    cases = _ids(value['expected_case_ids'], 'expected load case ID')
    if cases and value['load_case_id'] not in cases:
        raise ValueError('Load case outside expected inventory')
    complete = value['inventory_complete']
    if complete is not None and type(complete) is not bool:
        raise ValueError('Inventory complete requires bool or None')
    if complete is True and (not cases):
        raise ValueError('Complete load inventory cannot be empty')
    sub = value['subcase_inventory']
    if sub is not None:
        if value['operation'] != 'biaxial_load_cases' or not isinstance(sub, Mapping) or set(sub) != {'expected_case_ids', 'complete'}:
            raise ValueError('Unused/invalid biaxial subcase inventory')
        expected = _ids(sub['expected_case_ids'], 'expected biaxial case ID')
        if sub['complete'] is not None and type(sub['complete']) is not bool:
            raise ValueError('Biaxial completeness requires bool or None')
        if sub['complete'] is True and (not expected):
            raise ValueError('Complete biaxial inventory cannot be empty')
        sub = dict(expected_case_ids=expected, complete=sub['complete'])
    if not isinstance(value['records'], (tuple, list)):
        raise ValueError('Load records require an explicit sequence')
    seen = set()
    for record in value['records']:
        if type(record) is not Evidence or record.kind not in ('pl_load_frame', 'pl_load_combination', 'pl_load_value'):
            raise ValueError('Unsupported PL load evidence')
        if record.evidence_id in seen or record.evidence_id not in ctx.evidence_ids:
            raise ValueError('Duplicate/undeclared load evidence ID')
        seen.add(record.evidence_id)
        common = dict(project_id=ctx.project_id, snapshot_id=ctx.snapshot_id, target_id=ctx.target_id, component_id=value['component_id'], load_case_id=value['load_case_id'])
        for name, expected in common.items():
            if _text(record.payload.get(name), name) != expected:
                raise ValueError('Load evidence differs in ' + name)
        if normalized_release(record.payload.get('source_release')) != dict(ctx.release):
            raise ValueError('Load evidence release differs')
        _text(record.payload.get('record_revision'), 'record revision')
        for ref in record.external_refs:
            if set(ref) != {'uri', 'sha256', 'revision'} or type(ref.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', ref['sha256']) is None:
                raise ValueError('Load reference requires URI/SHA256/revision')
            _text(ref['uri'], 'source URI')
            _text(ref['revision'], 'source revision')
        for ref in record.source_refs:
            from .source_binding import SourceRef
            source = SourceRef(**dict(ref))
            if normalized_release(source.release) != dict(ctx.release):
                raise ValueError('Load positioned source release differs')
    return SourceSnapshot({**value, 'event_ids': events, 'expected_case_ids': cases, 'records': tuple(value['records']), 'subcase_inventory': sub})
_stress = _piping_reference('b3112.pl_load_binding:131:8')
_scalar = _piping_reference('b3112.pl_load_binding:134:8')
_length = ('nominal_od', 'nominal_wall', 'outside_diameter', 'wall_thickness')
_moment = _piping_reference('b3112.pl_load_binding:136:8')
_temperature = _piping_reference('b3112.pl_load_binding:137:13')
_groups = _piping_reference('b3112.pl_load_binding:139:8')
_load_names = {'internal_gauge_pressure', 'hoop_stress', 'pressure', 'hoop', 'thermal', 'external_axial', 'bending', 'bending_magnitude', 'construction_residual_stress', 'pressure_hoop', 'through_wall_bending', 'restrained_thermal_stress', 'local_through_wall_bending', 'axial_force', *_moment, *_temperature}

def quantity_roles(values, payload=None):
    """Enumerate only the checked native input schema, with explicit paths."""
    result = {}

    def collect(mapping, prefix=()):
        for name, value in mapping.items():
            if value is None:
                continue
            path = (*prefix, name)
            if name in _stress:
                dimension = 'stress'
            elif name in _scalar:
                dimension = 'dimensionless'
            elif name in _length:
                dimension = 'length'
            elif name in _moment:
                dimension = 'moment'
            elif name in _temperature:
                dimension = 'temperature'
            elif name == 'axial_force':
                dimension = 'force'
            elif name == 'pipe_metal_area':
                dimension = 'area'
            elif name == 'section_modulus':
                dimension = 'section_modulus'
            elif name == 'expansion_coefficient':
                dimension = 'thermal_expansion'
            elif name == 'internal_gauge_pressure':
                dimension = 'pressure'
            elif name in _groups:
                if not isinstance(value, Mapping):
                    raise ValueError('Native load input group requires a mapping')
                collect(value, path)
                continue
            elif name == 'load_cases':
                from .pl262_longitudinal import BiaxialLoadCase
                if not isinstance(value, Mapping):
                    raise ValueError('Biaxial cases require a mapping')
                for case_id, case in value.items():
                    _text(case_id, 'biaxial case ID')
                    if type(case) is not BiaxialLoadCase:
                        raise ValueError('Biaxial case must retain its native DTO')
                    collect({f.name: getattr(case, f.name) for f in fields(case)}, (*path, case_id))
                continue
            else:
                continue
            result[path] = (value, dimension, name, name in _load_names)
    collect(values)
    derived = payload.get('temperature_derating_basis') if isinstance(payload, Mapping) else None
    if derived is not None:
        result['derived', 'temperature_derating_factor'] = (derived.value, 'dimensionless', 'temperature_derating_factor', False)
    return result

def _unit_frame(ctx):
    from .boundary import UNITS
    units = ctx.unit_basis
    for dim in ('stress', 'pressure', 'length', 'force', 'moment', 'temperature'):
        if units.get(dim) not in UNITS[dim]:
            raise ValueError('PL load context requires explicit ' + dim + ' units')
    allowed = dict(SI=dict(stress=('Pa', 'kPa', 'MPa'), pressure=('Pa', 'kPa', 'MPa'), length=('mm', 'm'), force=('N', 'kN')), US=dict(stress=('psi', 'ksi'), pressure=('psi', 'ksi'), length=('in', 'ft'), force=('lbf', 'kip')))
    if any((units[d] not in choices for d, choices in allowed[ctx.unit_system].items())):
        raise ValueError('Load dimensional frame conflicts with declared unit system')
    if units['temperature'] not in ('C', 'F'):
        raise ValueError('Native PL thermal inputs require a C or F frame')
    L = UNITS['length'][units['length']]
    force = UNITS['force'][units['force']]
    if UNITS['stress'][units['stress']] != force / L ** 2 or UNITS['pressure'][units['pressure']] != force / L ** 2 or UNITS['moment'][units['moment']] != force * L:
        raise ValueError('PL native force/length/stress/moment frame is inconsistent')

def _quantity(q, ctx, dimension, role):
    from .boundary import Quantity
    if type(q) is not Quantity:
        raise ValueError('Load values require an exact Quantity')
    units = ctx.unit_basis
    unit = {'dimensionless': _piping_reference_rc3('rc3:b3112.pl_load_binding:198:26'), 'area': units['length'] + '^2', 'section_modulus': units['length'] + '^3', 'thermal_expansion': '1/' + units['temperature']}.get(dimension, units.get(dimension))
    if role in ('design_temperature_f', 'design_temperature_c'):
        unit = role[-1].upper()
    return q.to_core(unit=unit, dimension=dimension, role=role, basis='gauge' if dimension == 'pressure' else None)

def _numeric(result, target):
    value = result.get('review')
    if hasattr(value, 'evaluate_upper_bound'):
        return value.evaluate_upper_bound(target).status
    if hasattr(value, 'meets_maximum'):
        return boolean_status(value.meets_maximum)
    if hasattr(value, 'finding'):
        return 'met' if type(getattr(value, 'restrained', None)) is bool else value.finding.status
    if result.get('status') == 'not_met':
        return 'not_met'
    if result.get('status') in ('met', 'not_applicable'):
        return result['status']
    if 'status' in result:
        return 'needs_evidence'
    return 'met' if value is not None else 'needs_evidence'

def _projection(result):
    return {k: v for k, v in result.items() if k not in _piping_reference('b3112.pl_load_binding:219:54')}

def replay_longitudinal(values, source_snapshot, release):
    """See the public API and extraction documentation."""
    from .snapshot import Snapshot
    release = normalized_release(release)
    from .pl371_pressure import temperature_derating_basis
    from .pl267_cyclic_stress import review_cyclic_stress, review_local_fatigue, cyclic_calculation_basis

    class ArithmeticReplay:
        _add_pl_independent_stress_reviews = Snapshot._add_pl_independent_stress_reviews

        def clause(self, clause):
            return {'lines': []}

        def pl371_design_factors(self, label):
            if label != 'PL-3.7.1-3' or not source_snapshot.get('temperature_derating_rows'):
                raise ValueError('Missing captured temperature factor source rows')
            return source_snapshot['temperature_derating_rows']

        def pipeline_temperature_derating_basis(self, temperature_f=None, *, temperature_c=None):
            return temperature_derating_basis(self, temperature_f, temperature_c=temperature_c)

        def evaluate_pl_stress(self, operation, /, *args, **inputs):
            if operation in handlers():
                return {'review': handlers()[operation](*args, **inputs), 'source_lines': {}}
            if operation == 'local_fatigue':
                return {'review': review_local_fatigue(*args, **inputs), 'source_lines': {}}
            if operation == 'cyclic':
                review = review_cyclic_stress(*args, **inputs)
                bound = signature(review_cyclic_stress).bind(*args, **inputs)
                bound.apply_defaults()
                params = dict(bound.arguments)
                spectrum = params.pop('spectrum')
                return dict(review=review, source_lines={}, source_equation_candidates=[], cyclic_calculation_basis=cyclic_calculation_basis(review, spectrum, params, release, route='PL'))
            raise ValueError('Unsupported high-level arithmetic replay operation')
    return Snapshot._review_pl_longitudinal_load_case(ArithmeticReplay(), **values)

def bind_result(operation, values, result, basis, *, release):
    """Assess declared provenance around an unchanged native result."""
    target = 'unidentified_load_case' if basis is None else _basis(basis)['load_case_id']
    checks = [CheckResult(target, 'numeric_scope', _numeric(result, target), 'Native local calculation scope only')]

    def check(name, value, detail):
        checks.append(CheckResult(target, name, boolean_status(value), detail))
    if basis is None:
        check('load_identity', None, 'Load/frame/combination/source contract not supplied')
    else:
        basis = _basis(basis)
        ctx = basis['context']
        _unit_frame(ctx)
        if operation != basis['operation'] or provenance_sha256(values) != basis['request_sha256']:
            raise ValueError('Load basis differs from actual native operation/typed inputs')
        if normalized_release(release) != dict(ctx.release):
            raise ValueError('Load basis differs from executing source release')
        if operation in handlers():
            expected = handlers()[operation](**values)
            if not _same(result.get('review'), expected):
                raise ValueError('Load assessment review differs from its native calculation')
        elif operation == 'longitudinal_load_case':
            source_snapshot = result.get('load_source_snapshot', {})
            replay = replay_longitudinal(values, source_snapshot, release)
            if not _same(_projection(replay), _projection(result)):
                raise ValueError('High-level load result differs from native arithmetic/captured factor rows')
        check('governing_inventory', basis['inventory_complete'], 'Expected governing load-case inventory remains declared')
        roles = quantity_roles(values, result)
        assigned = {}
        frame = False
        combinations = {}
        combo_ids = set()
        events_by_value = []
        combo_paths = tuple((('load_cases', case) for case in values['load_cases'])) if operation == 'biaxial_load_cases' else ((),)
        if operation == 'biaxial_load_cases':
            sub = basis['subcase_inventory']
            if sub is None:
                check('biaxial_inventory', None, 'Explicit expected biaxial subcase inventory missing')
            else:
                actual = set(values['load_cases'])
                expected = set(sub['expected_case_ids'])
                if actual - expected:
                    raise ValueError('Biaxial calculation contains an unexpected subcase')
                check('biaxial_inventory', sub['complete'], 'Biaxial governing inventory authority remains separate')
                for missing in sub['expected_case_ids']:
                    if missing not in actual:
                        check('biaxial_missing:' + missing, None, 'Expected biaxial subcase not calculated')
        common = _piping_reference('b3112.pl_load_binding:286:15')
        for record in basis['records']:
            row = record.payload
            check('source:' + record.evidence_id, True if record.external_refs else None, 'Actual source authority remains separate')
            if record.kind == 'pl_load_frame':
                if frame or set(row) - common != {'coordinate_frame_id', 'axes', 'sign_profile'}:
                    raise ValueError('Duplicate/invalid load frame record')
                frame = True
                if row['coordinate_frame_id'] != basis['coordinate_frame_id'] or row['sign_profile'] != SIGN:
                    raise ValueError('Unsupported load frame/sign convention')
                axes = row['axes']
                if not isinstance(axes, Mapping) or set(axes) != {'axial', 'in_plane_moment', 'out_of_plane_moment', 'torsional_moment'}:
                    raise ValueError('Load frame requires all native axis roles')
                for axis in axes.values():
                    _text(axis, 'axis ID')
                if len({axes[k] for k in ('axial', 'in_plane_moment', 'out_of_plane_moment')}) != 3 or axes['torsional_moment'] != axes['axial']:
                    raise ValueError('Native bending axes must differ and torsion must use the axial axis')
            elif record.kind == 'pl_load_combination':
                if set(row) - common != {'combination_id', 'event_ids', 'simultaneous', 'case_path'}:
                    raise ValueError('Invalid concurrent combination record')
                path = row['case_path']
                if type(path) is not tuple or path not in combo_paths or path in combinations:
                    raise ValueError('Duplicate/unknown concurrent subcase path')
                combo_id = _text(row['combination_id'], 'concurrent combination ID')
                if combo_id in combo_ids:
                    raise ValueError('Distinct load cases require distinct concurrent combination identities')
                combo_ids.add(combo_id)
                events = _ids(row['event_ids'], 'combination event ID')
                if set(events) - set(basis['event_ids']):
                    raise ValueError('Combination contains an undeclared event')
                if not path and (combo_id != basis['combination_id'] or events != basis['event_ids']):
                    raise ValueError('Load combination differs from declared event inventory')
                combinations[path] = events
                suffix = ':' + repr(path) if path else ''
                check('simultaneous' + suffix, row['simultaneous'], 'Actual simultaneous-load evidence remains external')
                check('event_inventory' + suffix, True if events else None, 'Empty event inventory cannot prove a concurrent combination')
            else:
                if set(row) - common != {'path', 'quantity', 'event_id'}:
                    raise ValueError('Invalid load quantity record')
                path = row['path']
                if type(path) is not tuple or path not in roles or path in assigned:
                    raise ValueError('Unknown/duplicate/unused load quantity path')
                value, dimension, role, is_load = roles[path]
                if _quantity(row['quantity'], ctx, dimension, role) != F(value):
                    raise ValueError('Load source quantity differs from actual native input at ' + str(path))
                event = row['event_id']
                if event is not None and _text(event, 'load event ID') not in basis['event_ids']:
                    raise ValueError('Source quantity belongs to an undeclared load event')
                if is_load:
                    check('event:' + record.evidence_id, True if event is not None else None, 'Load value requires its concurrent event identity')
                if is_load and event is not None:
                    events_by_value.append((path[:_piping_reference_rc3('rc3:b3112.pl_load_binding:319:79')] if operation == 'biaxial_load_cases' and path[_piping_reference_rc3('rc3:b3112.pl_load_binding:319:126')] == 'load_cases' else (), event))
                assigned[path] = record.evidence_id
        if not frame:
            check('frame_record', None, 'Coordinate frame/axes/sign record missing')
        for path in combo_paths:
            if path not in combinations:
                check('combination_record' + (':' + repr(path) if path else ''), None, 'Simultaneous combination record missing')
        for path, event in events_by_value:
            if path in combinations and event not in combinations[path]:
                raise ValueError('Load value belongs to another subcase concurrent event')
        for path in roles:
            if path not in assigned:
                check('quantity:' + repr(path), None, 'Actual native value lacks unit-aware source evidence')
    for name in PENDING:
        check(name, None, 'External engineering obligation; software arithmetic is not structural approval')
    assessment = SourceSnapshot(dict(schema=RESULT, operation=operation, parameters=values, basis=basis, numeric_snapshot=_projection(result), source_snapshot=result.get('load_source_snapshot', {}), evaluation=Evaluation('PL-2.6 declared load scope', (target,), tuple(checks)), pending=tuple((c.check_id for c in checks if c.status == 'needs_evidence')), engineering_approval='not_evaluated'))
    return {**result, 'load_assessment': assessment}

def request_binding(wrapper, inputs, args=(), *, project_id=None, source_release=None, context=None, resolved=False):
    if wrapper != 'evaluate_pl_stress':
        return
    basis = inputs.get('load_basis')
    if basis is None:
        return
    from .api import _map_refs
    refs = []
    _map_refs(basis, lambda ref, path: refs.append(ref), rebuild=False)
    if refs and (not resolved):
        ctx = basis.get('context') if isinstance(basis, Mapping) else None
    else:
        if refs:
            raise ValueError('Unresolved load basis reference')
        ctx = _basis(basis)['context']
    from .application import EvalContext
    if type(ctx) is not EvalContext:
        raise ValueError('Load basis requires EvalContext')
    if project_id is not None and ctx.project_id != project_id:
        raise ValueError('Load basis project differs')
    if source_release is not None and dict(ctx.release) != normalized_release(source_release):
        raise ValueError('Load source release differs')
    if context is not None and (not _same(ctx, context)):
        raise ValueError('Load basis differs from actual caller context')

def validate_stored_case(case, release, project_id=None):
    if case.get('wrapper') != 'evaluate_pl_stress':
        return
    inputs = dict(case.get('inputs', {}))
    args = tuple(case.get('args', ()))
    operation = args[0] if args else inputs.pop('operation', None)
    args = args[1:] if args else ()
    basis = inputs.pop('load_basis', None)
    payload = case.get('result', {})
    if operation not in handlers():
        if basis is not None:
            raise ValueError('Unsupported stored load basis operation')
        return
    legacy = basis is None and 'load_assessment' not in payload
    request_binding('evaluate_pl_stress', {'load_basis': basis}, project_id=project_id, source_release=release, resolved=True)
    values = parameters(operation, inputs, args)
    expected = handlers()[operation](*args, **inputs)
    if not _same(expected, payload.get('review')):
        raise ValueError('Stored load calculation differs from native inputs')
    if legacy:
        return
    regenerated = bind_result(operation, values, {k: v for k, v in payload.items() if k != 'load_assessment'}, basis, release=release)
    if not _same(regenerated['load_assessment'], payload.get('load_assessment')):
        raise ValueError('Stored load assessment contradicts the actual native inputs/results/evidence')

def evaluate_load_coverage(expected_case_ids, assessments, *, project_id, release):
    cases = _ids(expected_case_ids, 'expected load case ID')
    _text(project_id, 'project ID')
    if not isinstance(assessments, (tuple, list)):
        raise ValueError('Load assessments require an explicit sequence')
    checks = []
    seen = set()
    component = None
    for a in assessments:
        if not isinstance(a, Mapping) or a.get('schema') != RESULT or a.get('engineering_approval') != 'not_evaluated':
            raise ValueError('Invalid load assessment')
        basis = _basis(a['basis'])
        ctx = basis['context']
        case = basis['load_case_id']
        if ctx.project_id != project_id or dict(ctx.release) != normalized_release(release):
            raise ValueError('Mixed project/release load coverage')
        if component is None:
            component = basis['component_id']
        if component != basis['component_id']:
            raise ValueError('Governing comparison requires one component identity')
        if case not in cases or case in seen or basis['expected_case_ids'] != cases:
            raise ValueError('Duplicate/extra/inconsistent governing load inventory')
        seen.add(case)
        result = bind_result(a['operation'], a['parameters'], {**a['numeric_snapshot'], 'load_source_snapshot': a['source_snapshot']}, basis, release=release)['load_assessment']
        if not _same(result, a):
            raise ValueError('Load coverage assessment differs from captured declarations')
        checks.append(CheckResult(case, 'load_scope', a['evaluation'].status, 'Local numeric/provenance scope; compression stability and engineering approval remain separate'))
    return Evaluation('PL-2.6 governing load scope', cases, tuple(checks))

def load_pending(result):
    a = result.get('load_assessment') if isinstance(result, Mapping) else None
    return tuple(a['pending']) if isinstance(a, Mapping) else ()

def validate_archive(report, project_id, release=None, *, typed=True):
    """Validate identified load contracts in a declared archive, without
    upgrading it to a confirmed execution or authenticating external evidence.
    """
    from .report_store import RELEASE_FIELDS
    release = {k: report.get(k) for k in RELEASE_FIELDS} if release is None else release
    active = set()

    def visit(value):
        tracked = isinstance(value, (Mapping, tuple, list)) or is_dataclass(value)
        if not tracked:
            return
        identifier = id(value)
        if identifier in active:
            raise ValueError('Cyclic archive cannot declare a load contract')
        active.add(identifier)
        try:
            inspect_value(value)
        finally:
            active.remove(identifier)

    def inspect_value(value):
        if isinstance(value, Mapping):
            a = value.get('load_assessment')
            basis = a.get('basis') if isinstance(a, Mapping) else None
            marker = a.get('schema', '') if isinstance(a, Mapping) else ''
            basis_marker = basis.get('schema', '') if isinstance(basis, Mapping) else ''
            identified = type(marker) is str and marker.startswith('b3112.pl-load-') or (type(basis_marker) is str and basis_marker.startswith('b3112.pl-load-'))
            if isinstance(a, Mapping) and basis is not None and identified:
                if not typed:
                    raise ValueError('Identified load source archives require an explicit typed codec')
                basis = _basis(a['basis'])
                if basis['context'].project_id != project_id:
                    raise ValueError('Archived load belongs to another project')
                regenerated = bind_result(a['operation'], a['parameters'], {k: v for k, v in value.items() if k != 'load_assessment'}, basis, release=release)
                if not _same(a, regenerated['load_assessment']):
                    raise ValueError('Archived load assessment contradicts its captured result/evidence')
            for key, item in value.items():
                if key != 'load_assessment':
                    visit(item)
        elif isinstance(value, (tuple, list)):
            for item in value:
                visit(item)
        elif is_dataclass(value):
            for f in fields(value):
                visit(getattr(value, f.name))
    visit(report)

def bind_collection(result, expected_case_ids, *, release):
    """Preserve numeric ranking while reporting incomplete declared load scope."""
    actual = result['cases']
    cases = tuple(actual) if expected_case_ids is None else _ids(expected_case_ids, 'expected load case ID')
    if set(actual) - set(cases):
        raise ValueError('Load result is outside the expected governing inventory')
    checks = []
    project = None
    component = None
    for case, value in actual.items():
        a = value.get('load_assessment')
        basis = a.get('basis') if isinstance(a, Mapping) else None
        if basis is not None:
            basis = _basis(basis)
            ctx = basis['context']
            if basis['load_case_id'] != case or basis['expected_case_ids'] != cases:
                raise ValueError('Load result and basis case inventories differ')
            if dict(ctx.release) != normalized_release(release):
                raise ValueError('Mixed source release in load cases')
            if project is None:
                project = ctx.project_id
                component = ctx.target_id
            if project != ctx.project_id or component != ctx.target_id:
                raise ValueError('Mixed project/component load-case ranking')
        status = a['evaluation'].status if isinstance(a, Mapping) else 'not_met' if value.get('status') == 'not_met' else 'needs_evidence'
        checks.append(CheckResult(case, 'declared_load_scope', status, 'Native numeric ranking is conditional on declared load/source scope'))
        if expected_case_ids is None:
            checks.append(CheckResult(case, 'expected_inventory', 'needs_evidence', 'Explicit expected governing inventory not supplied'))
    return {**result, 'load_scope': Evaluation('PL-2.6 governing load scope', cases, tuple(checks))}
