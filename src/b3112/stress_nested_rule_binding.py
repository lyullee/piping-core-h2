"""Bind native stress-helper proofs to fixed requirements and replayed values."""

from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
import json
from .codec import native_codec
from .stress_rule_binding import _RuleSource
from .stress_nested_rule_source_data import NESTED_RULE_SOURCE_JSON


class NestedRuleSource(_RuleSource):
    def __init__(self):self.data=json.loads(NESTED_RULE_SOURCE_JSON)

    def proof(self,wrapper,handler,result,*,candidate_ids=None):
        from .snapshot import Snapshot
        return Snapshot._linked_rule_evidence(self,wrapper,handler,
            {**result,'source_lines':{'IX-4':[]}}, {},candidate_ids=candidate_ids)




SPECS=_piping_reference('b3112.stress_nested_rule_binding:20:6')


def validate_nested_rule_source(lookup):
    source=NestedRuleSource();codec=native_codec()

    def match(actual,expected,role):
        if codec.dumps(actual)!=codec.dumps(expected):
            raise ValueError('Nested stress proof differs from native requirement/source/values: '+role)

    def check(node,spec,role,*,candidate_ids=None):
        if not isinstance(node,Mapping) or 'rule_evidence' not in node:
            raise ValueError('Nested stress review lacks native rule evidence: '+role)
        wrapper,handler,kind=spec
        if kind=='finding':result={'findings':(node['finding'],)}
        elif kind=='findings':result={'findings':node['findings']}
        elif kind=='limits':result={'limits':node}
        else:result=dict(node)
        match(node['rule_evidence'],source.proof(wrapper,handler,result,candidate_ids=candidate_ids),role)

    def row_proof(node,role):
        row=node.get('source_row');evidence=node.get('evidence')
        if not isinstance(row,Mapping) or not isinstance(evidence,Mapping):return
        if row['table_label']=='IX-1A':
            from .stress_auxiliary_binding import with_material_note_context
            context=with_material_note_context(node)
            notes=list({n['label']:n for n in context['note_evidence']['numbered_notes'] if n['label'] in _piping_reference('b3112.stress_nested_rule_binding:67:106')}.values())
            fields=('nonpressure_only_source_notes','nonpressure_only_evidence','nonpressure_only_rule_evidence')
            if not notes:
                if any(field in node for field in fields):raise ValueError('Unrelated nonpressure stress source/proof')
            else:
                match(node.get('nonpressure_only_source_notes'),notes,role+'.nonpressure_only_source_notes')
                if evidence['row_verified'] is True and (node.get('status')!='stress_material_use_prohibited'
                        or node.get('allowable_stress_psi') is not None):
                    raise ValueError('Source nonpressure-use prohibition cannot be erased or resolved numerically')
                expected=(source.proof('review_ip_allowable_stress','review_ip_allowable_stress',
                    {'limits':{'status':node['status'],'pressure_use_permitted':False if evidence['row_verified'] is True else None}})
                    if any(n['label']=='46' for n in notes) else [])
                if expected:
                    match(node.get('nonpressure_only_rule_evidence'),expected,role+'.nonpressure_only_rule_evidence')
                    match(node.get('nonpressure_only_evidence'),expected[0]['requirement'],role+'.nonpressure_only_evidence')
                elif any(field in node for field in fields[1:]):raise ValueError('Unrequested nonpressure rule proof')
        if row['table_label']=='IX-4':
            fields=('temperature_limit_evidence','temperature_limit_rule_evidence')
            active=node.get('violated_minimum_temperature_limits') or node.get('exceeded_double_bar_limits')
            values={k:node[k] for k in ('status','violated_minimum_temperature_limits','exceeded_double_bar_limits') if k in node}
            expected=source.proof('review_ip_bolting_design_stress','review_ip_bolting_design_stress',{'limits':values}) if active else []
            if expected:
                match(node.get(fields[1]),expected,role+'.'+fields[1])
                match(node.get(fields[0]),expected[0]['requirement'],role+'.'+fields[0])
            elif any(field in node for field in fields):raise ValueError('Unrequested bolting temperature limit proof')

    def walk(node,role='lookup'):
        if isinstance(node,(list,tuple)):
            for item in node:walk(item,role)
            return
        if not isinstance(node,Mapping):return
        row_proof(node,role)
        for key,value in node.items():
            path=role+'.'+str(key)
            if key=='note31_seamless_fitting_review' and isinstance(value,Mapping) and tuple(
                    getattr(f,'field',None) for f in value.get('findings',()))==('seamless_fitting_applicability_resolved',):
                
                
                
                if set(value)!={'findings','source_note'}:
                    raise ValueError('Unrequested rule evidence in native pending fitting applicability')
            elif key in SPECS:check(value,SPECS[key],path)
            elif key=='note29_annealed_substitution':
                check(value['review'],SPECS['note29_joined_material_review'],path+'.review')
            elif key=='high_temperature_heat_treatment_reviews':
                for item in value:check(item,('review_ip_allowable_stress','review_high_temperature_heat_treatment','findings'),path)
            elif key=='graphitization_reviews':
                identifiers=_piping_reference('b3112.stress_nested_rule_binding:114:28')
                for item in value:
                    check(item,('review_ip_allowable_stress','review_graphitization_note','finding'),path,
                        candidate_ids={identifiers[item['source_note']['label']]})
            elif key=='product_temperature_reviews':
                from .ix4_nut_temperature import L7_THRESHOLDS,NOTE9_CONDITIONS
                for grade,item in value.items():
                    row=item['source_limit_row'];ids=set()
                    if row.get('l7_threshold',L7_THRESHOLDS.get(grade)) is not None:ids.add('c4af8fc0a839411cdc8e3ce1')
                    if row.get('note9_condition',NOTE9_CONDITIONS.get(grade)) is not None:ids.add('f4b82f6077bd4aeb82a1003e')
                    expected=source.proof('review_ix4_a194_nut_temperature','review_a194_nut_temperature',
                        {'limits':item['review']},candidate_ids=ids) if ids else []
                    if 'rule_evidence' not in item:raise ValueError('Nut temperature review lacks native proof')
                    match(item['rule_evidence'],expected,path+'.'+grade)
            
            
            if key not in _piping_reference('b3112.stress_nested_rule_binding:130:26'):
                walk(value,path)
    walk(lookup)
