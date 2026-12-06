"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal
import hashlib
from .provenance import SourceSnapshot

def message_sha256(value):
    from .codec import native_codec
    return hashlib.sha256(native_codec().dumps(value).encode('utf8')).hexdigest()

def validate_unit_profile(units, contract):
    stress = {'Pa', 'kPa', 'MPa', 'GPa', 'psi', 'ksi'}
    if units.get('stress') not in stress:
        raise ValueError('Bound provider requires a supported stress unit')
    if contract != 'thermal_properties':
        if units.get('pressure') not in stress or units.get('length') not in {'mm', 'cm', 'm', 'in', 'ft'}:
            raise ValueError('Bound provider requires supported pressure/length units')
        if 'pressure_basis' in units and units['pressure_basis'] not in {'gauge', 'absolute', 'differential'}:
            raise ValueError('Bound provider pressure basis is unknown')
    if 'temperature' in units and units['temperature'] not in {'C', 'F'}:
        raise ValueError('Bound provider temperature requires C or F')

@dataclass(frozen=True)
class ProviderCall:
    descriptor: object
    method: str
    call_id: str
    request: object
    request_sha256: str
    schema: str = 'b3112.provider-call/1'

    def __post_init__(self):
        from .providers import ProviderDescriptor, _hash, _validate_request
        if type(self.descriptor) is not ProviderDescriptor or self.descriptor.response_protocol != 'bound/1':
            raise ValueError('ProviderCall requires a bound/1 descriptor')
        if type(self.schema) is not str or self.schema != 'b3112.provider-call/1':
            raise ValueError('Unsupported provider call schema')
        _hash(self.call_id, 'provider call_id')
        _hash(self.request_sha256, 'provider request_sha256')
        request = deepcopy(self.request)
        _validate_request(self.descriptor, self.method, request)
        if message_sha256(request) != self.request_sha256:
            raise ValueError('Provider request checksum mismatch')
        object.__setattr__(self, 'request', request)

    @classmethod
    def create(cls, descriptor, method, call_id, request):
        return cls(descriptor, method, call_id, request, message_sha256(request))

@dataclass(frozen=True)
class ProviderResponse:
    call_id: str
    request_sha256: str
    descriptor_sha256: str
    standard_edition: str
    unit_basis: Mapping
    result: object
    result_sha256: str
    source_refs: tuple[Mapping, ...]
    basis_identity: Mapping
    schema: str = 'b3112.provider-response/1'
    engineering_qualification: str = 'not_evaluated'

    def __post_init__(self):
        from .providers import _hash, _literal, _reference_units
        if type(self.schema) is not str or type(self.engineering_qualification) is not str or self.schema != 'b3112.provider-response/1' or (self.engineering_qualification != 'not_evaluated'):
            raise ValueError('Unsupported provider response schema or qualification claim')
        for name in ('call_id', 'request_sha256', 'descriptor_sha256', 'result_sha256'):
            _hash(getattr(self, name), name)
        _literal(self.standard_edition, 'response standard_edition')
        result = deepcopy(self.result)
        if message_sha256(result) != self.result_sha256:
            raise ValueError('Provider result checksum mismatch')
        object.__setattr__(self, 'result', result)
        object.__setattr__(self, 'unit_basis', _reference_units(self.unit_basis))
        if not isinstance(self.source_refs, (tuple, list)) or not self.source_refs:
            raise ValueError('Bound provider response requires source references')
        refs = []
        for row in self.source_refs:
            if not isinstance(row, Mapping):
                raise ValueError('Provider source reference must be a mapping')
            for name in ('role', 'uri'):
                _literal(row.get(name), f'provider source {name}')
            _hash(row.get('sha256'), 'provider source sha256')
            refs.append(SourceSnapshot(row))
        object.__setattr__(self, 'source_refs', tuple(refs))
        object.__setattr__(self, 'basis_identity', SourceSnapshot(self.basis_identity))
        message_sha256((self.source_refs, self.basis_identity))

    @classmethod
    def for_call(cls, call, result, *, source_refs, basis_identity):
        if type(call) is not ProviderCall:
            raise ValueError('Response requires an explicit ProviderCall')
        if message_sha256(call.request) != call.request_sha256:
            raise ValueError('Provider call changed before response construction')
        return cls(call.call_id, call.request_sha256, call.descriptor.sha256, call.descriptor.standard_edition, call.descriptor.unit_basis, result, message_sha256(result), source_refs, basis_identity)

def validate_response(call, response):
    from .providers import _validate_result, _hash
    if type(call) is not ProviderCall or type(response) is not ProviderResponse:
        raise ValueError('bound/1 provider must return ProviderResponse')
    descriptor = call.descriptor
    if response.call_id != call.call_id or response.request_sha256 != call.request_sha256 or response.descriptor_sha256 != descriptor.sha256 or (response.standard_edition != descriptor.standard_edition) or (response.unit_basis != descriptor.unit_basis):
        raise ValueError('Provider response call/request/descriptor/edition/unit binding mismatch')
    if message_sha256(call.request) != call.request_sha256 or message_sha256(response.result) != response.result_sha256:
        raise ValueError('Provider message changed after construction')
    _validate_result(descriptor.contract, response.result)
    if descriptor.contract == 'thermal_properties':
        basis = response.basis_identity
        request = call.request
        required = _piping_reference('b3112.provider_messages:112:17')
        if not required <= basis.keys():
            raise ValueError('Bound thermal response requires a cumulative strain reference and property curve')
        if basis['material'] != request.material or basis['temperature_unit'] != request.unit.value or basis['strain_definition'] != 'cumulative_total_strain':
            raise ValueError('Thermal response material/unit/strain definition mismatch')
        reference = basis['strain_reference_temperature']
        if not isinstance(reference, Decimal) or not reference.is_finite() or reference < (Decimal(_piping_reference_rc3('rc3:b3112.provider_messages:121:38')) if request.unit.value == 'C' else Decimal(_piping_reference_rc3('rc3:b3112.provider_messages:121:89'))):
            raise ValueError('Thermal strain reference temperature is invalid')
        _hash(basis['curve_sha256'], 'thermal curve_sha256')
        if not isinstance(basis['reference_basis_id'], str) or not basis['reference_basis_id'].strip():
            raise ValueError('Thermal reference basis ID is required')
        if not any((row['role'] == 'property_curve' and row['sha256'] == basis['curve_sha256'] for row in response.source_refs)):
            raise ValueError('Thermal property curve must match a declared source reference')
    return deepcopy(response.result)
