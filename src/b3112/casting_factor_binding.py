"""Offline replay of consumed casting examinations and original factor tables."""

from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from functools import partial
import hashlib,inspect
from .casting_factor_source_data import DATA_PACKET,DATA_SHA256
from .codec import native_codec
from .ix1b_binding import _canonical


class _Source:
    def __init__(self,data,actual,release):
        self.data=data;self.actual=actual;self.release=release

    def casting_quality_factors(self,*,table_label=None,specification=None):
        return deepcopy([r for r in self.data['factors'] if
            (table_label is None or r['table_label']==table_label) and
            (specification is None or r['specification']==specification.strip().upper())])

    def clause(self,label):
        if label!='IP-2.2.8':raise ValueError('Unexpected casting source clause')
        return deepcopy(self.data['clause'])

    def casting_examination_notes(self):return deepcopy(self.data['notes'])

    def _linked_rule_evidence(self,wrapper,entry,result,inputs):
        if (wrapper,entry)!=('review_supplementary_casting_factors','review_supplementary_casting_factors'):
            raise ValueError('Unexpected casting source rule role')
        value=result['limits'];proof=[]
        for req in self.data['requirements']:
            if req['id']=='1cb4e3455254435ca3cfe097':
                calculated={'limits':{k:deepcopy(value[k]) for k in ('factor','pending_higher_factors')}}
            elif req['id']=='6827b481f2e76bdc982024ac':
                calculated={k:deepcopy(value[k]) for k in ('every_casting_examined','factor','combinations')}
            elif req['id']=='907baf4b545eee16b7667fea':
                calculated={k:deepcopy(value[k]) for k in ('factor','combinations')}
            else:raise ValueError('Unexpected casting source requirement')
            proof.append(dict(requirement=deepcopy(req),calculated_values=calculated))
        return proof

    def review_casting_rt_inventory(self,**inputs):
        
        
        from .casting_rt import validate_stored_case
        actual=self.actual.get('rt_inventory_review')
        validate_stored_case(dict(wrapper='review_supplementary_casting_factors',
            inputs={'rt_inventory':inputs},result={'rt_inventory_review':actual}),self.release)
        return deepcopy(actual)

    def __getattr__(self,name):
        from .snapshot import Snapshot
        if name not in _piping_reference('b3112.casting_factor_binding:52:23'):
            raise AttributeError(name)
        method=getattr(Snapshot,name)
        return method if name=='_review_casting_inventory' else partial(method,self)


def validate_stored_case(case,release):
    wrapper=case.get('wrapper')
    if wrapper not in ('review_supplementary_casting_factors','review_casting_quality_factor'):return
    if case.get('clause_id') not in (None,'IP-2.2.8'):raise ValueError('Casting source requires IP-2.2.8 role')
    if hashlib.sha256(DATA_PACKET.encode()).hexdigest()!=DATA_SHA256:raise ValueError('Casting fixed source packet changed')
    data=native_codec().loads(DATA_PACKET)
    if any(release.get(k)!=v for k,v in data['release'].items()):raise ValueError('Casting source release differs from fixed profile')
    actual=case.get('result')
    if not isinstance(actual,Mapping):raise ValueError('Casting factor requires its native result')
    from .snapshot import Snapshot
    method=getattr(Snapshot,wrapper)
    try:inspect.signature(method).bind(None,*case.get('args',()),**case['inputs'])
    except TypeError as exc:raise ValueError('Casting inputs differ from native call surface') from exc
    supplementary=actual.get('supplementary_review') if wrapper=='review_casting_quality_factor' else actual
    source=_Source(data,supplementary if isinstance(supplementary,Mapping) else {},release)
    expected=getattr(source,wrapper)(*case.get('args',()),**case['inputs'])
    if _canonical(actual)!=_canonical(expected):
        raise ValueError('Stored casting source/examination/factor differs from original inputs and fixed source')
