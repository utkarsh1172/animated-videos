"""Windows TLS fallback for machines where Python certificate validation fails."""

from pathlib import Path
import hashlib
import subprocess
import json
import sys
import re

directory = Path(".wheels")
directory.mkdir(exist_ok=True)
for row in Path(sys.argv[1]).read_text().splitlines():
    package, *hashes = row.split()
    name, v = package.split("==")
    files = json.loads(
        subprocess.check_output(
            [
                "curl.exe",
                "-fsSL",
                "--retry",
                "3",
                f"https://pypi.org/pypi/{name}/{v}/json",
            ]
        )
    )["urls"]
    for f in files:
        file = directory / f["filename"]
        if not re.search(
            r"-(cp311-cp311|cp3(?:[7-9]|10|11)-abi3|py3-none|py2.py3-none)-(win_amd64|any)\.whl$",
            file.name,
        ):
            continue
        if "--hash=sha256:" + f["digests"]["sha256"] not in hashes:
            continue
        if not file.exists():
            subprocess.run(
                ["curl.exe", "-fsSL", "--retry", "3", f["url"], "-o", str(file)],
                check=True,
            )
        with file.open("rb") as stream:
            if (
                hashlib.file_digest(stream, "sha256").hexdigest()
                != f["digests"]["sha256"]
            ):
                raise ValueError(file)
        break
    else:
        raise ValueError("No compatible pinned wheel for " + name)
