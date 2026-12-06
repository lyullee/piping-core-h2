"""Publication checks for route declarations and positioned supplemental sources.

Read AST declarations rather than importing code named by catalog payloads.
These checks establish structural route/source consistency, not engineering
qualification of formulas, transcriptions, external engines or real assets.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import ast
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field, asdict
import json
from pathlib import Path
from .provenance import SourceSnapshot

class CatalogDataError(ValueError):

    def __init__(self, code, *, dataset, scope, detail, field=None):
        self.context = dict(code=code, dataset=dataset, scope=scope, field=field)
        super().__init__(f'{code} in {dataset} ({scope}): {detail}')

@dataclass(frozen=True)
class CatalogIssue:
    code: str
    dataset: str
    scope: str
    detail: str
    row_index: int | None = None
    field: str | None = None
    severity: str = 'error'

    def __post_init__(self):
        for name in ('code', 'dataset', 'scope'):
            value = getattr(self, name)
            if type(value) is not str or not value.strip():
                raise ValueError(f'Catalog {name} must be nonempty text')
        if type(self.detail) is not str:
            raise ValueError('Catalog detail must be text')
        if self.field is not None and (type(self.field) is not str or not self.field.strip()):
            raise ValueError('Catalog field must be nonempty text when present')
        if type(self.severity) is not str or self.severity not in ('error', 'warning'):
            raise ValueError('Unknown catalog issue severity')
        if self.row_index is not None and (type(self.row_index) is not int or self.row_index < 1):
            raise ValueError('Catalog row index is one-based')

@dataclass(frozen=True)
class CatalogValidationReport:
    checked_links: int
    issues: tuple[CatalogIssue, ...]
    coverage: Mapping = field(default_factory=dict)

    def __post_init__(self):
        if type(self.checked_links) is not int or self.checked_links < 0:
            raise ValueError('Catalog checked links must be a nonnegative integer')
        issues = tuple(self.issues)
        if any((not isinstance(issue, CatalogIssue) for issue in issues)):
            raise ValueError('Catalog issues must contain CatalogIssue records')
        object.__setattr__(self, 'issues', issues)
        object.__setattr__(self, 'coverage', SourceSnapshot(self.coverage))
        if 'formula_engineering_qualification' in self.coverage and self.coverage['formula_engineering_qualification'] is not False:
            raise ValueError('Catalog structure checks cannot qualify engineering formulas')

    @property
    def valid(self):
        return not any((issue.severity == 'error' for issue in self.issues))

    def require_valid(self):
        if not self.valid:
            first = next((issue for issue in self.issues if issue.severity == 'error'))
            error = CatalogDataError(first.code, dataset=first.dataset, scope=first.scope, detail=first.detail, field=first.field)
            error.issues = self.issues
            raise error
        return self

    def as_dict(self):
        return dict(valid=self.valid, checked_links=self.checked_links, issues=[asdict(issue) for issue in self.issues], coverage=dict(self.coverage), engineering_approval='not_evaluated')

def _definition_conflicts(tree):
    """Find shadowed callable declarations and literal dictionary keys without executing code."""
    conflicts = []

    def scope(nodes, prefix):
        seen = set()
        for node in nodes:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            decorators = [item.func if isinstance(item, ast.Call) else item for item in node.decorator_list]
            overload = any((isinstance(item, ast.Name) and item.id == 'overload' for item in decorators))
            property_accessor = any((isinstance(item, ast.Attribute) and item.attr in ('setter', 'deleter') for item in decorators))
            if not overload:
                if node.name in seen and (not property_accessor):
                    conflicts.append(('DUPLICATE_CALLABLE_DECLARATION', prefix + node.name, node.lineno))
                seen.add(node.name)
            if isinstance(node, ast.ClassDef):
                scope(node.body, prefix + node.name + '.')
    scope(tree.body, '')
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        seen = set()
        for key in node.keys:
            if key is None:
                continue
            try:
                value = ast.literal_eval(key)
                hash(value)
            except (ValueError, TypeError, SyntaxError):
                continue
            if value in seen:
                conflicts.append(('DUPLICATE_LITERAL_KEY', repr(value), key.lineno))
            seen.add(value)
    return conflicts

def _declarations():
    modules = {}
    issues = []
    for path in Path(__file__).resolve().parent.glob('*.py'):
        tree = ast.parse(path.read_text(encoding='utf8'))
        issues.extend((CatalogIssue(code, 'python_sources', 'b3112.' + path.stem + '.' + name, f'{path.name}:{line}: declaration is shadowed', field='declaration') for code, name, line in _definition_conflicts(tree)))
        modules['b3112.' + path.stem] = {node.name: {child.name for child in node.body if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))} if isinstance(node, ast.ClassDef) else None for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    modules['extraction.api'] = {'Snapshot': modules['b3112.snapshot']['Snapshot']}
    return (modules, issues)

def _selectors(wrapper):
    """Recognize literal dispatch maps actually subscripted by a selector name."""
    from inspect import getsource
    from textwrap import dedent
    try:
        tree = ast.parse(dedent(getsource(wrapper)))
    except (OSError, TypeError, IndentationError, SyntaxError):
        return {}
    dictionaries = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            keys = [key.value for key in node.value.keys if isinstance(key, ast.Constant) and isinstance(key.value, str)]
            if len(keys) == len(node.value.keys):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        dictionaries[target.id] = set(keys)
    guards = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and (node.value.id in dictionaries) and isinstance(node.slice, ast.Name) and (node.slice.id in ('operation', 'entry_point', 'kind', 'method')):
            guards.setdefault(node.slice.id, set()).update(dictionaries[node.value.id])
    dispatch_selectors = set(guards)
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        for condition in ast.walk(node.test):
            if not isinstance(condition, ast.Compare) or len(condition.ops) != 1:
                continue
            left, right = (condition.left, condition.comparators[_piping_reference_rc3('rc3:b3112.catalog:145:60')])
            operator = condition.ops[0]
            if isinstance(right, ast.Name) and isinstance(operator, ast.Eq):
                left, right = (right, left)
            if not isinstance(left, ast.Name) or left.id not in ('operation', 'entry_point', 'kind', 'method'):
                continue
            if left.id not in dispatch_selectors:
                continue
            if isinstance(operator, ast.Eq) and isinstance(right, ast.Constant) and isinstance(right.value, str):
                if not all((isinstance(statement, ast.Raise) for statement in node.body)):
                    guards.setdefault(left.id, set()).add(right.value)
            elif isinstance(operator, (ast.In, ast.NotIn)) and isinstance(right, (ast.Tuple, ast.List, ast.Set)):
                values = {item.value for item in right.elts if isinstance(item, ast.Constant) and isinstance(item.value, str)}
                if len(values) == len(right.elts):
                    guards.setdefault(left.id, set()).update(values)
    return guards

def validate_catalog(source, *, include_supplemental=True):
    if type(include_supplemental) is not bool:
        raise ValueError('include_supplemental requires explicit bool')
    issues = []
    coverage = dict(route_declarations=True, supplemental_sources=include_supplemental, formula_engineering_qualification=False, unchecked_selector_guards=[])
    try:
        rows = source.rule_api_links()
    except Exception as error:
        return CatalogValidationReport(0, (CatalogIssue('CATALOG_READ_ERROR', 'rule_api_links', 'all', f'{type(error).__name__}: {error}'),), coverage)
    if not isinstance(rows, list):
        return CatalogValidationReport(0, (CatalogIssue('CATALOG_SCHEMA_ERROR', 'rule_api_links', 'all', 'Expected a list'),), coverage)
    if not rows:
        issues.append(CatalogIssue('EMPTY_RULE_CATALOG', 'rule_api_links', 'all', 'A publication catalog requires execution declarations'))
    page_count = getattr(source, 'page_count', None)
    if type(page_count) is not int or page_count < 1:
        issues.append(CatalogIssue('INVALID_DOCUMENT_PAGE_COUNT', 'manifest', 'document', 'Page count must be a positive integer'))
        page_count = 0
    declarations, source_issues = _declarations()
    issues.extend(source_issues)
    coverage['duplicate_symbol_and_literal_keys'] = True
    positions = Counter()
    seen = set()
    guard_cache = {}

    def issue(code, dataset, scope, detail, index=None, field=None, severity='error'):
        issues.append(CatalogIssue(code, dataset, scope, detail, index, field, severity))
    for row in rows:
        if not isinstance(row, Mapping):
            issue('LINK_SCHEMA_ERROR', 'rule_api_links', 'unknown', 'Link must be a mapping')
            continue
        dataset = row.get('link_dataset', 'rule_api_links')
        if not isinstance(dataset, str) or not dataset:
            issue('LINK_DATASET_INVALID', 'rule_api_links', 'unknown', 'Dataset name must be text')
            dataset = 'rule_api_links'
        positions[dataset] += 1
        index = positions[dataset]
        scope = row.get('clause_id') or row.get('table_label') or 'unknown'
        if not isinstance(scope, str) or not scope.strip():
            issue('LINK_SCOPE_MISSING', dataset, 'unknown', 'Link needs clause/table identity', index)
            scope = 'unknown'
        try:
            fingerprint = (dataset, json.dumps(dict(row), sort_keys=True, allow_nan=False))
        except (TypeError, ValueError) as error:
            issue('LINK_SCHEMA_ERROR', dataset, scope, str(error), index)
            continue
        if fingerprint in seen:
            issue('DUPLICATE_LINK', dataset, scope, _piping_reference_rc3('rc3:b3112.catalog:189:68'), index)
        seen.add(fingerprint)
        module, entry = (row.get('python_module'), row.get('entry_point'))
        if module is not None or entry is not None:
            if not isinstance(module, str) or module not in declarations:
                issue('UNSUPPORTED_PYTHON_MODULE', dataset, scope, 'Module is outside locally declared b3112 modules', index, 'python_module')
            else:
                class_name = row.get('class_name')
                members = declarations[module] if class_name is None else declarations[module].get(class_name, {}) if isinstance(class_name, str) else {}
                if not isinstance(entry, str) or not members or entry not in members:
                    issue('STALE_ENTRY_POINT', dataset, scope, f'{entry!r} is not declared in {module}' + (f'.{class_name}' if class_name else ''), index, 'entry_point')
        wrapper_name = row.get('wrapper')
        if wrapper_name is None:
            from .direct_routes import registered
            if not registered(row):
                issue('UNREGISTERED_DIRECT_FUNCTION', dataset, scope, 'No explicit common adapter is registered for this direct declaration', index, 'entry_point')
        if wrapper_name is not None:
            wrapper = getattr(source, wrapper_name, None) if isinstance(wrapper_name, str) else None
            if not isinstance(wrapper_name, str) or wrapper_name.startswith('_') or (not callable(wrapper)):
                issue('MISSING_WRAPPER', dataset, scope, f'No public callable wrapper {wrapper_name!r}', index, 'wrapper')
            else:
                if wrapper_name not in guard_cache:
                    guard_cache[wrapper_name] = _selectors(wrapper)
                for selector in ('operation', 'entry_point', 'kind', 'method'):
                    if selector not in row:
                        continue
                    guards = guard_cache[wrapper_name]
                    if selector in guards:
                        if not isinstance(row[selector], str) or row[selector] not in guards[selector]:
                            issue('STALE_SELECTOR', dataset, scope, f'{selector}={row[selector]!r} is outside the literal wrapper dispatch map', index, selector)
                    else:
                        from inspect import signature
                        if selector in signature(wrapper).parameters:
                            coverage['unchecked_selector_guards'].append(wrapper_name + '.' + selector)
        defaults = row.get('wrapper_inputs', {})
        if not isinstance(defaults, Mapping) or any((not isinstance(key, str) for key in defaults)):
            issue('INVALID_WRAPPER_DEFAULTS', dataset, scope, 'Wrapper defaults need string keys', index, 'wrapper_inputs')
        for key in ('pdf_pages', 'additional_pdf_pages'):
            pages = row.get(key, ())
            if not isinstance(pages, (list, tuple)) or any((type(page) is not int or not 1 <= page <= page_count for page in pages)):
                issue('INVALID_SOURCE_PAGE', dataset, scope, 'Page list is outside the source document', index, key)
        if row.get('pdf_page') is not None and (type(row['pdf_page']) is not int or not _piping_reference_rc3('rc3:b3112.catalog:228:88') <= row['pdf_page'] <= page_count):
            issue('INVALID_SOURCE_PAGE', dataset, scope, 'Page is outside the source document', index, 'pdf_page')
    coverage['unchecked_selector_guards'] = sorted(set(coverage['unchecked_selector_guards']))
    if include_supplemental:
        try:
            index_rows = source.appendix_review_index()
            if not index_rows:
                issue('EMPTY_APPENDIX_INDEX', 'appendix_review_index', 'all', 'Positioned appendix inventory is missing')
            for index, row in enumerate(index_rows, 1):
                label = row['clause_id']
                if '-' not in label:
                    continue
                lines = source.supplement(row['section'])['lines']
                if not any((line.get('is_heading') is True and line.get('clause_label') == label for line in lines)):
                    issue('MISSING_APPENDIX_HEADING', 'appendix_review_index', label, 'Indexed clause has no matching positioned heading', index, 'heading')
        except Exception as error:
            issue('APPENDIX_SOURCE_ERROR', 'supplement_spans', 'all', f'{type(error).__name__}: {error}')
        for label, marker in _piping_reference('b3112.catalog:241:28'):
            try:
                sources = source.case186_additional_sources(label)
                if len(sources) != 1 or not sources[0].get('lines'):
                    issue('MISSING_CASE_SOURCE', 'case186_additional_sources', label, 'Expected one nonempty positioned source')
                elif not any((line.get('search_text', '').lstrip().startswith(marker) for line in sources[0]['lines'])):
                    issue('MISSING_CASE_SOURCE_MARKER', 'case186_additional_sources', label, f'No {marker} source marker', field='lines')
            except Exception as error:
                issue('CASE_SOURCE_ERROR', 'case186_additional_sources', label, f'{type(error).__name__}: {error}')
    return CatalogValidationReport(len(rows), tuple(issues), coverage)

def main():
    import argparse
    from .api import open_release
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--identity', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    values = json.loads(args.identity.read_text(encoding='utf8'))
    expected = {key: values[key] for key in ('edition', 'document_sha256', 'catalog_sha256')}
    if 'staging_sha256' in values:
        expected['staging_sha256'] = values['staging_sha256']
    with open_release(args.folder, **expected) as source:
        report = validate_catalog(source)
    args.output.write_text(json.dumps(report.as_dict(), ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps({'valid': report.valid, 'checked_links': report.checked_links, 'issues': len(report.issues)}))
    if not report.valid:
        raise SystemExit(2)
if __name__ == '__main__':
    main()
