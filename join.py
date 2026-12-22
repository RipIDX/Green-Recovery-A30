"""Reassemble the original Green Linux ZIP without touching any device."""
import hashlib
from pathlib import Path
import tempfile

base = Path(__file__).resolve().parent
target = base / "GreenLinux-A30-dev03.zip"
expected = "1b3cc130e97ff7c2c1328381ff7e946d7cda4e71924fedbcae45ea9a011a2ed0"
if target.exists():
    raise SystemExit(f"File already exists: {target}")
digest = hashlib.sha256()
with tempfile.TemporaryDirectory(dir=base) as tmp:
    path = Path(tmp) / "archive"
    with path.open("wb") as out:
        for i in range(1, 9):
            part = base / f"{target.name}.{i:03}"
            print(part.name)
            with part.open("rb") as src:
                for block in iter(lambda: src.read(1024 * 1024), b""):
                    out.write(block)
                    digest.update(block)
    if digest.hexdigest() != expected:
        raise SystemExit("SHA-256 mismatch. Download all eight original parts.")
    path.rename(target)
print("Verified. Extract", target)
