"""Scope of interconnecting piping within packaged equipment under GR-1.4."""

from b3112._reference_data import reference_literal as _piping_reference

from .provenance import owned_record
from dataclasses import dataclass, fields

from .ip34_design_evidence import Finding


@owned_record
@dataclass(frozen=True)
class PackagedEquipmentScope:
    interconnects_pieces_or_stages: bool | None = None
    excluded_by_part_ip_or_pl: bool | None = None
    required_to_conform_to_another_code: bool | None = None
    internal_fired_heater_piping: bool | None = None
    excluded_equipment_or_its_internal_piping_or_connections: bool | None = None


@owned_record
@dataclass(frozen=True)
class PackagedEquipmentReview:
    applicable: bool | None
    excluded_by: tuple[str, ...]
    missing_evidence: tuple[str, ...]


def review_packaged_equipment(scope: PackagedEquipmentScope) -> PackagedEquipmentReview:
    """Evaluate one item against the inclusion and the four documented exclusions."""
    validate_scope(scope)
    values = {field.name: getattr(scope, field.name) for field in fields(scope)}
    exclusions = (
        ("GR-1.4(a)", scope.excluded_by_part_ip_or_pl),
        ("GR-1.4(b)", scope.required_to_conform_to_another_code),
        ("GR-1.4(c)", scope.internal_fired_heater_piping),
        ("GR-1.4(d)", scope.excluded_equipment_or_its_internal_piping_or_connections),
    )
    excluded_by = tuple(clause for clause, value in exclusions if value is True)
    if excluded_by or scope.interconnects_pieces_or_stages is False:
        return PackagedEquipmentReview(False, excluded_by, ())
    missing = tuple(name for name, value in values.items() if value is None)
    return PackagedEquipmentReview(None if missing else True, excluded_by, missing)


def packaged_equipment_findings(scope: PackagedEquipmentScope) -> tuple[Finding, ...]:
    """Report the evidence for each inclusion or exclusion condition."""
    validate_scope(scope)
    field_names = _piping_reference('b3112.gr14_packaged_equipment:47:18')
    findings = []
    for suffix, field in zip(("", "(a)", "(b)", "(c)", "(d)"), field_names, strict=True):
        value = getattr(scope, field)
        if value is None:
            status = "needs_evidence"
        else:
            status = "met" if value else "not_met"
        findings.append(Finding(field, f"GR-1.4{suffix}", status, 18))
    return tuple(findings)


def validate_scope(scope):
    if not isinstance(scope,PackagedEquipmentScope):raise ValueError('scope must be PackagedEquipmentScope')
    if any(getattr(scope,field.name) is not None and type(getattr(scope,field.name)) is not bool for field in fields(scope)):
        raise ValueError('Scope evidence must be bool or None')


def validate_packaged_equipment_stored_result(case, inputs):
    """Recompute native package outputs and verify declared positioned evidence."""
    from collections.abc import Mapping
    import hashlib,json,math,re
    from .provenance import provenance_sha256
    from .source_binding import SourceRef
    from .gr_scope_contract import PROFILES
    p=case['result'];ip=case['wrapper']=='review_ip_construction_packaged_equipment'
    required=_piping_reference('b3112.gr14_packaged_equipment:79:13')
    if ip:required.add('referral_rule_evidence')
    if (case.get('clause_id')!=('IP-9.4' if ip else 'GR-1.4') or set(p)!=required
            or p['requirement_binding_status']!='candidate_links_only'
            or provenance_sha256(p['scope_context'])!=provenance_sha256(case['inputs'].get('scope_context'))):
        raise ValueError('Stored packaged scope roles or authority metadata differ')
    scope=inputs['scope']
    if (provenance_sha256(p['review'])!=provenance_sha256(review_packaged_equipment(scope))
            or provenance_sha256(p['findings'])!=provenance_sha256(packaged_equipment_findings(scope))):
        raise ValueError('Stored packaged scope contradicts its original declarations')
    profile=PROFILES['GR-1.4'][2];referral='32ad32613004bd1c805a1092'
    keys={('clause_spans','GR-1.4'),*(('requirements',key) for key in profile)}
    if ip:keys.update({('clause_spans','IP-9.4'),('requirements',referral)})
    refs=p['source_refs']
    if not isinstance(refs,(tuple,list)) or len(refs)!=len(keys) or any(type(ref) is not SourceRef for ref in refs):
        raise ValueError('Stored packaged scope requires its positioned source inventory')
    byref={(ref.dataset,ref.requested_scope):ref for ref in refs}
    if set(byref)!=keys:raise ValueError('Stored packaged scope source-reference identities differ')

    def source_rows(rows,reference,label,page):
        if not isinstance(rows,(tuple,list)) or not rows:raise ValueError('Stored package source rows are missing')
        occurrences=[];seen=set()
        for row in rows:
            if (not isinstance(row,Mapping) or type(row.get('pdf_page')) is not int or row['pdf_page']!=page
                    or row.get('clause_label')!=label or not isinstance(row.get('search_text'),str) or not row['search_text'].strip()):
                raise ValueError('Stored package source identity or text is invalid')
            words,bbox=row.get('word_ordinals'),row.get('bbox')
            if (not isinstance(words,(tuple,list)) or not words or any(type(word) is not int or word<1 for word in words)
                    or not isinstance(bbox,(tuple,list)) or len(bbox)!=4
                    or any(type(value) not in (int,float) or not math.isfinite(value) for value in bbox)
                    or bbox[0]>bbox[2] or bbox[1]>bbox[3] or (page,tuple(words)) in seen):
                raise ValueError('Stored package source occurrence is invalid')
            seen.add((page,tuple(words)));occurrences.append(dict(pdf_page=page,word_ordinals=tuple(words),bbox=tuple(bbox),printed_label=label))
        encoded=json.dumps([dict(row) for row in rows],ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
        if (reference.source_labels!=(label,) or reference.pdf_pages!=(page,) or dict(reference.aliases)
                or reference.source_rows_sha256!=hashlib.sha256(encoded.encode('utf8')).hexdigest()
                or provenance_sha256(reference.occurrences)!=provenance_sha256(tuple(occurrences))):
            raise ValueError('Stored package source rows differ from their reference')

    lines=p['source_lines']
    if ip:
        if not isinstance(lines,Mapping) or set(lines)!={'GR-1.4','IP-9.4'}:raise ValueError('Stored package referral clause inventory differs')
        source_rows(lines['IP-9.4'],byref[('clause_spans','IP-9.4')],'IP-9.4',124)
        clauses={'GR-1.4':lines['GR-1.4'],'IP-9.4':lines['IP-9.4']};lines=lines['GR-1.4']
    else:clauses={'GR-1.4':lines}
    source_rows(lines,byref[('clause_spans','GR-1.4')],'GR-1.4',18)
    groups={};current='GR-1.4';markers=[]
    for row in lines:
        match=re.match(r'^\(([a-d])\) ',row['search_text'])
        if match:current='GR-1.4('+match[1]+')';markers.append(match[1])
        if type(row.get('is_heading')) is not bool:raise ValueError('Stored package source heading role differs')
        if not row['is_heading']:groups.setdefault(current,[]).append(row)
    if markers!=list('abcd') or provenance_sha256(groups)!=provenance_sha256(p['scope_source_lines']):
        raise ValueError('Stored package exclusion source groups differ')
    proofs=p['rule_evidence']
    if not isinstance(proofs,(tuple,list)) or len(proofs)!=5:raise ValueError('Stored package requirement inventory differs')
    allproofs=list(proofs)
    if ip:
        rows=p['referral_rule_evidence']
        if not isinstance(rows,(tuple,list)) or len(rows)!=1:raise ValueError('Stored package referral proof is missing')
        allproofs.extend(rows)
    byid={row.get('requirement',{}).get('id'):row for row in allproofs if isinstance(row,Mapping)}
    if set(byid)!={*profile,*([referral] if ip else [])}:raise ValueError('Stored package candidate identities differ')
    for identifier,proof in byid.items():
        candidate=proof['requirement'];label='IP-9.4' if identifier==referral else 'GR-1.4';page=124 if identifier==referral else 18
        positions=candidate.get('sources');text=candidate.get('raw_text')
        if candidate.get('clause_id')!=label or not isinstance(text,str) or not text.strip() or not isinstance(positions,(tuple,list)) or not positions:
            raise ValueError('Stored package candidate lacks positioned source')
        allowed={(page,word) for row in clauses[label] for word in row['word_ordinals']};seen=set();selected=[]
        for position in positions:
            words=position.get('word_ordinals') if isinstance(position,Mapping) else None
            if (not isinstance(words,(tuple,list)) or not words or type(position.get('pdf_page')) is not int
                    or any(type(word) is not int or (position['pdf_page'],word) not in allowed or (position['pdf_page'],word) in seen for word in words)
                    or len(set(words))!=len(words)):
                raise ValueError('Stored package candidate words lie outside its clause')
            seen.update((page,word) for word in words);selected.append({**position,'clause_label':label,'search_text':text})
        reference=byref[('requirements',identifier)];source_rows(selected,reference,label,page)
        binding=p['requirement_bindings'].get(identifier)
        if not isinstance(binding,Mapping) or provenance_sha256(binding.get('source_ref'))!=provenance_sha256(reference):
            raise ValueError('Stored package candidate uses the wrong source reference')
        if identifier==referral and (provenance_sha256(proof.get('source_ref'))!=provenance_sha256(reference)
                or provenance_sha256(proof.get('published_link'))!=provenance_sha256(binding['published_link'])):
            raise ValueError('Stored package referral proof differs from its binding')
