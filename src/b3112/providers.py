"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import re
from types import MappingProxyType
from uuid import uuid4
from .provenance import SourceSnapshot
from .ip32_coefficient import TemperatureUnit
CONTRACT_METHODS = _piping_reference('b3112.providers:22:17')
WRAPPER_CONTRACTS = _piping_reference('b3112.providers:28:18')
WRAPPER_PROVIDER_SLOTS = {name: 'properties' if contract == 'thermal_properties' else 'engine' for name, contract in WRAPPER_CONTRACTS.items()}

def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{name} must be nonempty text')

def _literal(value, name):
    if type(value) is not str:
        raise ValueError(f'{name} requires native text')
    _text(value, name)

def _hash(value, name):
    if type(value) is not str or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise ValueError(f'{name} must be a lowercase SHA-256')

def _reference_units(value):
    if not isinstance(value, Mapping) or not value:
        raise ValueError('Provider reference requires an explicit unit mapping')
    for name, unit in value.items():
        _text(name, 'unit dimension')
        _text(unit, 'unit')
    return SourceSnapshot(value)

def _units(value, contract):
    value = _reference_units(value)
    required = {'stress', 'temperature', 'strain'} if contract == 'thermal_properties' else {'pressure', 'stress', 'length'}
    if not required <= value.keys():
        raise ValueError(f'{contract} unit basis requires {sorted(required)}')
    if contract == 'thermal_properties':
        if value['temperature'] not in ('C', 'F') or value['strain'] not in ('dimensionless', _piping_reference_rc3('rc3:b3112.providers:55:92')):
            raise ValueError(_piping_reference_rc3('rc3:b3112.providers:56:29'))
    elif value['pressure'] != value['stress']:
        raise ValueError(_piping_reference_rc3('rc3:b3112.providers:58:25'))
    return value

@dataclass(frozen=True)
class PropertyRequest:
    material: str
    temperature: Decimal
    unit: TemperatureUnit

    def __post_init__(self):
        _literal(self.material, 'material')
        unit = coerce_enum(TemperatureUnit, self.unit, field='unit')
        object.__setattr__(self, 'unit', unit)
        if not isinstance(self.temperature, Decimal) or not self.temperature.is_finite():
            raise ValueError('Property temperature requires a finite Decimal')
        if self.temperature < (Decimal(_piping_reference_rc3('rc3:b3112.providers:73:39')) if unit is TemperatureUnit.CELSIUS else Decimal(_piping_reference_rc3('rc3:b3112.providers:73:98'))):
            raise ValueError(_piping_reference_rc3('rc3:b3112.providers:74:29'))

@dataclass(frozen=True)
class ProviderDescriptor:
    provider_id: str
    contract: str
    implementation_version: str
    standard_edition: str
    unit_basis: Mapping
    configuration_sha256: str
    idempotency_mode: str = 'none'
    response_protocol: str = 'native/1'

    def __post_init__(self):
        for name in ('provider_id', 'implementation_version', 'standard_edition'):
            _literal(getattr(self, name), name)
        if type(self.contract) is not str or self.contract not in CONTRACT_METHODS:
            raise ValueError('Unsupported engine contract')
        _hash(self.configuration_sha256, 'configuration_sha256')
        if type(self.idempotency_mode) is not str or self.idempotency_mode not in ('none', 'keyed'):
            raise ValueError('Unknown provider idempotency mode')
        if type(self.response_protocol) is not str or self.response_protocol not in ('native/1', 'bound/1'):
            raise ValueError('Unknown provider response protocol')
        object.__setattr__(self, 'unit_basis', _units(self.unit_basis, self.contract))
        if self.response_protocol == 'bound/1':
            from .provider_messages import validate_unit_profile
            validate_unit_profile(self.unit_basis, self.contract)

    @property
    def sha256(self):
        from .codec import native_codec
        return hashlib.sha256(native_codec().dumps(self).encode('utf8')).hexdigest()

@dataclass(frozen=True)
class ProviderRef:
    provider_id: str
    descriptor_sha256: str
    unit_basis: Mapping

    def __post_init__(self):
        _literal(self.provider_id, 'provider_id')
        _hash(self.descriptor_sha256, 'descriptor_sha256')
        object.__setattr__(self, 'unit_basis', _reference_units(self.unit_basis))

class ProviderRegistry:

    def __init__(self):
        self._bindings = {}
        self._frozen = False

    def register(self, descriptor, backend):
        if self._frozen:
            raise ValueError('This run owns a frozen provider registry')
        if type(descriptor) is not ProviderDescriptor:
            raise ValueError('Register an explicit ProviderDescriptor')
        if descriptor.provider_id in self._bindings:
            raise ValueError('Provider ID is already bound; use a new ID/version')
        method = CONTRACT_METHODS[descriptor.contract] + ('_response' if descriptor.response_protocol == 'bound/1' else '')
        if not callable(getattr(backend, method, None)):
            raise ValueError('Backend does not implement the declared engine method')
        if descriptor.idempotency_mode == 'keyed' and (not callable(getattr(backend, method + '_idempotent', None))):
            raise ValueError('Keyed provider must implement the explicit _idempotent method')
        self._bindings[descriptor.provider_id] = (descriptor, backend)

    def freeze(self):
        frozen = ProviderRegistry()
        frozen._bindings = MappingProxyType(dict(self._bindings))
        frozen._frozen = True
        return frozen

    def reference(self, provider_id, *, unit_basis):
        if provider_id not in self._bindings:
            raise ValueError(f'Unknown provider ID: {provider_id!r}')
        descriptor = self._bindings[provider_id][0]
        ref = ProviderRef(provider_id, descriptor.sha256, unit_basis)
        self.resolve(ref, descriptor.contract)
        return ref

    def resolve(self, reference, expected_contract):
        _literal(expected_contract, 'expected provider contract')
        if type(reference) is not ProviderRef:
            raise ValueError('Use a ProviderRef')
        try:
            descriptor, backend = self._bindings[reference.provider_id]
        except KeyError as error:
            raise ValueError(f'Provider is not registered in this run: {reference.provider_id!r}') from error
        if descriptor.sha256 != reference.descriptor_sha256:
            raise ValueError('Provider descriptor/version/configuration does not match the reference')
        if descriptor.contract != expected_contract:
            raise ValueError('Provider contract does not match the wrapper engine slot')
        if reference.unit_basis != descriptor.unit_basis:
            raise ValueError('Requested units do not match the engine descriptor')
        return (descriptor, backend)

def _validate_request(descriptor, method, request):
    _literal(method, 'provider method')
    from .ip32_external_pressure import BpvcRequest, _validate_bpvc_request
    from .ip35_closure import ClosureRequest, _validate_closure_request
    from .ip36_flange import BlindFlangeRequest, _validate_blind_flange_request
    request_type = {'bpvc_external_pressure': BpvcRequest, 'bpvc_closure_thickness': ClosureRequest, 'bpvc_blind_flange_thickness': BlindFlangeRequest, 'thermal_properties': PropertyRequest}[descriptor.contract]
    if method != CONTRACT_METHODS[descriptor.contract] or type(request) is not request_type:
        raise ValueError('Provider invocation does not match its request/operation contract')
    if descriptor.contract == 'bpvc_closure_thickness':
        _validate_closure_request(request)
    if descriptor.contract == 'bpvc_blind_flange_thickness':
        _validate_blind_flange_request(request)
    if descriptor.contract == 'bpvc_external_pressure':
        _validate_bpvc_request(request)
        temperature = descriptor.unit_basis.get('temperature')
        if descriptor.response_protocol == 'bound/1' and temperature is None:
            raise ValueError('Bound provider requires the native design temperature unit')
        if temperature is not None and request.design.temperature_unit != temperature:
            raise ValueError('Provider request temperature unit differs from its descriptor')
    if descriptor.contract == 'thermal_properties':
        if request.unit != descriptor.unit_basis['temperature']:
            raise ValueError('Property request temperature unit differs from its descriptor')
    elif request.design.bpvc_edition != descriptor.standard_edition:
        raise ValueError('Engine request edition changed after binding')

def _validate_result(contract, result):
    from .ip32_external_pressure import BpvcResult
    from .ip61_thermal import PropertyPoint
    if contract == 'thermal_properties':
        if type(result) is not PropertyPoint or not isinstance(result.expansion_strain, Decimal) or (not result.expansion_strain.is_finite()) or (not isinstance(result.elastic_modulus, Decimal)) or (not result.elastic_modulus.is_finite()) or (result.elastic_modulus <= 0) or (not isinstance(result.source, str)) or (not result.source.strip()):
            raise ValueError('Property provider must return PropertyPoint with finite strain, positive modulus and source')
        return
    if contract == 'bpvc_external_pressure':
        if type(result) is not BpvcResult or type(result.stiffening_meets) is not bool:
            raise ValueError('External-pressure provider must return BpvcResult with a bool stiffening result')
        result = result.allowable_external_pressure
    if not isinstance(result, Decimal) or not result.is_finite() or result < 0:
        raise ValueError('Provider pressure/thickness result must be a finite nonnegative Decimal')

def validate_stored_binding(binding, reference, wrapper):
    """Validate the replay envelope without loading or executing a live backend."""
    _literal(wrapper, 'stored provider wrapper')
    if not isinstance(binding, Mapping) or set(binding) != {'reference', 'descriptor', 'qualification_status', 'calls'}:
        raise ValueError('Stored provider binding has an incomplete schema')
    descriptor = binding['descriptor']
    if type(descriptor) is not ProviderDescriptor or type(reference) is not ProviderRef or binding['reference'] != reference:
        raise ValueError('Stored provider reference/descriptor types do not match')
    if descriptor.provider_id != reference.provider_id or descriptor.sha256 != reference.descriptor_sha256 or descriptor.unit_basis != reference.unit_basis or (descriptor.contract != WRAPPER_CONTRACTS.get(wrapper)):
        raise ValueError('Stored provider descriptor does not match its reference/contract')
    if type(binding['qualification_status']) is not str or binding['qualification_status'] != 'not_evaluated':
        raise ValueError('Software engine bindings do not assert technical qualification')
    calls = binding['calls']
    if not isinstance(calls, list):
        raise ValueError('Stored provider calls require a list')
    thermal_basis = None
    for call in calls:
        required = {'method', 'request', 'state', 'result'}
        if descriptor.response_protocol == 'bound/1':
            required.update(('call', 'response'))
        if not isinstance(call, Mapping) or set(call) not in (required, required | {'idempotency_key', 'idempotency_mode'}) or type(call['state']) is not str or (call['state'] != 'completed'):
            raise ValueError('Stored provider invocation has an invalid state/request contract')
        if 'idempotency_key' in call:
            _hash(call['idempotency_key'], 'provider idempotency_key')
            if type(call['idempotency_mode']) is not str or call['idempotency_mode'] != descriptor.idempotency_mode:
                raise ValueError('Stored call idempotency mode differs')
        _validate_request(descriptor, call['method'], call['request'])
        _validate_result(descriptor.contract, call['result'])
        if descriptor.response_protocol == 'bound/1':
            from .provider_messages import ProviderCall, validate_response, message_sha256
            carrier = call['call']
            if type(carrier) is not ProviderCall or carrier.descriptor.sha256 != descriptor.sha256 or carrier.method != call['method'] or (carrier.request_sha256 != message_sha256(call['request'])):
                raise ValueError('Stored bound provider request differs from its carrier')
            if 'idempotency_key' in call and carrier.call_id != call['idempotency_key']:
                raise ValueError('Stored provider call ID differs from its invocation token')
            result = validate_response(carrier, call['response'])
            if message_sha256(result) != message_sha256(call['result']):
                raise ValueError('Stored bound provider result differs from its response')
            if descriptor.contract == 'thermal_properties':
                basis = message_sha256(call['response'].basis_identity)
                if thermal_basis is not None and basis != thermal_basis:
                    raise ValueError('Stored thermal responses use different strain reference bases')
                thermal_basis = basis

def validate_stored_closure_flange_case(case):
    """Recheck declared thickness/routing results using only recorded provider data."""
    wrapper = case.get('wrapper')
    if wrapper not in {'review_ip_closure', 'review_ip_blind_flange', 'review_ip_flange_route'}:
        return
    from .codec import native_codec
    from .ip35_closure import review_closure, _prepare_closure_request, _validate_closure_input
    from .ip36_flange import review_blind_flange, flange_route, _prepare_blind_flange_request, _validate_blind_flange_input
    from .pl371_pressure import PipelinePerformanceBasis
    from dataclasses import replace
    from .exact import decimal_exact
    from fractions import Fraction
    from types import SimpleNamespace
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(payload, Mapping) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored closure/flange case has invalid input/result shape')
    codec = native_codec()
    if wrapper == 'review_ip_flange_route':
        if args or case.get('provider_bindings') or codec.dumps(payload.get('review')) != codec.dumps(flange_route(**inputs)):
            raise ValueError('Stored flange route contradicts its configuration')
        return
    allowed = {'design', 'engine', 'performance_table', 'performance_inputs', 'pressure_unit'}
    if wrapper == 'review_ip_blind_flange':
        allowed |= {'listed_per_ip31', 'ug34_applicable'}
    if len(args) > 1 or (args and 'design' in inputs) or set(inputs) - allowed:
        raise ValueError('Stored thickness inputs do not match their Wrapper')
    design = args[0] if args else inputs.get('design')
    options = {} if wrapper == 'review_ip_closure' else {name: inputs.get(name, default) for name, default in [('listed_per_ip31', False), ('ug34_applicable', True)]}
    table, query = (inputs.get('performance_table'), inputs.get('performance_inputs'))
    if (table is None) != (query is None):
        raise ValueError('Stored performance table/query must be supplied together')
    if wrapper == 'review_ip_closure':
        _validate_closure_input(design, pending_material=table is not None)
        active = not design.listed_per_ip31 and design.covered_by_bpvc_rules
        prepare, review = (_prepare_closure_request, review_closure)
    else:
        _validate_blind_flange_input(design, **options, pending_material=table is not None)
        active = not options['listed_per_ip31'] and options['ug34_applicable'] and (design is not None)
        prepare, review = (_prepare_blind_flange_request, review_blind_flange)
    provider = inputs.get('engine')
    calls = []
    if provider is not None:
        bindings = case.get('provider_bindings')
        if type(provider) is not ProviderRef or not isinstance(bindings, Mapping) or set(bindings) != {'engine'}:
            raise ValueError('Stored thickness result lacks its provider binding')
        validate_stored_binding(bindings['engine'], provider, wrapper)
        calls = bindings['engine']['calls']
    elif case.get('provider_bindings'):
        raise ValueError('Stored thickness binding has no provider reference')
    performance = payload.get('performance_review')
    if table is not None and active:
        if inputs.get('pressure_unit') != 'psig' or not isinstance(performance, Mapping) or 'basis' not in performance:
            raise ValueError('Stored thickness performance result lacks its request/unit')
        basis = performance['basis']
        if basis is None:
            pending = _piping_reference('b3112.providers:297:20')
            if payload.get('review') is not None or calls or payload.get('status') != performance.get('status') or (performance.get('status') not in pending):
                raise ValueError('Stored pending performance result contradicts its thickness calculation')
            return
        if type(basis) is not PipelinePerformanceBasis or basis.table_label != table or table not in {'IX-5B', 'IX-5C'} or (not isinstance(basis.value, Fraction)) or (basis.value <= 0) or (performance.get('status') != 'table_conditions_met'):
            raise ValueError('Stored thickness performance basis has wrong source/role/value')
        design = replace(design, material_factor=decimal_exact(basis.value))
    elif performance is not None:
        raise ValueError('Stored thickness case has an unused performance result')
    expected_request, route = prepare(design, **options)
    if expected_request is None or provider is None:
        if calls:
            raise ValueError('Stored route/pending thickness case unexpectedly invoked an engine')
        expected = review(design, **options)
    else:
        if len(calls) != 1 or codec.dumps(calls[0]['request']) != codec.dumps(expected_request):
            raise ValueError('Stored thickness input and engine request differ')
        _validate_result(WRAPPER_CONTRACTS[wrapper], calls[0]['result'])

        def recorded(request):
            if codec.dumps(request) != codec.dumps(calls[0]['request']):
                raise ValueError('Stored thickness request changed during validation')
            return calls[0]['result']
        expected = review(design, engine=SimpleNamespace(pressure_design_thickness=recorded), **options)
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored closure/flange review contradicts its inputs/provider result')

def bind_engine(registry, wrapper, inputs, *, design=None, notify=None, invocation_token=None):
    """Bind the engine slot only after ordinary inputs have been defensively copied."""
    slot = WRAPPER_PROVIDER_SLOTS.get(wrapper, 'engine')
    reference = inputs.get(slot)
    if not isinstance(reference, ProviderRef):
        return (inputs, {})
    _literal(wrapper, 'provider wrapper')
    if not isinstance(registry, ProviderRegistry):
        raise ValueError('ProviderRef requires an injected ProviderRegistry')
    expected = WRAPPER_CONTRACTS.get(wrapper)
    if expected is None:
        raise ValueError('Wrapper has no registered engine contract')
    descriptor, backend = registry.resolve(reference, expected)
    if design is None:
        design = inputs.get('design')
    if wrapper == 'review_ip_reducer':
        from .ip37_reducer import _reducer_sections
        sections = _reducer_sections(inputs.get('sections', ()))
        if any((section.bpvc_edition != descriptor.standard_edition for section in sections)):
            raise ValueError('Reducer section BPVC edition does not match the bound engine descriptor')
        inputs = {**inputs, 'sections': sections}
    elif design is None or (expected != 'thermal_properties' and getattr(design, 'bpvc_edition', None) != descriptor.standard_edition):
        raise ValueError('Design BPVC edition does not match the bound engine descriptor')
    supplied_unit = inputs.get('pressure_unit')
    if supplied_unit is not None:
        matches = descriptor.unit_basis['pressure'] == 'psi' and descriptor.unit_basis.get('pressure_basis') == 'gauge' if supplied_unit == 'psig' else supplied_unit == descriptor.unit_basis['pressure']
        if not matches:
            raise ValueError('Wrapper pressure unit/basis does not match the engine descriptor')
    temperature_unit = getattr(design, 'unit', None) if expected == 'thermal_properties' else getattr(design, 'temperature_unit', None)
    declared_temperature = descriptor.unit_basis.get('temperature')
    if descriptor.response_protocol == 'bound/1' and temperature_unit is not None and (declared_temperature is None):
        raise ValueError('Bound provider requires the native design temperature unit')
    if declared_temperature is not None and temperature_unit is not None and (declared_temperature != temperature_unit):
        raise ValueError('Design temperature unit does not match the engine descriptor')
    audit = dict(reference=reference, descriptor=descriptor, qualification_status='not_evaluated', calls=[])
    engine = _Invocation(descriptor, backend, audit, notify, invocation_token)
    return ({**inputs, slot: engine}, {slot: audit})

class _Invocation:

    def __init__(self, descriptor, backend, audit, notify, invocation_token=None):
        self._descriptor = descriptor
        self._backend = backend
        self._audit = audit
        self._notify = notify
        self._invocation_token = invocation_token
        self._thermal_basis = None

    def evaluate(self, request):
        return self._dispatch('evaluate', request)

    def pressure_design_thickness(self, request):
        return self._dispatch('pressure_design_thickness', request)

    def at(self, material, temperature, unit):
        return self._dispatch('at', PropertyRequest(material, temperature, unit))

    def _dispatch(self, method, request):
        try:
            return self._call(method, request)
        except Exception as error:
            error.b3112_provider_id = self._descriptor.provider_id
            raise

    def _call(self, method, request):
        descriptor = self._descriptor
        _validate_request(descriptor, method, request)
        bound_protocol = descriptor.response_protocol == 'bound/1'
        default_config = None if bound_protocol else descriptor.configuration_sha256
        current_config = getattr(self._backend, 'configuration_sha256', default_config)
        if current_config != descriptor.configuration_sha256:
            raise ValueError('Live engine configuration differs from its descriptor')
        record = dict(method=method, request=deepcopy(request), state='running')
        token = None
        if self._invocation_token is not None:
            from .codec import native_codec
            payload = native_codec().dumps(request)
            token = hashlib.sha256((self._invocation_token + '|' + str(len(self._audit['calls'])) + '|' + method + '|' + payload).encode('utf8')).hexdigest()
            record.update(idempotency_key=token, idempotency_mode=descriptor.idempotency_mode)
        if bound_protocol:
            from .provider_messages import ProviderCall
            call_id = token or hashlib.sha256(uuid4().bytes).hexdigest()
            record['call'] = ProviderCall.create(descriptor, method, call_id, request)
        self._audit['calls'].append(record)
        if self._notify:
            self._notify(deepcopy(self._audit))
        try:
            keyed = descriptor.idempotency_mode == 'keyed' and self._invocation_token is not None
            operation_name = method + ('_response' if bound_protocol else '') + ('_idempotent' if keyed else '')
            operation = getattr(self._backend, operation_name)
            keywords = {'idempotency_key': record['idempotency_key']} if keyed else {}
            if bound_protocol:
                from .provider_messages import ProviderResponse, validate_response, message_sha256
                response = operation(deepcopy(record['call']), **keywords)
                if type(response) is ProviderResponse:
                    record['response'] = deepcopy(response)
                else:
                    record['received_type'] = f'{type(response).__module__}.{type(response).__qualname__}'
                result = validate_response(record['call'], response)
                if descriptor.contract == 'thermal_properties':
                    basis = message_sha256(response.basis_identity)
                    if self._thermal_basis is not None and self._thermal_basis != basis:
                        raise ValueError('Thermal responses use different strain reference bases')
                    self._thermal_basis = basis
            elif descriptor.contract == 'thermal_properties':
                result = operation(request.material, request.temperature, request.unit, **keywords)
            else:
                result = operation(deepcopy(request), **keywords)
            if getattr(self._backend, 'configuration_sha256', default_config) != descriptor.configuration_sha256:
                raise ValueError('Live engine configuration changed during invocation')
            _validate_result(descriptor.contract, result)
            record.update(state='completed', result=deepcopy(result))
        except BaseException as error:
            record.update(state='failed', error=dict(type=type(error).__name__, message=str(error)))
            error.add_note(f'B31.12 provider {descriptor.provider_id!r}, contract {descriptor.contract}, version {descriptor.implementation_version}, reference edition {descriptor.standard_edition}')
            try:
                if self._notify:
                    self._notify(deepcopy(self._audit))
            except Exception as audit_error:
                error.add_note(f'Provider failure checkpoint unavailable: {type(audit_error).__name__}')
            raise
        if self._notify:
            self._notify(deepcopy(self._audit))
        return deepcopy(result)
