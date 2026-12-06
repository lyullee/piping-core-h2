"""Release-bound adapters for the fourteen existing internal source protocols."""

from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from types import MappingProxyType

from .api import release_identity,run_rules
from .report_store import validate_release
from .provenance import SourceSnapshot
from .errors import annotate

INTERNAL_PORTS=MappingProxyType(_piping_reference('b3112.repositories:12:32'))
EXTERNAL_PORTS=MappingProxyType(_piping_reference('b3112.repositories:28:32'))


def normalized_release(values):
    result=validate_release(values);result.setdefault('staging_sha256',None)
    if any(type(k) is not str or v is not None and type(v) is not str for k,v in result.items()):
        raise ValueError('Repository release identity requires native text')
    return result


@dataclass(frozen=True)
class SourcePortRef:
    contract: str
    methods: tuple[str,...]
    release: Mapping

    def __post_init__(self):
        if (type(self.contract) is not str or self.contract not in INTERNAL_PORTS or not isinstance(self.methods,(tuple,list))
                or any(type(method) is not str for method in self.methods)
                or tuple(self.methods)!=INTERNAL_PORTS[self.contract]):
            raise ValueError('Source port contract/method inventory does not match the supported adapter')
        object.__setattr__(self,'methods',tuple(self.methods))
        object.__setattr__(self,'release',SourceSnapshot(normalized_release(self.release)))


class ReadRepositories:
    """Use an already opened release. The application retains its resource ownership."""
    def __init__(self,source):
        self._source=source;self._release=SourceSnapshot(normalized_release(release_identity(source)))
        self.verify()

    @property
    def release(self):return self._release

    def verify(self):
        if normalized_release(release_identity(self._source))!=self.release:
            raise ValueError('Repository source release changed after binding')
        operation=getattr(self._source,'validate_integrity',None)
        if not callable(operation):raise ValueError('A repository source must provide validate_integrity()')
        operation()

    def port(self,contract):
        if type(contract) is not str or contract not in INTERNAL_PORTS:raise ValueError('Unknown internal source port')
        for method in INTERNAL_PORTS[contract]:
            if not callable(getattr(self._source,method,None)):raise ValueError(f'Repository source lacks {method}')
        return _SourcePort(self,SourcePortRef(contract,INTERNAL_PORTS[contract],self.release))

    def _read(self,method,*args,**kwargs):
        phase='source_integrity'
        try:
            self.verify();phase='catalog_read'
            value=deepcopy(getattr(self._source,method)(*deepcopy(args),**deepcopy(kwargs)))
            phase='source_integrity';self.verify()
            return value
        except Exception as error:
            annotate(error,phase=phase,context={'method':method,'release':dict(self.release)})
            raise

    def material_index(self,**inputs):return self._read('material_index',**inputs)
    def routes(self):return self._read('rule_api_links')
    def validate_catalog(self):
        from .catalog import validate_catalog
        self.verify();report=validate_catalog(self._source);self.verify()
        return report
    def run(self,requests,*,providers=None,project_id=None):
        if normalized_release(release_identity(self._source))!=self.release:
            raise ValueError('Repository source release differs from its bound release')
        return run_rules(self._source,requests,providers=providers,project_id=project_id)


class _SourcePort:
    def __init__(self,repositories,reference):self._repositories=repositories;self._reference=reference
    @property
    def reference(self):return self._reference
    @property
    def edition(self):return self.reference.release['edition']
    @property
    def sha256(self):return self.reference.release['document_sha256']
    @property
    def verified_catalog_sha256(self):return self.reference.release['catalog_sha256']
    @property
    def verified_staging_sha256(self):return self.reference.release['staging_sha256']
    def __getattr__(self,name):
        if name not in self.reference.methods:raise AttributeError(f'{name} is outside this source port')
        def read(*args,**kwargs):return self._repositories._read(name,*args,**kwargs)
        return read
