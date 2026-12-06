"""Explicit adapters for published standalone calls; never import catalog code.

Published direct declarations remain direct declarations. Derived execution
routes are identified separately, without changing the release catalog.
"""
from collections.abc import Mapping
from copy import deepcopy
from inspect import signature
from types import MappingProxyType

from . import ip105_leak_review as leak, ip105_preparation as preparation
from . import ip106_hydrostatic as hydro, ip107_109_leak_tests as pressure
from . import ip1010_alternative as alternative
from .source_binding import SourceBinding,validate_handler_dtos

ADAPTER='evaluate_registered_function'
_DECLARATIONS=(
    (leak,'review_route',('IP-10.5.1',)),
    (preparation,'review_preparation',('IP-10.5.2','IP-10.5.3')),
    (preparation,'review_flanged_joint_exemption',('IP-10.5.2',)),
    (leak,'review_closure_weld_exemption',('IP-10.5.2',)),
    (preparation,'external_pressure_test_minimum',('IP-10.5.2',)),
    (preparation,'review_jacketed_piping',('IP-10.5.2',)),
    (leak,'review_post_test_change',('IP-10.5.2',)),
    (preparation,'review_expansion_joint_test',('IP-10.5.3',)),
    (preparation,'review_excluded_equipment',('IP-10.5.4',)),
    (hydro,'review_test_fluid',('IP-10.6.1',)),
    (hydro,'calculate_hydrostatic_pressure',('IP-10.6.2',)),
    (hydro,'calculate_yield_limited_test_pressure',('IP-10.5.2',)),
    (hydro,'review_joint_vessel_test',('IP-10.6.3',)),
    (pressure,'review_pneumatic_test',('IP-10.7.1','IP-10.7.2','IP-10.7.3','IP-10.7.4','IP-10.7.5')),
    (pressure,'pneumatic_pressures',('IP-10.7.2','IP-10.7.4','IP-10.7.5')),
    (pressure,'review_combined_test',('IP-10.8',)),
    (pressure,'sensitive_pressures',('IP-10.9',)),
    (pressure,'review_sensitive_test',('IP-10.9',)),
    (alternative,'review_weld',('IP-10.10.1',)),
    (alternative,'review_alternative_test',('IP-10.10.1','IP-10.10.2','IP-10.10.3')),
)
DIRECT_HANDLERS=MappingProxyType({(module.__name__,name):(getattr(module,name),clauses)
    for module,name,clauses in _DECLARATIONS})


def registered(row):
    if not isinstance(row,Mapping) or row.get('wrapper') is not None:return False
    key=(row.get('python_module'),row.get('entry_point'))
    if any(not isinstance(item,str) for item in key):return False
    item=DIRECT_HANDLERS.get(key)
    return bool(item and row.get('link_dataset')=='leak_test_api_links'
                and row.get('clause_id') in item[1] and row.get('class_name') is None)


def execution_links(rows):
    """Derive allowed routes while retaining each original published declaration."""
    result=[]
    for row in rows:
        if row.get('wrapper'):result.append(row)
        elif registered(row):
            result.append({**deepcopy(row),'wrapper':ADAPTER,
                'execution_route_kind':'registered_direct_adapter','published_link':deepcopy(row),
                'wrapper_inputs':{key:row[key] for key in ('clause_id','python_module','entry_point')}})
    return result


def support_matrix(source):
    """One owned row per published link, including explicit unsupported diagnostics."""
    source.validate_integrity()
    result=[]
    for index,row in enumerate(source.rule_api_links(),1):
        direct=not row.get('wrapper')
        if direct:
            supported=registered(row)
            wrappers=(ADAPTER,'evaluate_ip_leak_test') if supported else ()
            diagnostic=None if supported else 'UNREGISTERED_DIRECT_FUNCTION'
        else:
            supported=isinstance(row['wrapper'],str) and not row['wrapper'].startswith('_') and callable(getattr(source,row['wrapper'],None))
            wrappers=(row['wrapper'],) if supported else ()
            diagnostic=None if supported else 'MISSING_WRAPPER'
        result.append(dict(published_link_index=index,published_link=deepcopy(row),
            published_kind='direct_function' if direct else 'snapshot_wrapper',
            standalone_callable_supported=registered(row) if direct else None,
            snapshot_wrappers=wrappers,generic_wrapper=ADAPTER if direct and supported else row.get('wrapper') if supported else None,
            generic_defaults={key:row[key] for key in ('clause_id','python_module','entry_point')} if direct and supported else deepcopy(row.get('wrapper_inputs',{})),
            support_status='supported' if supported else 'unsupported',diagnostic=diagnostic,
            engineering_qualification='not_evaluated'))
    source.validate_integrity()
    return result


def prepare_call(*,clause_id,python_module,entry_point,call_args=(),call_inputs=None):
    if any(not isinstance(item,str) or not item for item in (clause_id,python_module,entry_point)):
        raise ValueError('Direct call requires explicit clause/module/entry point')
    item=DIRECT_HANDLERS.get((python_module,entry_point))
    if item is None or clause_id not in item[1]:raise ValueError('Unregistered direct function for requested clause')
    if type(call_args) is not tuple or call_inputs is not None and not isinstance(call_inputs,Mapping):
        raise ValueError('Direct call requires tuple call_args and mapping call_inputs')
    handler=item[0];args=deepcopy(call_args);inputs=deepcopy(dict(call_inputs or {}))
    signature(handler).bind(*args,**inputs)
    validate_handler_dtos(handler,args,inputs)
    return handler,args,inputs


def evaluate(source,*,clause_id,python_module,entry_point,call_args=(),call_inputs=None):
    source.validate_integrity()
    handler,args,inputs=prepare_call(clause_id=clause_id,python_module=python_module,entry_point=entry_point,
                                    call_args=call_args,call_inputs=call_inputs)
    links=[row for row in source.rule_api_links() if registered(row)
           and row['python_module']==python_module and row['entry_point']==entry_point]
    selected=[row for row in links if row['clause_id']==clause_id]
    if not selected:raise ValueError('Registered direct function is absent from the published clause catalog')
    binding=SourceBinding(source,ADAPTER)
    review=handler(*deepcopy(args),**deepcopy(inputs))
    result=binding.calculated(dict(review=review,requested_clause_id=clause_id,python_module=python_module,
        entry_point=entry_point,call_args=args,call_inputs=inputs,rule_links=links,selected_rule_links=selected,
        output_scope='complete_function_result_not_filtered_by_requested_clause',
        engineering_qualification='not_evaluated'))
    
    
    scopes={}
    for row in links:
        scopes.setdefault(row['clause_id'],set()).update((row['pdf_page'],*row.get('additional_pdf_pages',())))
    if entry_point=='review_alternative_test':scopes.update({'IP-10.5.1':None,'IP-10.10':None})
    if entry_point=='review_preparation':scopes.update({'IP-10.5.2':None,'IP-10.5.3':None})
    lines={}
    for clause,pages in scopes.items():
        raw=binding.read(lambda:source.clause(clause)['lines'],stage='source_lookup',dataset='clause_spans',scope=clause)
        if not isinstance(raw,(list,tuple)) or any(not isinstance(row,Mapping) for row in raw):
            binding.fail('INVALID_SOURCE_LINE','Positioned source must be a sequence of mappings',
                         stage='source_validation',dataset='clause_spans',scope=clause)
        rows=[row for row in raw if pages is None or row.get('pdf_page') in pages]
        lines[clause]=binding.lines(rows,dataset='clause_spans',scope=clause,required_labels=(clause,))
    result['source_lines']=lines
    if entry_point=='calculate_hydrostatic_pressure':
        equations=binding.read(lambda:source.equations('24',clause_id='IP-10.6.2',include_regions=True),
            stage='source_lookup',dataset='equation_candidates',scope='IP-10.6.2/24')
        if not equations:binding.fail('MISSING_EQUATION_SOURCE','Equation 24 candidate is missing',
            stage='source_validation',dataset='equation_candidates',scope='IP-10.6.2/24')
        result['source_equation_candidates']=equations
    result['source_refs']=tuple(binding.refs)
    source.validate_integrity()
    return deepcopy(result)
