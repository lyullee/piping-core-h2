"""Offline original-input/source replay and explicit unqualified cladding findings."""
from collections.abc import Mapping
from copy import deepcopy
import hashlib

from .gr214_fluid_service import MetallicCladdingReview
from .provenance import provenance_sha256 as sha

KEY='cladding_assessment'


def assessment(review,evidence=None):
    if type(review) is not MetallicCladdingReview:
        raise ValueError('Cladding assessment requires its original native review')
    welded=next(f for f in review.findings if f.clause=='GR-2.1.4(c)(4)')
    if evidence is not None:
        if not isinstance(evidence,Mapping):raise ValueError('Cladding duty evidence requires a mapping')
        applies=evidence.get('welded_fabrication')
        met=evidence.get('most_stringent_applicable_fabrication_inspection_and_testing_provisions_met')
        if any(v is not None and type(v) is not bool for v in (applies,met)):
            raise ValueError('Cladding duty declarations require bool or None')
    else:
        
        applies=False if welded.status=='not_applicable' else None
        met={'met':True,'not_met':False}.get(welded.status)
    def condition(applies,value):
        return 'not_applicable' if applies is False else 'needs_evidence' if applies is None or value is None else 'met' if value else 'combined_declaration_not_met'
    duties=dict(welded_fabrication=condition(applies,met),inspection=condition(True,met),testing=condition(True,met))
    states=[f.status for f in review.findings]+list(duties.values())
    status='not_met' if any(s in ('not_met','combined_declaration_not_met') for s in states) else 'needs_evidence' if 'needs_evidence' in states else 'met'
    return dict(schema='b3112.metallic-cladding-assessment/1',status=status,
        calculation_scope='declared_conditions_and_available_exact_values',
        record_authority='not_authenticated',material_compliance='not_evaluated',
        most_stringent_BPvc_IP_comparison='not_authenticated',declared_duties=duties,
        duty_evidence_scope='one_combined_attestation_not_independent_per_duty_results',
        engineering_approval='not_evaluated')


def pending(result):
    if not isinstance(result,Mapping) or type(result.get('review')) is not MetallicCladdingReview:return ()
    a=result.get(KEY)
    if not isinstance(a,Mapping):a=assessment(result['review'])
    native_status='not_met' if any(f.status=='not_met' for f in result['review'].findings) else None
    reasons=['cladding_material_basis_not_authenticated']
    if native_status or a['status']!='met':reasons.append('cladding_conditions:'+(native_status or a['status']))
    if a['most_stringent_BPvc_IP_comparison']!='not_applicable':
        reasons.append('cladding_most_stringent_external_comparison_not_authenticated')
    return tuple(reasons)


class _PinnedSource:
    def __init__(self,data,release):
        self.data=data;self.edition=release['edition'];self.sha256=release['document_sha256']
        self.page_count=272
        self.verified_catalog_sha256=release['catalog_sha256'];self.verified_staging_sha256=release.get('staging_sha256')

    def clause(self,label):
        if label!='GR-2.1.4':raise ValueError('Unsupported cladding source scope')
        return deepcopy(self.data['clause'])

    def rule_api_links(self,clause_id=None):
        return deepcopy([r for r in self.data['api_links'] if clause_id is None or r['clause_id']==clause_id])

    def _records(self,dataset,**filters):
        if dataset!='requirement_rule_links':raise ValueError('Unsupported cladding replay dataset')
        return iter(deepcopy([r for r in self.data['rule_links'] if all(r.get(k)==v for k,v in filters.items())]))

    def requirements(self,**filters):
        return deepcopy([r for r in self.data['candidates'] if all(
            r.get('id' if k=='candidate_id' else k)==v for k,v in filters.items())])

    def _ip_joint_findings(self,findings):
        from .snapshot import Snapshot
        return Snapshot._ip_joint_findings(self,findings)

    def _linked_rule_evidence(self,*args,**kwargs):
        from .snapshot import Snapshot
        return Snapshot._linked_rule_evidence(self,*args,**kwargs)


def validate_stored_case(case,release):
    if case.get('wrapper')!='review_gr_fluid_service_material':return
    result=case.get('result');args=case.get('args',())
    marked=(isinstance(result,Mapping) and (type(result.get('review')) is MetallicCladdingReview or KEY in result
        or any(getattr(f,'clause','').startswith('GR-2.1.4(c)') for f in result.get('findings',()))))
    if args!=('cladding',) and not marked:return
    if args!=('cladding',) or not isinstance(result,Mapping):raise ValueError('Stored cladding invocation differs')
    from .cladding_source_data import DATA_PACKET,DATA_SHA256
    from .codec import native_codec
    from .fluid_service_api import evaluate
    if hashlib.sha256(DATA_PACKET.encode()).hexdigest()!=DATA_SHA256:raise ValueError('Cladding source packet changed')
    data=native_codec().loads(DATA_PACKET)
    if (release['edition'],release['document_sha256'])!=(data['release']['edition'],data['release']['document_sha256']):
        raise ValueError('Cladding source edition/document differs from reviewed profile')
    source=_PinnedSource(data,release)
    expected=evaluate(source,'cladding',dict(case['inputs']))
    
    
    if KEY not in result:expected.pop(KEY)
    if sha(result)!=sha(expected):raise ValueError('Stored cladding result contradicts original inputs or source')
