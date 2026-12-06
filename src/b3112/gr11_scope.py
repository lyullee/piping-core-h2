"""Edition-level hydrogen service scope and interface routing under GR-1.1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class GeneralScopeReview:
    applicable: bool | None
    required_parts: tuple[str, ...]
    findings: tuple[Finding, ...]

def _validate_scope_tokens(*values):
    if any((value is not None and type(value) is not str for value in values)):
        raise ValueError('Scope selectors require native string tokens or None')

def review_general_scope(*, system=None, service=None, item=None, interface_governing_part=None):
    """See the public API and extraction documentation."""
    _validate_scope_tokens(system, service, item, interface_governing_part)
    if system not in (None, 'industrial_piping', 'pipeline', 'ip_pl_interface'):
        raise ValueError('Unknown piping system type')
    if service not in (None, 'gaseous_hydrogen', 'liquid_hydrogen', 'other'):
        raise ValueError('Unknown service type')
    if item not in _piping_reference('b3112.gr11_scope:33:19'):
        raise ValueError('Unknown scope item')
    if interface_governing_part not in (None, 'IP', 'PL'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr11_scope:38:25'))
    if interface_governing_part is not None and system != 'ip_pl_interface':
        raise ValueError('interface_governing_part requires ip_pl_interface')
    if item == 'interface_joint' and system not in (None, 'ip_pl_interface'):
        raise ValueError('An interface joint requires ip_pl_interface')
    if system == 'ip_pl_interface' and item not in (None, 'interface_joint'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr11_scope:44:25'))
    status = {True: 'met', False: 'not_applicable', None: 'needs_evidence'}
    boundary = None if item is None else item not in ('equipment_or_pressure_vessel', 'support_structure')
    service_ok = None
    if service == 'other':
        service_ok = False
    elif service == 'gaseous_hydrogen':
        service_ok = True
    elif service == 'liquid_hydrogen' and system is not None:
        service_ok = system == 'industrial_piping'
    part = {'industrial_piping': 'IP', 'pipeline': 'PL', 'ip_pl_interface': interface_governing_part}.get(system)
    findings = (Finding('hydrogen_service_in_scope', 'GR-1.1', status[service_ok], _piping_reference_rc3('rc3:b3112.gr11_scope:57:75')), Finding('item_within_piping_boundary', 'GR-1.1', status[boundary], _piping_reference_rc3('rc3:b3112.gr11_scope:58:75')), Finding('single_design_part_established', 'GR-1.1', status[True if part else None], _piping_reference_rc3('rc3:b3112.gr11_scope:59:92')))
    applicable = False if False in (boundary, service_ok) else True if boundary is True and service_ok is True and part else None
    return GeneralScopeReview(applicable, ('GR', part) if applicable is True else (), findings)

def validate_general_scope_stored_result(case, inputs):
    """Bind the three native fields and positioned source rows to their inputs."""
    from collections.abc import Mapping
    import hashlib, json, math
    from .provenance import provenance_sha256
    from .source_binding import SourceRef
    from .gr_scope_contract import PROFILES
    result = case['result']
    required = _piping_reference('b3112.gr11_scope:74:15')
    if case.get('clause_id') != 'GR-1.1' or set(result) != required or result['requirement_binding_status'] != 'candidate_links_only' or (provenance_sha256(result['scope_context']) != provenance_sha256(case['inputs'].get('scope_context'))):
        raise ValueError('Stored general scope has invalid result roles or authority metadata')
    expected = review_general_scope(**inputs)
    if provenance_sha256(result['review']) != provenance_sha256(expected):
        raise ValueError('Stored general scope contradicts its declared inputs')
    profile = PROFILES['GR-1.1'][2]
    refs = result['source_refs']
    if not isinstance(refs, (tuple, list)) or len(refs) != 3 or any((type(ref) is not SourceRef for ref in refs)):
        raise ValueError('Stored general scope lacks its three positioned source references')
    byref = {(ref.dataset, ref.requested_scope): ref for ref in refs}
    keys = {('clause_spans', 'GR-1.1'), *(('requirements', key) for key in profile)}
    if set(byref) != keys or len(byref) != len(refs):
        raise ValueError('Stored general scope source-reference inventory differs')

    def source_rows(rows, reference):
        if not isinstance(rows, (tuple, list)) or not rows:
            raise ValueError('Stored general scope requires nonempty positioned source rows')
        occurrences = []
        seen = set()
        for row in rows:
            if not isinstance(row, Mapping) or type(row.get('pdf_page')) is not int or row['pdf_page'] != _piping_reference_rc3('rc3:b3112.gr11_scope:97:104') or (row.get('clause_label') != 'GR-1.1') or (not isinstance(row.get('search_text'), str)) or (not row['search_text'].strip()):
                raise ValueError('Stored general scope source identity or text is invalid')
            words, bbox = (row.get('word_ordinals'), row.get('bbox'))
            if not isinstance(words, (tuple, list)) or not words or any((type(word) is not int or word < 1 for word in words)) or (not isinstance(bbox, (tuple, list))) or (len(bbox) != 4) or any((type(value) not in (int, float) or not math.isfinite(value) for value in bbox)) or (bbox[0] > bbox[2]) or (bbox[1] > bbox[3]):
                raise ValueError('Stored general scope source occurrence is invalid')
            key = (_piping_reference_rc3('rc3:b3112.gr11_scope:107:17'), tuple(words))
            if key in seen:
                raise ValueError('Stored general scope source occurrence is duplicated')
            seen.add(key)
            occurrences.append(dict(pdf_page=17, word_ordinals=tuple(words), bbox=tuple(bbox), printed_label='GR-1.1'))
        payload = json.dumps([dict(row) for row in rows], ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
        if reference.source_labels != ('GR-1.1',) or reference.pdf_pages != (_piping_reference_rc3('rc3:b3112.gr11_scope:112:74'),) or dict(reference.aliases) or (reference.source_rows_sha256 != hashlib.sha256(payload.encode('utf8')).hexdigest()) or (provenance_sha256(reference.occurrences) != provenance_sha256(tuple(occurrences))):
            raise ValueError('Stored general scope rows differ from their source reference')
    lines = result['source_lines']
    source_rows(lines, byref['clause_spans', 'GR-1.1'])
    allowed = {(_piping_reference_rc3('rc3:b3112.gr11_scope:118:14'), word) for row in lines for word in row['word_ordinals']}
    proofs = result['rule_evidence']
    bindings = result['requirement_bindings']
    if not isinstance(proofs, (tuple, list)) or len(proofs) != 2 or (not isinstance(bindings, Mapping)):
        raise ValueError('Stored general scope has an invalid requirement inventory')
    candidates = {row.get('requirement', {}).get('id'): row.get('requirement') for row in proofs if isinstance(row, Mapping)}
    if set(candidates) != set(profile):
        raise ValueError('Stored general scope has the wrong requirement identities')
    for identifier, candidate in candidates.items():
        positions = candidate.get('sources')
        text = candidate.get('raw_text')
        if candidate.get('clause_id') != 'GR-1.1' or not isinstance(text, str) or (not text.strip()) or (not isinstance(positions, (tuple, list))) or (not positions):
            raise ValueError('Stored general scope requirement lacks its positioned source')
        selected = []
        seen = set()
        for position in positions:
            words = position.get('word_ordinals') if isinstance(position, Mapping) else None
            if not isinstance(words, (tuple, list)) or not words or type(position.get('pdf_page')) is not int or any((type(word) is not int or (position['pdf_page'], word) not in allowed or (position['pdf_page'], word) in seen for word in words)) or (len(set(words)) != len(words)):
                raise ValueError(_piping_reference_rc3('rc3:b3112.gr11_scope:136:33'))
            seen.update(((_piping_reference_rc3('rc3:b3112.gr11_scope:137:25'), word) for word in words))
            selected.append({**position, 'clause_label': 'GR-1.1', 'search_text': text})
        reference = byref['requirements', identifier]
        source_rows(selected, reference)
        if identifier not in bindings or provenance_sha256(bindings[identifier].get('source_ref')) != provenance_sha256(reference):
            raise ValueError('Stored general scope requirement uses the wrong source reference')
