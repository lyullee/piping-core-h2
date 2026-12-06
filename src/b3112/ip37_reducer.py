"""Concentric and eccentric reducer routes under B31.12-2014 IP-3.7."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from enum import Enum
from collections.abc import Mapping
from .ip35_closure import ClosureEngine, ClosureInput, ClosureReview, Shape, review_closure, _validate_closure_input

class ReducerKind(str, Enum):
    CONCENTRIC = 'concentric'
    ECCENTRIC = 'eccentric'

@owned_record
@dataclass(frozen=True)
class ReducerReview:
    status: str
    clause: str
    sections: tuple[ClosureReview, ...] = ()
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip37_reducer:23:20')

def _reducer_sections(sections):
    """Own and validate a one-shot section iterable exactly once."""
    if sections is None:
        return ()
    if isinstance(sections, (str, bytes, Mapping)):
        raise ValueError('sections must be an iterable of native ClosureInput')
    try:
        sections = tuple(sections)
    except TypeError as error:
        raise ValueError('sections must be an iterable of native ClosureInput') from error
    for section in sections:
        _validate_closure_input(section)
    return sections

def review_reducer(kind: ReducerKind, *, listed_per_ip31: bool, sections: tuple[ClosureInput, ...]=(), engine: ClosureEngine | None=None) -> ReducerReview:
    """See the public API and extraction documentation."""
    kind = coerce_enum(ReducerKind, kind, field='kind')
    if type(listed_per_ip31) is not bool:
        raise ValueError('listed_per_ip31 must be bool')
    if engine is not None and (not callable(getattr(engine, 'pressure_design_thickness', None))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip37_reducer:55:25'))
    sections = _reducer_sections(sections)
    clause = 'IP-3.7.1' if kind is ReducerKind.CONCENTRIC else 'IP-3.7.2'
    if listed_per_ip31:
        return ReducerReview('ip31_listed_route', clause)
    if kind is ReducerKind.ECCENTRIC:
        return ReducerReview('ip382_qualification_path', clause)
    if not sections:
        return ReducerReview('needs_section_design', clause)
    if any((coerce_enum(Shape, section.shape, field='shape') not in (Shape.CONICAL_WITHOUT_KNUCKLE, Shape.TORICONICAL) or not section.covered_by_bpvc_rules for section in sections)):
        return ReducerReview('ip382_qualification_path', clause)
    ids = [section.geometry_id for section in sections]
    if any((type(name) is not str or not name.strip() for name in ids)) or len(set(ids)) != len(ids):
        raise ValueError('Provide distinct nonempty reducer section geometry IDs')
    if any((section.listed_per_ip31 for section in sections)):
        raise ValueError('The IP-3.5 calculation route requires a calculation for each reducer section')
    results = tuple((review_closure(section, engine) for section in sections))
    statuses = {result.status for result in results}
    if not statuses or statuses - {'wall_below', 'external_calculation_required', 'calculated', 'wall_meets'}:
        raise ValueError('Reducer section returned an unexpected calculation state')
    if 'wall_below' in statuses:
        status = 'wall_below'
    elif 'external_calculation_required' in statuses:
        status = 'external_calculation_required'
    elif 'calculated' in statuses:
        status = 'calculated'
    else:
        status = 'wall_meets'
    return ReducerReview(status, clause, results)

def validate_stored_case(case):
    """Replay all local section comparisons against ordered recorded responses."""
    if case.get('wrapper') != 'review_ip_reducer':
        return
    from .codec import native_codec
    from .providers import ProviderRef, validate_stored_binding
    from types import SimpleNamespace
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(payload, Mapping) or (not isinstance(args, (tuple, list))) or (len(args) > 1) or (args and 'kind' in inputs) or set(inputs) - {'kind', 'listed_per_ip31', 'sections', 'engine'}:
        raise ValueError('Stored reducer input/result does not match its Wrapper')
    kind = args[0] if args else inputs.get('kind')
    sections = _reducer_sections(inputs.get('sections', ()))
    provider, bindings, calls = (inputs.get('engine'), case.get('provider_bindings'), [])
    if provider is not None:
        if type(provider) is not ProviderRef or not isinstance(bindings, Mapping) or set(bindings) != {'engine'}:
            raise ValueError('Stored reducer lacks its engine reference/binding')
        validate_stored_binding(bindings['engine'], provider, 'review_ip_reducer')
        descriptor = bindings['engine']['descriptor']
        if any((section.bpvc_edition != descriptor.standard_edition for section in sections)):
            raise ValueError('Stored reducer section edition differs from its descriptor')
        calls = bindings['engine']['calls']
    elif bindings:
        raise ValueError('Stored reducer binding has no provider reference')
    codec, index = (native_codec(), _piping_reference_rc3('rc3:b3112.ip37_reducer:112:35'))

    def recorded(request):
        nonlocal index
        if index >= len(calls) or codec.dumps(request) != codec.dumps(calls[index]['request']):
            raise ValueError('Stored reducer section/order and provider request differ')
        result = calls[index]['result']
        index += 1
        return result
    expected = review_reducer(kind, listed_per_ip31=inputs.get('listed_per_ip31'), sections=sections, engine=SimpleNamespace(pressure_design_thickness=recorded) if provider is not None else None)
    if index != len(calls) or case.get('clause_id') != expected.clause or codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored reducer result contradicts its complete section/provider inventory')
