"""D027 scoped alternatives and offline replay against pinned source rows."""

from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
import hashlib
from .provenance import SourceSnapshot
from .evaluation import Evaluation,CheckResult,boolean_status
from .ip34_design_evidence import Finding

WRAPPERS=_piping_reference('b3112.integrity_binding:9:9')
CP_ALTERNATIVES=_piping_reference('b3112.integrity_binding:11:16')
WALL_ALTERNATIVES=('wall_loss_internal_inspection_and_minimum_wall_used','wall_loss_b31g_suitability_demonstrated')


def integrity_assessment(wrapper,review,*,operation=None):
    if wrapper not in WRAPPERS:raise ValueError('Unsupported integrity scope wrapper')
    findings=(review,) if type(review) is Finding else tuple(review) if isinstance(review,(tuple,list)) else tuple(review.findings)
    if not findings or any(type(f) is not Finding for f in findings):raise ValueError('Integrity assessment requires native findings')
    fields={f.field:f for f in findings}
    if len(fields)!=len(findings):raise ValueError('Duplicate integrity finding identity')
    members=();aggregate=None
    if wrapper=='review_cathodic_protection':
        members=CP_ALTERNATIVES;aggregate='at_least_one_protection_criterion_met'
    elif operation=='conversion_evidence':
        members=WALL_ALTERNATIVES;aggregate='wall_loss_evaluated_by_internal_inspection_or_b31g'
    groups=[]
    if members:
        if any(f not in fields for f in (*members,aggregate)):raise ValueError('Incomplete alternative finding group')
        statuses=tuple(fields[f].status for f in members)
        if not set(statuses)<={'met','not_met','needs_evidence','not_applicable'}:raise ValueError('Unknown integrity alternative status')
        status=('not_applicable' if all(s=='not_applicable' for s in statuses) else 'met' if 'met' in statuses
                else 'needs_evidence' if 'needs_evidence' in statuses else 'not_met')
        if fields[aggregate].status!=status:raise ValueError('Integrity OR aggregate contradicts its alternatives')
        if wrapper=='review_cathodic_protection':
            from .gr53_corrosion import CathodicProtectionReview
            if type(review) is not CathodicProtectionReview or boolean_status(review.adequate_protection)!=status:
                raise ValueError('Cathodic adequacy contradicts its criteria')
        groups.append(dict(mode='any',member_fields=members,aggregate_field=aggregate,status=status))
    advisory_fields={'review_cathodic_protection':{'frequency_risk_factors_considered'},
        'review_internal_corrosion':{'records_used_for_program_changes'}}.get(wrapper,set())
    if operation=='conversion_evidence':advisory_fields={'recommended_coupon_count'}
    advisories=tuple(f for f in findings if f.field in advisory_fields)
    observations=tuple(f for f in findings if f.field in members)
    checks=[CheckResult('declared_integrity_scope',f.field,f.status,'Declared mandatory integrity obligation '+f.clause)
            for f in findings if f.field not in (*members,*advisory_fields)]
    required=set()
    if wrapper=='review_cathodic_protection':
        required=_piping_reference('b3112.integrity_binding:49:17')
    elif operation=='conversion_evidence':
        required=_piping_reference('b3112.integrity_binding:52:17')
    for field in sorted(required-set(fields)):
        checks.append(CheckResult('declared_integrity_scope','required:'+field,'needs_evidence','Required compound integrity finding is absent'))
    evaluation=Evaluation(wrapper+(':'+operation if operation else ''),('declared_integrity_scope',),tuple(checks))
    pending=tuple(c.check_id for c in evaluation.unresolved_checks)
    return SourceSnapshot(dict(schema='b3112.integrity-assessment/1',evaluation=evaluation,
        alternative_groups=tuple(groups),alternative_observations=observations,advisories=advisories,
        pending=(*pending,'actual_material_inspection_analysis_and_source_authority','independent_engineering_approval'),
        engineering_approval='not_evaluated'))


def integrity_pending(result):
    assessment=result.get('integrity_assessment') if isinstance(result,Mapping) else None
    if isinstance(assessment,Mapping):return tuple(assessment['pending'])
    if not isinstance(result,Mapping):return ()
    
    from .gr53_corrosion import CathodicProtectionReview
    from .pl320_321_integrity import ConversionPressureReview,ConversionEvidenceReview
    review=result.get('review');operation=None;wrapper=None
    if type(review) is CathodicProtectionReview:wrapper='review_cathodic_protection'
    elif type(review) is ConversionPressureReview:wrapper='evaluate_pl_integrity_conversion';operation='conversion_pressure'
    elif type(review) is ConversionEvidenceReview:wrapper='evaluate_pl_integrity_conversion';operation='conversion_evidence'
    elif type(review) is Finding and review.clause=='PL-3.21':wrapper='evaluate_pl_integrity_conversion';operation='conversion_qualification_testing'
    elif isinstance(review,(tuple,list)) and review and all(type(f) is Finding and f.clause=='PL-3.20' for f in review):
        wrapper='evaluate_pl_integrity_conversion';operation='defective_weld'
    else:
        findings=result.get('findings')
        if isinstance(findings,(tuple,list)) and findings and all(type(f) is Finding for f in findings):
            if all(f.clause.startswith('GR-5.3.1.3') for f in findings):wrapper='review_internal_corrosion'
            elif all(f.clause.startswith('GR-5.3.2') for f in findings):wrapper='review_corroded_pipe_disposition'
            elif all(f.clause.startswith('GR-5.3.1') for f in findings):wrapper='review_external_corrosion'
            if wrapper:review=findings
    return tuple(integrity_assessment(wrapper,review,operation=operation)['pending']) if wrapper else ()


class _PinnedSource:
    def __init__(self):
        from .integrity_source_data import DATA_PACKET,DATA_SHA256
        from .codec import native_codec
        if hashlib.sha256(DATA_PACKET.encode()).hexdigest()!=DATA_SHA256:raise ValueError('Integrity source data checksum differs')
        self.data=native_codec().loads(DATA_PACKET)
    def clause(self,clause):return {'lines':deepcopy(self.data['lines'][clause])}
    def requirements(self,*,clause_id=None,candidate_id=None):
        return deepcopy(self.data['requirements_by_id'][candidate_id] if candidate_id is not None else self.data['requirements_by_clause'][clause_id])
    def _records(self,dataset,*,clause_id):
        if dataset!='requirement_rule_links':raise ValueError('Unsupported offline integrity dataset')
        return deepcopy(self.data['links'][clause_id])
    def _linked_rule_evidence(self,*args,**kwargs):
        from .snapshot import Snapshot
        return Snapshot._linked_rule_evidence(self,*args,**kwargs)
    def _ip_joint_findings(self,findings):
        from .snapshot import Snapshot
        return Snapshot._ip_joint_findings(self,findings)
    def _positioned_findings_result(self,clause,handler,inputs,*,source_lines=None):
        findings=handler(**inputs);lines=self.clause(clause)['lines'] if source_lines is None else source_lines
        result=dict(findings=findings,source_lines={clause:lines})
        proof=self._linked_rule_evidence(handler.__name__,handler.__name__,result,inputs)
        return dict(result,source_lines=lines,rule_evidence=proof)


def validate_stored_case(case,release=None):
    wrapper=case.get('wrapper')
    if wrapper not in WRAPPERS:return
    from .snapshot import Snapshot
    from .codec import native_codec
    args,inputs,payload=case.get('args',()),case.get('inputs'),case.get('result')
    if (not isinstance(args,(tuple,list)) or not isinstance(inputs,Mapping) or not isinstance(payload,Mapping)
            or case.get('provider_bindings')):raise ValueError('Invalid stored integrity roles')
    source=_PinnedSource()
    if release is not None:
        from .repositories import normalized_release
        actual=normalized_release(release);expected=source.data['release']
        if any(actual[k]!=expected[k] for k in ('edition','document_sha256')):raise ValueError('Unsupported integrity source document/edition')
    operation=args[0] if wrapper=='evaluate_pl_integrity_conversion' and args else None
    clause=('PL-3.20' if operation=='defective_weld' else 'PL-3.21') if wrapper=='evaluate_pl_integrity_conversion' else _piping_reference('b3112.integrity_binding:135:121')[wrapper]
    allowed=(clause,'GR-5.3.1.1','GR-5.3.1.2') if wrapper=='review_external_corrosion' else (clause,)
    if case.get('clause_id') not in allowed:raise ValueError('Stored integrity operation/clause differs')
    try:expected=getattr(Snapshot,wrapper)(source,*args,**inputs)
    except TypeError as exc:raise ValueError('Stored integrity input signature differs') from exc
    
    
    if 'integrity_assessment' not in payload:expected.pop('integrity_assessment',None)
    if native_codec().dumps(payload)!=native_codec().dumps(expected):
        raise ValueError('Stored integrity native result/source/alternative scope contradicts its inputs')
