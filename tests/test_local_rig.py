import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

from backend.database import StudioDatabase
from backend.rig_assets import inspect_rig
from rig_fixture import neutral_rig_zip


class RigTests(unittest.TestCase):
    def test_valid_rig_has_reviewable_composite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rig.zip"
            expected = neutral_rig_zip(path)
            manifest, preview = inspect_rig(path, make_preview=True)
            self.assertEqual(manifest, expected)
            with Image.open(io.BytesIO(preview)) as image:
                self.assertEqual(image.size, (128, 192))
                self.assertIsNotNone(image.getbbox())

    def test_rejects_traversal_even_when_zip_contains_valid_art(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rig.zip"
            neutral_rig_zip(path)
            with zipfile.ZipFile(path, "a") as archive:
                archive.writestr("../escape.png", b"bad")
            with self.assertRaisesRegex(ValueError, "unsafe path"):
                inspect_rig(path)

    def test_rig_approval_tracks_character_and_archive_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = StudioDatabase(root / "studio.sqlite3")
            reference = root / "reference.png"
            Image.new("RGB", (256, 256), "gray").save(reference)
            asset = db.add_asset("neutral", "image", "character", reference)
            db.set_character_reference("monu_v1", asset["id"])
            db.approve_character("monu_v1", asset["sha256"])
            path = root / "rig.zip"
            manifest = neutral_rig_zip(path)
            rig = db.add_character_rig("monu_v1", "neutral test", path, manifest)
            with self.assertRaisesRegex(ValueError, "approve"):
                db.require_approved_rig(rig["id"])
            db.approve_character_rig(rig["id"], rig["sha256"])
            self.assertEqual(db.require_approved_rig(rig["id"])["id"], rig["id"])
            with path.open("ab") as out:
                out.write(b"modified")
            with self.assertRaisesRegex(ValueError, "changed"):
                db.require_approved_rig(rig["id"])


if __name__ == "__main__":
    unittest.main()
