"""Portable immutable inputs for a pinned regeneration recipe.

Copies the local code and source files the recipe actually pins. Third-party
Python packages are not bundled or certified by this operation.
"""
from pathlib import Path
import hashlib,json,shutil
from .regeneration import preflight,sha,_checked,_path,_write,_json,_digest

def export_bundle(recipe_path,*,expected_sha256,root,inputs,destination):
    root=Path(root).resolve();inputs=Path(inputs).resolve();destination=Path(destination).resolve()
    recipe=preflight(recipe_path,expected_sha256=expected_sha256,root=root,inputs=inputs)
    if destination.exists():raise FileExistsError('Use a fresh versioned input bundle directory')
    if any(source.is_relative_to(destination) for source in (root,inputs)):
        raise ValueError('A bundle destination cannot contain a protected source root')
    destination.mkdir(parents=True,exist_ok=False);source_copy=destination/'source';source_copy.mkdir()
    retained_copy=destination/'retained_inputs';retained_copy.mkdir();journal=destination/'bundle_state.json'
    state=dict(schema=1,state='copying',recipe_sha256=expected_sha256,copied_files=[],engineering_approval='not_evaluated')
    _write(journal,state)
    try:
        groups=((root,source_copy,[recipe['source_pdf'],recipe['source_index'],*recipe['code_files']]),
                (inputs,retained_copy,[*recipe['retained_inputs'],*recipe.get('overlays',[])]))
        for source_root,target_root,entries in groups:
            for entry in entries:
                original=_checked(source_root,entry);target=_path(target_root,entry['path'])
                target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():shutil.copyfile(original,target)
                _checked(target_root,entry)
                state['copied_files'].append(dict(path=target.relative_to(destination).as_posix(),sha256=entry['sha256']))
        raw=Path(recipe_path).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError('Recipe changed during bundle export')
        (destination/'recipe.json').write_bytes(raw)
        preflight(destination/'recipe.json',expected_sha256=expected_sha256,root=source_copy,inputs=retained_copy)
        preflight(recipe_path,expected_sha256=expected_sha256,root=root,inputs=inputs)
        state['state']='complete';_write(journal,state)
        identity=dict(schema=1,kind='b3112.regeneration_input_bundle',recipe_sha256=expected_sha256,
            root='source',inputs='retained_inputs',state='complete',engineering_approval='not_evaluated',
            qualification_limit='Local code/source/retained input snapshot; third-party dependencies and authority are not certified')
        _write(destination/'bundle_identity.json',identity)
    except BaseException as error:
        state.update(state='failed',error=dict(type=type(error).__name__,message=str(error)));_write(journal,state);raise
    return dict(destination=str(destination),bundle_identity_sha256=sha(destination/'bundle_identity.json'),
                recipe_sha256=expected_sha256,copied_files=len(state['copied_files']))

def open_bundle(destination,*,expected_identity_sha256):
    """Validate supplied bundle identity before returning paths; executes no code."""
    destination=Path(destination).resolve();_digest(expected_identity_sha256)
    raw=(destination/'bundle_identity.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_identity_sha256:raise ValueError('Input bundle identity SHA256 mismatch')
    identity=_json(raw)
    if (identity.get('schema')!=1 or type(identity.get('schema')) is not int
            or identity.get('kind')!='b3112.regeneration_input_bundle' or identity.get('state')!='complete'
            or identity.get('root')!='source' or identity.get('inputs')!='retained_inputs'
            or identity.get('engineering_approval')!='not_evaluated'):raise ValueError('Unsupported/incomplete input bundle')
    options=dict(recipe_path=destination/'recipe.json',expected_sha256=identity['recipe_sha256'],
                 root=destination/'source',inputs=destination/'retained_inputs')
    preflight(**options)
    return options
