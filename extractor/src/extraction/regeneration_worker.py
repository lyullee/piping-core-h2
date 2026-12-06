"""One isolated driver step with observed reads/writes and a best-effort guard.

This is an accidental-write guard for trusted pinned local Python generators,
not a security sandbox for arbitrary code or native libraries.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import hashlib, io, json, os, runpy, sqlite3, sys, tempfile, time, traceback
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from urllib.parse import urlparse, parse_qs
from urllib.request import url2pathname

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    root, data, scratch, report = map(lambda value: Path(value).resolve(), sys.argv[1:5])
    module = sys.argv[5]
    arguments = sys.argv[6:]
    if not data.is_dir() or not scratch.is_dir() or report.exists() or (not report.parent.is_dir()):
        raise ValueError('Invalid fresh worker paths')
    sys.path[:0] = [str(root), str(root / 'extraction')]
    tempfile.tempdir = str(scratch)
    sys.dont_write_bytecode = True
    reads = set()
    writes = set()
    blocked = []
    staging = data / 'staging.sqlite'
    before = sha(staging) if staging.exists() else None

    def path(value):
        return Path(os.fsdecode(value)).resolve() if isinstance(value, (str, bytes, os.PathLike)) else None

    def write(value):
        target = path(value)
        if target is None:
            return
        if not (target.is_relative_to(data) or target.is_relative_to(scratch) or target == report):
            blocked.append(str(target))
            raise PermissionError('Regeneration blocked write outside candidate data/temp/report')
        if target == staging and before is not None:
            raise PermissionError('Regeneration raw staging is immutable')
        writes.add(str(target))

    def audit(event, args):
        if event == 'open':
            target = path(args[0])
            mode, flags = args[1:]
            if target is None:
                return
            if isinstance(mode, str) and any((letter in mode for letter in 'wax+')) or flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                write(target)
            else:
                reads.add(str(target))
        elif event in ('os.mkdir', 'os.remove', 'os.rmdir'):
            write(args[0])
        elif event == 'os.rename':
            write(args[0])
            write(args[1])
        elif event == 'sqlite3.connect':
            value = str(args[0])
            if value == ':memory:':
                return
            if value.startswith('file:'):
                parsed = urlparse(value)
                target = path(url2pathname(parsed.path))
                readonly = parse_qs(parsed.query).get('mode') == ['ro']
            else:
                target = path(value)
                readonly = False
            if readonly:
                reads.add(str(target))
            else:
                write(target)
    sys.addaudithook(audit)
    start = time.monotonic()
    failure = None
    exit_code = 0
    console = io.StringIO()
    sys.argv = [module, *arguments]
    try:
        with redirect_stdout(console), redirect_stderr(console):
            runpy.run_module(module, run_name='__main__')
    except BaseException as error:
        if not isinstance(error, SystemExit) or error.code not in (_piping_reference_rc3('rc3:extraction.regeneration_worker:48:66'), None):
            exit_code = 1
            failure = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    after = sha(staging) if staging.exists() else None
    if before is not None and before != after:
        exit_code = 1
        failure = dict(type='RawStagingChanged', message='Raw staging digest changed')
    if blocked:
        exit_code = 1
    result = dict(module=module, arguments=arguments, exit_code=exit_code, failure=failure, console=console.getvalue(), elapsed_seconds=round(time.monotonic() - start, 3), read_files=sorted(reads), written_files=sorted(writes), blocked_external_writes=blocked, staging_before_sha256=before, staging_after_sha256=after, produced_files={str(Path(name).relative_to(data)): sha(Path(name)) for name in sorted(writes) if Path(name).is_file() and Path(name).is_relative_to(data)})
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    raise SystemExit(exit_code)
if __name__ == '__main__':
    main()
