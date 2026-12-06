"""Replay IX1B source/declared manufacturing gates and their pressure consumer.

Other pressure factor bindings retain their own validators; this module binds
the original yield lookup and checks arithmetic using the consumed factors.
"""

from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from functools import lru_cache
import hashlib,json
from .codec import native_codec


@lru_cache(maxsize=1)
def _source_data():
    from .ix1b_source_data import DATA_PACKET,DATA_SHA256
    if hashlib.sha256(DATA_PACKET.encode()).hexdigest()!=DATA_SHA256:
        raise ValueError('IX1B pinned source packet changed')
    return native_codec().loads(DATA_PACKET)


def _canonical(value):
    def order(node):
        if isinstance(node,list):return [order(v) for v in node]
        if isinstance(node,dict):
            out={k:order(v) for k,v in node.items()}
            if out.get('type')=='mapping':out['items'].sort(key=lambda p:json.dumps(p[0],sort_keys=True))
            return out
        return node
    return json.dumps(order(json.loads(native_codec().dumps(value))),sort_keys=True,separators=(',',':'))


class _YieldSource:
    def _records(self,dataset,**filters):
        data=_source_data()
        rows=data['rule_links'] if dataset=='requirement_rule_links' else data['datasets'][dataset]
        return iter(deepcopy([r for r in rows if all(r.get(k)==v for k,v in filters.items())]))

    def requirements(self,**filters):
        return deepcopy([r for r in _source_data()['candidates'] if all(r.get('id' if k=='candidate_id' else k)==v for k,v in filters.items())])

    def __getattr__(self,name):
        if name not in ('pipeline_yield_strengths','pipeline_strength_rules','pipeline_yield_basis','_linked_rule_evidence'):
            raise AttributeError(name)
        from types import MethodType
        from .snapshot import Snapshot
        return MethodType(getattr(Snapshot,name),self)


def _lookup(inputs):
    if not isinstance(inputs,Mapping):raise ValueError('IX1B lookup requires named inputs')
    try:return _YieldSource().pipeline_yield_basis(**dict(inputs))
    except (TypeError,KeyError,IndexError) as exc:raise ValueError('IX1B lookup does not bind the original source request') from exc


def validate_stored_case(case,release):
    wrapper=case.get('wrapper');values=case.get('inputs');payload=case.get('result');args=case.get('args',())
    direct=wrapper=='pipeline_yield_basis'
    parent=wrapper=='evaluate_pl_pipeline_pressure' and isinstance(values,Mapping) and values.get('ix1b_yield_lookup') is not None
    if not direct and not parent:return
    if not isinstance(values,Mapping) or not isinstance(payload,Mapping) or case.get('provider_bindings'):
        raise ValueError('IX1B source result has the wrong input/result/provider roles')
    profile=_source_data()['release']
    if any(release.get(k)!=profile[k] for k in ('edition','document_sha256')):
        raise ValueError('IX1B source belongs to a different adopted document')
    if direct:
        if args or case.get('clause_id') not in ('IX-4','PL-3.7.1'):
            raise ValueError('IX1B direct lookup has the wrong clause/argument roles')
        if _canonical(payload)!=_canonical(_lookup(values)):
            raise ValueError('IX1B result contradicts original source/manufacturing declarations')
        return
    if case.get('clause_id')!='PL-3.7.1' or not isinstance(args,(tuple,list)):
        raise ValueError('IX1B pressure consumer has the wrong clause/argument roles')
    inputs=dict(values)
    operation=args[0] if args else inputs.pop('operation',None)
    positional=tuple(args[1:]) if args else ()
    if operation not in ('design_pressure','required_nominal_wall') or 'smys' in inputs:
        raise ValueError('IX1B lookup has the wrong pressure operation/scalar role')
    declared=inputs.pop('ix1b_yield_lookup')
    if _canonical(payload.get('source_lines'))!=_canonical(_source_data()['clause']['lines']):
        raise ValueError('IX1B pressure consumer has different original PL source')
    if 'yield_lookup' not in payload:
        
        
        factor=payload.get('design_factor_review')
        if (inputs.get('design_factor_lookup') is not None and isinstance(factor,Mapping)
                and getattr(factor.get('review'),'value',object()) is None and payload.get('review') is None):return
        raise ValueError('IX1B consumer lacks its declared yield lookup')
    expected=_lookup(declared)
    if _canonical(payload['yield_lookup'])!=_canonical(expected):
        raise ValueError('IX1B nested source/gate/basis contradicts original request')
    basis=expected['basis'].value
    if basis is None:
        if payload.get('review') is not None or any(k in payload for k in ('joint_lookup','temperature_derating_basis','performance_review')):
            raise ValueError('Unresolved/prohibited IX1B yield cannot produce pressure or downstream results')
        return
    inputs['smys']=basis
    for selector,node,field in _piping_reference('b3112.ix1b_binding:97:31'):
        selected=inputs.pop(selector,None)
        if selected is None:continue
        value=payload.get(node)
        if not isinstance(value,Mapping) and not hasattr(value,'value'):
            raise ValueError('IX1B pressure consumer lacks a selected factor result')
        if selector=='design_factor_lookup':factor=getattr(value.get('review'),'value',None)
        elif selector=='performance_lookup':factor=value.get('factor')
        else:factor=value.value
        if factor is None:
            if payload.get('review') is not None:raise ValueError('Unresolved consumed factor cannot produce IX1B pressure')
            return
        inputs[field]=factor
    from .pl371_pressure import design_pressure,required_nominal_wall
    try:result=(design_pressure if operation=='design_pressure' else required_nominal_wall)(*positional,**inputs)
    except TypeError as exc:raise ValueError('IX1B pressure inputs do not bind native arithmetic') from exc
    if _canonical(payload.get('review'))!=_canonical(result):
        raise ValueError('IX1B pressure/wall result contradicts its source yield and consumed inputs')


def yield_pending(result):
    if not isinstance(result,Mapping):return ()
    lookup=result.get('yield_lookup',result)
    if not isinstance(lookup,Mapping) or not isinstance(lookup.get('material'),Mapping) or 'basis' not in lookup:return ()
    if lookup['material'].get('table_label')!='IX-1B':return ()
    reasons=['actual_material_strength_and_manufacturing_evidence','independent_engineering_approval']
    note3=lookup.get('spiral_weld_review')
    if '3' in lookup['material'].get('note_labels',()):
        status=getattr(note3.get('finding'),'status',None) if isinstance(note3,Mapping) else None
        if status=='not_met':reasons.insert(0,'IX1B_spiral_manufacturing_prohibited')
        elif status!='met':reasons.insert(0,'IX1B_spiral_condition_unresolved')
    if lookup['material'].get('smys_psi') is None:reasons.append('IX1B_specified_yield_strength_unresolved')
    if getattr(lookup['basis'],'value',None) is None:reasons.append('IX1B_yield_basis_unresolved')
    return tuple(reasons)


def validate_context(wrapper,inputs,unit_basis):
    parent=wrapper=='evaluate_pl_pipeline_pressure' and inputs.get('ix1b_yield_lookup') is not None
    if wrapper!='pipeline_yield_basis' and not parent:return
    if unit_basis.get('stress') not in (None,'psi'):
        raise ValueError('IX1B original yield-strength lookup is in psi')
    if parent and unit_basis.get('pressure') not in (None,'psi','psig'):
        raise ValueError('IX1B source-backed pressure/wall calculation uses psi stress and pressure')
