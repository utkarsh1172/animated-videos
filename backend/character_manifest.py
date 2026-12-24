"""Keep Monu's portable manifest aligned with explicit character review."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from .h3 import fingerprint


def sync_monu_manifest(root: Path, asset: dict, approved: bool):
    folder = root / "assets/characters/monu_v1"
    manifest = folder / "character.json"
    if not manifest.is_file():
        raise ValueError("Monu's character.json is missing.")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if approved:
        source = Path(asset["path"])
        if not source.is_file() or fingerprint(source) != asset["sha256"]:
            raise ValueError("The reference changed before it could be saved.")
        dest = folder / f"approved-{asset['sha256'][:16]}{source.suffix.lower()}"
        if not dest.exists():
            temporary = dest.with_suffix(dest.suffix + ".part")
            try:
                shutil.copyfile(source, temporary)
                if fingerprint(temporary) != asset["sha256"]:
                    raise ValueError("Could not verify the copied character reference.")
                temporary.replace(dest)
            finally:
                temporary.unlink(missing_ok=True)
        elif fingerprint(dest) != asset["sha256"]:
            raise ValueError("The saved character reference has changed; review it again.")
        relative = dest.relative_to(root).as_posix()
        data.update(status="approved", approved=True, reference_sheet=relative,
                    reference_images=[{"path": relative, "sha256": asset["sha256"]}])
    else:
        data.update(status="draft_pending_review", approved=False, reference_sheet=None, reference_images=[])
    temporary = manifest.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(manifest)
