"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse, ast, hashlib, json, os, platform, re, shutil, sqlite3, subprocess, sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
SEEDS = _piping_reference('extraction.regeneration:11:6')
FORMATS = {'manual_transcription', 'retained_review_input'}
TOKENS = {'{folder}', '{pdf}', '{index_md}', '--source'}

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def _json(data):

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f'Duplicate recipe key: {key}')
            result[key] = value
        return result

    def constant(value):
        raise ValueError('Nonfinite JSON is unsupported')
    return json.loads(data, object_pairs_hook=pairs, parse_constant=constant)

def _write(path, value):
    path = Path(path)
    pending = path.with_suffix(path.suffix + '.tmp')
    with pending.open('x', encoding='utf8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    os.replace(pending, path)

def _path(root, name):
    if not isinstance(name, str) or '\\' in name or ':' in name:
        raise ValueError('Expected a portable relative input path')
    relative = PurePosixPath(name)
    if not relative.parts or relative.is_absolute() or any((x in ('.', '..') for x in relative.parts)):
        raise ValueError('Invalid relative input path')
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Input path escapes its declared root')
    return path

def _digest(value):
    if not isinstance(value, str) or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise ValueError('Expected a lowercase SHA256')
    return value

def _checked(root, entry):
    if not isinstance(entry, dict) or not {'path', 'sha256', 'bytes'} <= entry.keys():
        raise ValueError('Incomplete pinned file')
    path = _path(root, entry['path'])
    _digest(entry['sha256'])
    if type(entry['bytes']) is not int or entry['bytes'] < 0:
        raise ValueError('Invalid pinned byte count')
    if path.stat().st_size != entry['bytes'] or sha(path) != entry['sha256']:
        raise ValueError(f"Pinned input changed: {entry['path']}")
    return path

def _entry(root, path):
    path = Path(path).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Pin files within their declared root')
    return dict(path=path.relative_to(root).as_posix(), sha256=sha(path), bytes=path.stat().st_size)

def _source_closure(root, modules):
    """Static local imports plus all runtime modules (native registry is dynamic)."""
    pending = list(modules) + _piping_reference('extraction.regeneration:62:26')
    pending += ['b3112.' + p.stem for p in (root / 'b3112').glob('*.py')]
    found = set()
    while pending:
        module = pending.pop()
        path = root / (module.replace('.', '/') + '.py')
        if not path.is_file() or path in found:
            continue
        found.add(path)
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8-sig'))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    parts = module.split('.')[:-node.level]
                    base = '.'.join([*parts, *([node.module] if node.module else [])])
                else:
                    base = node.module or ''
                names = [base, *[base + '.' + alias.name for alias in node.names]]
            for name in names:
                if name.startswith(('b3112.', 'extraction.')):
                    pending.append(name)
                elif name and (root / 'extraction' / (name.replace('.', '/') + '.py')).is_file():
                    pending.append('extraction.' + name)
    return sorted(found)

def create_recipe(root, *, plan, inputs, output, edition, document_sha256, page_count, review_revision):
    """Capture a declared review revision; does not certify its technical authority."""
    root = Path(root).resolve()
    inputs = Path(inputs).resolve()
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError('Use a new recipe path/revision')
    if not isinstance(review_revision, str) or not review_revision.strip():
        raise ValueError('Declare a review revision')
    plan_path = Path(plan).resolve()
    old = _json(plan_path.read_bytes())
    commands = old['commands']
    modules = [step['module'] for step in commands]
    expected = {'extraction.' + p.stem for p in (root / 'extraction').glob('export_*.py')} | {'extraction.link_pl361_rows'}
    if len(modules) != 70 or set(modules) != expected or len(set(modules)) != 70:
        raise ValueError('Expected the complete 69-exporter and PL3.6 sequence')
    declared = {row['name']: row for row in old['retained_inputs']}
    if set(declared) != set(SEEDS) or len(old['retained_inputs']) != 9:
        raise ValueError('Expected all nine retained inputs')
    retained = []
    for index, name in enumerate(SEEDS):
        path = inputs / name
        row = _entry(inputs, path)
        if row['sha256'] != declared[name]['sha256']:
            raise ValueError(f'Reviewed input differs from declared plan: {name}')
        retained.append(dict(row, kind='manual_transcription' if index < 4 else 'retained_review_input', revision=review_revision, source_document_sha256=_digest(document_sha256), review_basis=dict(plan=_entry(root, plan_path), original_classification=declared[name]['classification']), authority_status='declared_review_not_independently_authenticated'))
    recipe = dict(schema=1, kind='b3112.regeneration', edition=edition, document_sha256=_digest(document_sha256), page_count=page_count, source_pdf=_entry(root, root / old['source_pdf']), source_index=_entry(root, root / old['source_index']), retained_inputs=retained, commands=commands, code_files=[_entry(root, p) for p in _source_closure(root, modules)], input_revision=review_revision, overlays=[], known_unresolved_outputs=list(old['known_prior_different_outputs']), publication_policy='candidate_only_requires_review_and_independent_publication_gate', engineering_approval='not_evaluated')
    validate_recipe(recipe)
    if recipe['source_pdf']['sha256'] != document_sha256:
        raise ValueError('Declared source PDF identity mismatch')
    output.parent.mkdir(parents=True, exist_ok=True)
    _write(output, recipe)
    return dict(path=str(output), sha256=sha(output), retained_inputs=9, commands=70, code_files=len(recipe['code_files']))

def validate_recipe(recipe):
    if not isinstance(recipe, dict) or recipe.get('kind') != 'b3112.regeneration' or type(recipe.get('schema')) is not int or (recipe['schema'] != 1):
        raise ValueError('Unsupported regeneration recipe')
    if recipe.get('edition') != 'B31.12-2014' or type(recipe.get('page_count')) is not int or recipe['page_count'] < 1:
        raise ValueError('Unsupported source identity')
    _digest(recipe['document_sha256'])
    if recipe.get('engineering_approval') != 'not_evaluated' or recipe.get('publication_policy') != 'candidate_only_requires_review_and_independent_publication_gate':
        raise ValueError('A recipe cannot approve or publish a release')
    if recipe['source_pdf']['sha256'] != recipe['document_sha256']:
        raise ValueError('Source PDF digest mismatch')
    seeds = recipe['retained_inputs']
    codes = recipe['code_files']
    commands = recipe['commands']
    if not isinstance(seeds, list) or not isinstance(codes, list) or (not isinstance(commands, list)) or (not commands):
        raise ValueError('Explicit inputs/code/commands required')
    names = [row['path'] for row in seeds]
    if len(names) != len(set(names)) or any(('/' in name for name in names)):
        raise ValueError('Duplicate or nested retained input')
    for row in seeds:
        if row.get('kind') not in FORMATS or not isinstance(row.get('revision'), str) or (not row['revision'].strip()) or (row.get('source_document_sha256') != recipe['document_sha256']):
            raise ValueError('Retained input lacks its revision/source identity')
    code_names = [row['path'] for row in codes]
    if len(code_names) != len(set(code_names)):
        raise ValueError('Duplicate code pin')
    for step in commands:
        if not isinstance(step, dict) or set(step) != {'module', 'arguments'}:
            raise ValueError('Invalid generator step')
        module = step['module']
        if not isinstance(module, str) or re.fullmatch('extraction\\.(?:export_[a-z0-9_]+|link_pl361_rows)', module) is None:
            raise ValueError('Unsupported generator module')
        if module.replace('.', '/') + '.py' not in code_names:
            raise ValueError('Generator code is not pinned')
        if not isinstance(step['arguments'], list) or not step['arguments'] or step['arguments'][0] != '{folder}' or any((arg not in TOKENS for arg in step['arguments'])):
            raise ValueError('Unsupported generator arguments')
    for required in ('extraction/regeneration.py', 'extraction/regeneration_worker.py', 'extraction/build_staging.py', 'extraction/build_catalog.py'):
        if required not in code_names:
            raise ValueError('Driver/builder code is not pinned')
    overlays = recipe.get('overlays', [])
    if not isinstance(overlays, list):
        raise ValueError('Overlays must be an explicit list')
    targets = []
    for row in overlays:
        target = row.get('target')
        targets.append(target)
        if not isinstance(target, str) or re.fullmatch('[a-z0-9_]+\\.jsonl?', target) is None or target in names:
            raise ValueError('Invalid generated overlay target')
        if row.get('after_module') not in {step['module'] for step in commands}:
            raise ValueError(_piping_reference_rc3('rc3:extraction.regeneration:139:97'))
        if row.get('kind') != 'reviewed_replacement' or row.get('source_document_sha256') != recipe['document_sha256'] or (not isinstance(row.get('revision'), str)) or (not row['revision'].strip()):
            raise ValueError('Overlay requires an explicit review/source revision')
        _digest(row.get('expected_generated_sha256'))
    if len(targets) != len(set(targets)):
        raise ValueError('Duplicate overlay target')
    return recipe

def preflight(recipe_path, *, expected_sha256, root, inputs):
    recipe_path = Path(recipe_path)
    _digest(expected_sha256)
    raw = recipe_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError('Recipe SHA256 mismatch')
    recipe = validate_recipe(_json(raw))
    root = Path(root).resolve()
    inputs = Path(inputs).resolve()
    for row in [recipe['source_pdf'], recipe['source_index'], *recipe['code_files']]:
        _checked(root, row)
    for row in [*recipe['retained_inputs'], *recipe.get('overlays', [])]:
        _checked(inputs, row)
    return recipe

def _raw_stage(folder, recipe):
    staging = folder / 'staging.sqlite'
    with closing(sqlite3.connect(staging.as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        if db.execute('SELECT edition,sha256,page_count FROM document').fetchall() != [(recipe['edition'], recipe['document_sha256'], recipe['page_count'])]:
            raise ValueError('Raw staging document identity differs')
        pages = db.execute('SELECT pdf_page,image_path,image_sha256 FROM page ORDER BY pdf_page').fetchall()
        if [row[0] for row in pages] != list(range(1, recipe['page_count'] + 1)):
            raise ValueError('Raw staging page inventory differs')
        for _, name, digest in pages:
            if sha(_path(folder, name)) != digest:
                raise ValueError('Raw staging page image differs')
    return dict(database_sha256=sha(staging), page_count=len(pages))

def run(recipe_path, *, expected_sha256, root, inputs, output, raw_stage=None, expected_staging_sha256=None):
    """Build in a fresh directory; failures leave a journal and no complete release.

    raw_stage explicitly reuses only a hash-pinned raw DB and its checked page
    images. Omitting it invokes build_staging against the pinned source PDF.
    """
    root = Path(root).resolve()
    inputs = Path(inputs).resolve()
    output = Path(output).resolve()
    recipe = preflight(recipe_path, expected_sha256=expected_sha256, root=root, inputs=inputs)
    if output.exists():
        raise FileExistsError('Use a fresh candidate output directory; failed builds are retained')
    source_raw = None
    if raw_stage is not None:
        source_raw = Path(raw_stage).resolve()
        _digest(expected_staging_sha256)
        if sha(source_raw / 'staging.sqlite') != expected_staging_sha256:
            raise ValueError('Raw staging SHA256 mismatch')
        _raw_stage(source_raw, recipe)
    elif expected_staging_sha256 is not None:
        raise ValueError('A staging digest requires an explicit raw stage')
    for protected in (root, inputs, *([source_raw] if source_raw else [])):
        if protected.is_relative_to(output):
            raise ValueError('Output contains a protected source root')
    output.mkdir(parents=True, exist_ok=False)
    data = output / 'data'
    data.mkdir()
    logs = output / 'logs'
    logs.mkdir()
    private = output / 'inputs'
    private.mkdir()
    tmp = output / 'tmp'
    tmp.mkdir()
    journal = dict(schema=1, state='running', recipe_sha256=expected_sha256, edition=recipe['edition'], document_sha256=recipe['document_sha256'], started_at=datetime.now(timezone.utc).isoformat(), completed_steps=[], retained_inputs=recipe['retained_inputs'], raw_stage_mode='explicit_verified_reuse' if source_raw else 'fresh_pdf_extraction', runtime=dict(python=sys.version, platform=platform.platform()), known_unresolved_outputs=recipe['known_unresolved_outputs'], applied_overlays=[], publication_state='not_published', engineering_approval='not_evaluated')
    state = output / 'regeneration_run.json'
    _write(state, journal)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8', TEMP=str(tmp), TMP=str(tmp))
    worker = root / 'extraction/regeneration_worker.py'

    def codes():
        for row in recipe['code_files']:
            _checked(root, row)

    def execute(module, arguments):
        codes()
        number = len(journal['completed_steps']) + 1
        report = logs / f'{number:03d}.json'
        command = [sys.executable, '-I', '-B', str(worker), str(root), str(data), str(tmp), str(report), module, *arguments]
        result = subprocess.run(command, cwd=output, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf8', errors='replace')
        detail = _json(report.read_bytes()) if report.exists() else {'exit_code': result.returncode, 'failure': 'worker_no_report', 'console': result.stdout[-_piping_reference_rc3('rc3:extraction.regeneration:198:151'):]}
        entry = dict(module=module, arguments=arguments, returncode=result.returncode, report=str(report.relative_to(output)), report_sha256=sha(report) if report.exists() else None)
        if result.returncode or detail.get('exit_code') != 0:
            journal['failed_step'] = entry
            raise RuntimeError(f"Generator failed: {module}: {detail.get('failure')}")
        codes()
        journal['completed_steps'].append(entry)
        _write(state, journal)
    try:
        captured = {}
        for label, row in (('pdf', recipe['source_pdf']), ('index_md', recipe['source_index'])):
            source = _checked(root, row)
            source_folder = private / label
            source_folder.mkdir()
            target = source_folder / PurePosixPath(row['path']).name
            shutil.copyfile(source, target)
            if sha(target) != row['sha256']:
                raise ValueError('Source changed while capturing inputs')
            captured[label] = str(target)
        if source_raw:
            shutil.copyfile(source_raw / 'staging.sqlite', data / 'staging.sqlite')
            if sha(data / 'staging.sqlite') != expected_staging_sha256:
                raise ValueError('Raw staging changed while copying')
            shutil.copytree(source_raw / 'pages', data / 'pages')
            journal['raw_stage'] = _raw_stage(data, recipe)
        else:
            identity = private / 'source_identity.json'
            _write(identity, dict(edition=recipe['edition'], document_sha256=recipe['document_sha256'], page_count=recipe['page_count']))
            execute('extraction.build_staging', [captured['pdf'], str(data), '--source-manifest', str(identity)])
            journal['raw_stage'] = _raw_stage(data, recipe)
        for row in recipe['retained_inputs']:
            source = _checked(inputs, row)
            target = data / row['path']
            shutil.copyfile(source, target)
            if sha(target) != row['sha256']:
                raise ValueError('Retained input changed while copying')
        _write(private / 'recipe.json', recipe)
        overlay_inputs = {}
        for index, row in enumerate(recipe.get('overlays', [])):
            source = _checked(inputs, row)
            target = private / f'overlay_{index:03d}.bin'
            shutil.copyfile(source, target)
            if sha(target) != row['sha256']:
                raise ValueError('Overlay changed while copying')
            overlay_inputs[row['target']] = target
        for step in recipe['commands']:
            values = {'{folder}': str(data), '{pdf}': captured['pdf'], '{index_md}': captured['index_md']}
            execute(step['module'], [values.get(arg, arg) for arg in step['arguments']])
            for row in recipe.get('overlays', []):
                if row['after_module'] != step['module']:
                    continue
                target = data / row['target']
                replacement = overlay_inputs[row['target']]
                if sha(target) != row['expected_generated_sha256'] or sha(replacement) != row['sha256']:
                    raise ValueError('Overlay base/replacement SHA256 mismatch')
                archive = private / ('before_' + row['target'])
                shutil.copyfile(target, archive)
                shutil.copyfile(replacement, target)
                if sha(target) != row['sha256']:
                    raise ValueError('Overlay copy failed')
                journal['applied_overlays'].append(dict(target=row['target'], revision=row['revision'], before_sha256=sha(archive), after_sha256=sha(target), after_module=step['module'], authority_status='declared_review_not_independently_authenticated'))
                _write(state, journal)
        execute('extraction.build_catalog', [str(data)])
        for row in recipe['retained_inputs']:
            _checked(data, row)
        if sha(data / 'staging.sqlite') != journal['raw_stage']['database_sha256']:
            raise ValueError('Generators modified raw staging')
        for label, row in (('pdf', recipe['source_pdf']), ('index_md', recipe['source_index'])):
            if sha(captured[label]) != row['sha256']:
                raise ValueError('Captured source was modified')
        codes()
        journal.update(state='candidate_complete', catalog_sha256=sha(data / 'catalog.sqlite'), output_files=[_entry(data, p) for p in sorted(data.rglob('*')) if p.is_file()], finished_at=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        journal.update(state='failed', error=dict(type=type(error).__name__, message=str(error)), finished_at=datetime.now(timezone.utc).isoformat())
        _write(state, journal)
        raise
    _write(state, journal)
    _write(output / 'candidate_identity.json', dict(recipe_sha256=expected_sha256, run_sha256=sha(state), release=dict(edition=recipe['edition'], document_sha256=recipe['document_sha256'], catalog_sha256=journal['catalog_sha256'], staging_sha256=journal['raw_stage']['database_sha256']), publication_state='not_published', engineering_approval='not_evaluated'))
    return journal
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recipe', type=Path)
    parser.add_argument('--expected-sha256', required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--raw-stage', type=Path)
    parser.add_argument('--expected-staging-sha256')
    args = vars(parser.parse_args())
    args['recipe_path'] = args.pop('recipe')
    result = run(**args)
    print(json.dumps({k: result[k] for k in ('state', 'catalog_sha256', 'publication_state', 'engineering_approval')}))
