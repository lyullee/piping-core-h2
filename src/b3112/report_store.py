"""Release-bound execution storage, separate from the generic report archive.

Binding/checksums prove software payload identity, not engineering qualification.
Incoming JSON cannot select executable modules or supply an approval signature.
"""
from collections.abc import Mapping
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from .codec import native_codec

RELEASE_FIELDS={"edition","document_sha256","catalog_sha256","staging_sha256"}
SUPPORTED_EXECUTION_EDITIONS=frozenset({"B31.12-2014"})


class ReportReadError(ValueError):
    def __init__(self, database, project_id, request_key, phase, cause, *, namespace="archive"):
        self.context=dict(database=str(Path(database).resolve()),namespace=namespace,
                          project_id=project_id,request_key=request_key,phase=phase,
                          cause_type=type(cause).__name__)
        super().__init__(f"Report read failed for {namespace}/{project_id}/{request_key}: {phase} "
                         f"({type(cause).__name__}) in {self.context['database']}: {cause}")


def valid_key(value, name):
    if not isinstance(value,str) or not value.strip():raise ValueError(f"{name} must be a nonempty string")


def validate_release(expected):
    if not isinstance(expected,Mapping) or not {"edition","document_sha256","catalog_sha256"}<=expected.keys():
        raise ValueError("An execution store requires an explicit edition, document and catalog identity")
    if set(expected)-RELEASE_FIELDS:raise ValueError("Unknown expected release identity fields")
    valid_key(expected["edition"],"edition")
    if expected["edition"] not in SUPPORTED_EXECUTION_EDITIONS:
        raise ValueError("Execution storage does not support this code edition")
    for key in ("document_sha256","catalog_sha256","staging_sha256"):
        if key not in expected or key=="staging_sha256" and expected[key] is None:continue
        if not isinstance(expected[key],str) or re.fullmatch('[0-9a-f]{64}',expected[key]) is None:
            raise ValueError(f"A release-bound execution requires a SHA-256 for {key}")
    return dict(expected)


def validate_binding(report, project_id, request_key, expected_release=None, *, namespace=None):
    valid_key(project_id,"project_id");valid_key(request_key,"request_key")
    if not isinstance(report,Mapping):raise ValueError("A stored report requires a mapping payload")
    for key,value in (("project_id",project_id),("request_key",request_key)):
        if key in report and report[key]!=value:raise ValueError(f"Report {key} conflicts with its storage key")
    if namespace is not None:
        valid_key(namespace,"namespace")
        if report.get("namespace")!=namespace:raise ValueError("Report namespace conflicts with its execution store")
    if expected_release is not None:
        if not isinstance(expected_release,Mapping) or set(expected_release)-RELEASE_FIELDS:
            raise ValueError("Expected release must contain only declared release identity fields")
        for key,value in expected_release.items():
            if key not in report or report[key]!=value:raise ValueError(f"Report {key} conflicts with the expected release")


def prepare_execution(report, *, project_id, request_key, expected_release, namespace="execution", codec=None):
    from .api import ExecutionReport,report_json,_request_selector
    expected=validate_release(expected_release)
    if not isinstance(report,ExecutionReport):raise ValueError("Use a confirmed ExecutionReport for execution storage")
    validate_binding(report,project_id,request_key,expected,namespace=namespace)
    if report.get("execution_schema")!=1 or type(report.get("execution_schema")) is not int:
        raise ValueError("Unsupported execution schema")
    if report.get("execution_state")!="completed" or report.get("engineering_approval")!="not_evaluated":
        raise ValueError("Execution storage records completed software calls without engineering approval")
    if 'execution_identity' in report:
        from .execution_identity import validate_identity
        validate_identity(report['execution_identity'])
    if report.get("project_id")!=project_id or report.get("request_key")!=request_key:
        raise ValueError("Execution report must declare its project and request key")
    order=report.get("case_order");results=report.get("results")
    if (not isinstance(order,list) or any(not isinstance(x,str) or not x.strip() for x in order)
            or len(set(order))!=len(order) or not isinstance(results,Mapping) or set(order)!=set(results)):
        raise ValueError("Execution case order and result inventory disagree")
    required={"clause_id","wrapper","catalog_links","args","arg_sources","inputs",
              "catalog_defaults","input_sources","result"}
    for case_id in order:
        case=results[case_id]
        if not isinstance(case,Mapping) or not required<=case.keys():raise ValueError(f"Incomplete case envelope: {case_id}")
        from .execution_admission import validate_stored_route,validate_weld_envelope_case
        validate_stored_route(case,{name:report.get(name) for name in RELEASE_FIELDS})
        validate_weld_envelope_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
        from .dependency_trace import validate_case_trace
        validate_case_trace(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id=project_id)
        from .ix1b_binding import validate_stored_case as validate_ix1b_stored_case
        validate_ix1b_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
        from .as_direct_binding import validate_stored_case as validate_as_direct_stored_case
        validate_as_direct_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
        valid_key(case['wrapper'],"wrapper")
        if not isinstance(case['args'],tuple) or any(not isinstance(case[k],Mapping) for k in
                ('arg_sources','inputs','catalog_defaults','input_sources')):
            raise ValueError(f"Invalid typed input/source envelope: {case_id}")
        from .pl262_longitudinal import validate_component_display_binding,validate_pressure_stored_case
        validate_component_display_binding(case,results)
        validate_pressure_stored_case(case)
        from .pl_load_binding import validate_stored_case as validate_pl_load_stored_case
        validate_pl_load_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .pl267_cyclic_stress import validate_cyclic_stored_case
        validate_cyclic_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
        clause,table=case['clause_id'],case.get('table_label')
        selector,value=_request_selector(case_id,case['wrapper'],clause,table)
        valid_key(value,selector)
        links=case['catalog_links']
        if not isinstance(links,list) or not links or any(not isinstance(link,Mapping)
                or link.get(selector)!=value or link.get('wrapper')!=case['wrapper'] for link in links):
            raise ValueError(f"Case has no matching catalog provenance: {case_id}")
        from .providers import ProviderRef,validate_stored_binding,WRAPPER_PROVIDER_SLOTS
        slot=WRAPPER_PROVIDER_SLOTS.get(case['wrapper'],'engine')
        provider=case['inputs'].get(slot)
        bindings=case.get('provider_bindings')
        if isinstance(provider,ProviderRef):
            if not isinstance(bindings,Mapping) or set(bindings)!={slot}:
                raise ValueError(f'Case has no matching provider audit: {case_id}')
            validate_stored_binding(bindings[slot],provider,case['wrapper'])
        elif bindings:
            raise ValueError(f'Case has provider metadata without a provider reference: {case_id}')
        from .casting_rt import validate_stored_case as validate_casting_rt_stored_case
        validate_casting_rt_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
        from .casting_factor_binding import validate_stored_case as validate_casting_factor_stored_case
        validate_casting_factor_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
        from .leak_sources import validate_stored_case
        validate_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
        from .case186_validation import validate_stored_case as validate_case186_stored_case
        validate_case186_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .gr_scope_contract import validate_stored_case as validate_scope_stored_case
        validate_scope_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .charpy_evidence import validate_stored_case as validate_charpy_stored_case
        validate_charpy_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .material_runtime import validate_stored_case as validate_material_stored_case
        validate_material_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .cladding_binding import validate_stored_case as validate_cladding_stored_case
        validate_cladding_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
        from .performance_binding import validate_stored_case as validate_performance_stored_case
        validate_performance_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .facility_binding import validate_stored_case as validate_facility_stored_case
        validate_facility_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .shutdown_binding import validate_stored_case as validate_shutdown_stored_case
        validate_shutdown_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .preheat_binding import validate_stored_case as validate_preheat_stored_case
        validate_preheat_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .ip32_external_pressure import validate_stored_case as validate_external_pressure_stored_case
        validate_external_pressure_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .providers import validate_stored_closure_flange_case
        validate_stored_closure_flange_case(case)
        from .ip36_blank import validate_stored_case as validate_blank_stored_case
        validate_blank_stored_case(case)
        from .ip37_reducer import validate_stored_case as validate_reducer_stored_case
        validate_reducer_stored_case(case)
        from .ip32_straight_pipe import validate_stored_case as validate_straight_allowance_stored_case
        validate_straight_allowance_stored_case(case)
        from .ip33_elbow import validate_elbow_stored_case
        validate_elbow_stored_case(case)
        from .ip33_pipe_bend import validate_bend_stored_case
        validate_bend_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .ip33_miter import validate_miter_stored_case
        validate_miter_stored_case(case)
        from .ip34_branch_route import validate_branch_route_stored_case
        validate_branch_route_stored_case(case)
        from .ip34_design_evidence import validate_branch_evidence_stored_case
        validate_branch_evidence_stored_case(case)
        from .ip34_extruded_outlet import validate_extruded_stored_case
        validate_extruded_stored_case(case)
        from .ip34_multiple_openings import validate_multiple_openings_stored_case
        validate_multiple_openings_stored_case(case)
        from .ip34_welded_branch import validate_welded_branch_stored_case
        validate_welded_branch_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .ip35_openings import validate_closure_opening_stored_case
        validate_closure_opening_stored_case(case, release={name:report.get(name) for name in RELEASE_FIELDS}, project_id=project_id)
        from .ip227_design_stress import validate_design_stress_stored_case
        validate_design_stress_stored_case(case)
        from .ip38_qualification import validate_stored_case as validate_qualification_stored_case
        validate_qualification_stored_case(case)
        from .ip38_expansion_joint import validate_stored_case as validate_expansion_joint_stored_case
        validate_expansion_joint_stored_case(case)
        from .ip4_components import validate_stored_case as validate_component_stored_case
        validate_component_stored_case(case)
        from .ip52_welded_joint import validate_stored_case as validate_welded_service_stored_case
        validate_welded_service_stored_case(case)
        from .ip53_selection import validate_stored_case as validate_flange_selection_stored_case
        validate_flange_selection_stored_case(case)
        from .ip53_flange_joint import validate_stored_case as validate_flange_joint_stored_case
        validate_flange_joint_stored_case(case)
        from .ip54_58_joints import validate_stored_case as validate_service_joint_stored_case
        validate_service_joint_stored_case(case)
        from .ip61_flexibility_screen import validate_stored_case as validate_flexibility_stored_case
        validate_flexibility_stored_case(case,project_id=project_id,release=expected)
        from .ip61_thermal import validate_stored_case as validate_thermal_stored_case
        validate_thermal_stored_case(case)
        from .ip61_displacement import validate_stored_case as validate_displacement_stored_case
        validate_displacement_stored_case(case,project_id=project_id,release=expected)
        from .ip61_joint_quality import validate_stored_case as validate_examination_stored_case
        validate_examination_stored_case(case,project_id=project_id,release=expected)
        from .ip61_reactions import validate_stored_case as validate_reaction_stored_case
        validate_reaction_stored_case(case,project_id=project_id,release=expected)
        from .ip62_supports import validate_stored_case as validate_support_stored_case
        validate_support_stored_case(case)
        from .ip62_material_threads import validate_stored_case as validate_support_material_stored_case
        validate_support_material_stored_case(case)
        from .ip62_fixtures import validate_stored_case as validate_attachment_stored_case
        validate_attachment_stored_case(case)
        from .ip7_systems import validate_stored_case as validate_ip7_stored_case
        validate_ip7_stored_case(case)
        from .ip8_component_review import validate_stored_case as validate_component_stored_case
        validate_component_stored_case(case)
        from .ip96_hardness import validate_stored_case as validate_hardness_stored_case
        validate_hardness_stored_case(case)
        from .ip912_forming import validate_stored_case as validate_forming_stored_case
        validate_forming_stored_case(case)
        from .ip913_assembly import validate_stored_case as validate_assembly_stored_case
        validate_assembly_stored_case(case)
        from .ip914_16_installation import validate_stored_case as validate_installation_stored_case
        validate_installation_stored_case(case)
        from .ip1042_extent import validate_stored_case as validate_extent_stored_case
        validate_extent_stored_case(case)
        from .ip1043_acceptance import validate_stored_case as validate_production_hardness_stored_case
        validate_production_hardness_stored_case(case)
        from .ip10456_ultrasonic import validate_stored_case as validate_ut_stored_case
        validate_ut_stored_case(case)
        from .ip105_leak_review import validate_stored_case as validate_leak_route_stored_case
        validate_leak_route_stored_case(case)
        from .ip105_preparation import validate_stored_case as validate_preparation_stored_case
        validate_preparation_stored_case(case)
        from .ip105_preparation import validate_stored_jacket_case
        validate_stored_jacket_case(case)
        from .ip105_preparation import validate_stored_expansion_case
        validate_stored_expansion_case(case)
        from .ip106_hydrostatic import validate_stored_case as validate_hydrostatic_stored_case
        validate_hydrostatic_stored_case(case)
        from .ip106_hydrostatic import validate_stored_yield_case
        validate_stored_yield_case(case)
        from .ip107_109_leak_tests import validate_stored_case as validate_pressure_test_stored_case
        validate_pressure_test_stored_case(case)
        from .ip1010_alternative import validate_stored_case as validate_alternative_test_stored_case
        validate_alternative_test_stored_case(case)
        from .ip1011_material_testing import validate_stored_case as validate_material_test_stored_case
        validate_material_test_stored_case(case)
        from .ip1012_records import validate_stored_case as validate_test_record_stored_case
        validate_test_record_stored_case(case)
        from .ip1_scope import validate_stored_case as validate_industrial_scope_stored_case
        validate_industrial_scope_stored_case(case)
        from .ip21_design_conditions import validate_designer_stored_case
        validate_designer_stored_case(case)
        from .ip2210_sustained_stress import validate_sustained_stored_case
        validate_sustained_stored_case(case)
        from .ip2211_occasional_stress import validate_occasional_stored_case
        validate_occasional_stored_case(case)
        from .ip226_stress_limits import validate_limits_stored_case
        validate_limits_stored_case(case)
        from .ip229_joint_quality import validate_joint_stored_case
        validate_joint_stored_case(case)
        from .ip22_component_ratings import validate_component_stored_case
        validate_component_stored_case(case)
        from .joining_sources import validate_stored_case as validate_joining_stored_case
        validate_joining_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS},project_id)
        from .integrity_binding import validate_stored_case as validate_integrity_stored_case
        validate_integrity_stored_case(case,{name:report.get(name) for name in RELEASE_FIELDS})
    codec=native_codec() if codec is None else codec
    payload=report_json(report,codec=codec)
    return dict(namespace=namespace,project_id=project_id,request_key=request_key,
                release=json.dumps(expected,sort_keys=True,separators=(',',':')),payload=payload,
                payload_sha256=hashlib.sha256(payload.encode('utf8')).hexdigest())


def write_execution(db, prepared):
    db.execute("""CREATE TABLE IF NOT EXISTS bound_execution_report (
        namespace TEXT NOT NULL,project_id TEXT NOT NULL,request_key TEXT NOT NULL,
        release TEXT NOT NULL,payload TEXT NOT NULL,payload_sha256 TEXT NOT NULL,
        PRIMARY KEY(namespace,project_id,request_key)
    )""")
    values=tuple(prepared[k] for k in ('namespace','project_id','request_key','release','payload','payload_sha256'))
    inserted=db.execute("INSERT INTO bound_execution_report VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING",values).rowcount
    if inserted:return True
    row=db.execute("SELECT release,payload,payload_sha256 FROM bound_execution_report WHERE namespace=? AND project_id=? AND request_key=?",values[:3]).fetchone()
    if tuple(row)!=values[3:]:raise ValueError("Execution key already records a different release or payload")
    return False


def record_execution_report(database, report, *, project_id, request_key, expected_release, namespace="execution", codec=None):
    prepared=prepare_execution(report,project_id=project_id,request_key=request_key,
                               expected_release=expected_release,namespace=namespace,codec=codec)
    with closing(sqlite3.connect(database)) as db,db:return write_execution(db,prepared)


def load_execution_report(database, *, project_id, request_key, expected_release, namespace="execution", codec=None):
    from .api import ExecutionReport
    expected=validate_release(expected_release)
    for key,value in (('project_id',project_id),('request_key',request_key),('namespace',namespace)):valid_key(value,key)
    path=Path(database).resolve()
    if not path.exists():return None
    phase='database'
    try:
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bound_execution_report'").fetchone() is None:return None
            row=db.execute("SELECT release,payload,payload_sha256 FROM bound_execution_report WHERE namespace=? AND project_id=? AND request_key=?",(namespace,project_id,request_key)).fetchone()
        if row is None:return None
        phase='checksum'
        if hashlib.sha256(row[1].encode('utf8')).hexdigest()!=row[2]:raise ValueError("Stored execution payload checksum differs")
        phase='release_binding'
        if json.loads(row[0])!=expected:raise ValueError("Stored execution release differs from the expected release")
        phase='decode'
        codec=native_codec() if codec is None else codec
        decoded=codec.loads(row[1])
        if not isinstance(decoded,Mapping):raise ValueError("Execution payload requires a mapping")
        report=ExecutionReport(decoded)
        phase='schema_binding'
        prepare_execution(report,project_id=project_id,request_key=request_key,
                          expected_release=expected,namespace=namespace,codec=codec)
        return report
    except (ValueError,TypeError,AttributeError,sqlite3.Error,UnicodeError) as exc:
        raise ReportReadError(path,project_id,request_key,phase,exc,namespace=namespace) from exc


def list_execution_report_keys(database, *, project_id, namespace="execution"):
    valid_key(project_id,'project_id');valid_key(namespace,'namespace')
    path=Path(database).resolve()
    if not path.exists():return []
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bound_execution_report'").fetchone() is None:return []
        return [row[0] for row in db.execute("SELECT request_key FROM bound_execution_report WHERE namespace=? AND project_id=? ORDER BY request_key",(namespace,project_id))]
