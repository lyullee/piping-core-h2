"""Verify the reviewed public source inventory and reject unlisted content."""

import hashlib
import json
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "PUBLIC_MANIFEST.json"


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(root=ROOT):
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf8"))
    expected = manifest["files"]
    for name, details in expected.items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative) != name or ":" in name or "\\" in name:
            raise ValueError(f"Unsafe manifest path: {name}")
        path = root / name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Unsafe or missing public file: {name}")
        if file_sha256(path) != details["sha256"]:
            raise ValueError(f"Public file changed: {name}")

    pending = [root]
    current = set()
    while pending:
        folder = pending.pop()
        for item in folder.iterdir():
            if item.is_symlink() or item.is_junction():
                raise ValueError(f"Link in public source: {item.relative_to(root)}")
            if item.is_dir():
                if item.name == "__pycache__" or folder == root and item.name in {".git", "dist", ".venv"}:
                    continue
                pending.append(item)
            elif item.is_file():
                current.add(item.relative_to(root).as_posix())
    if current != {*expected, MANIFEST}:
        raise ValueError(f"Unexpected inventory entries: {sorted(current.symmetric_difference({*expected, MANIFEST}))}")
    return {"files": len(current), "manifest_sha256": file_sha256(root / MANIFEST)}


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
