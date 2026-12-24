"""Local projects, reference approvals, and persistent generation jobs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from .catalog import BIRD_PROJECT, BIRD_SHOTS, CHARACTERS, DEMO_PROJECT, DEMO_SHOTS, load_storybook_test_shot
from .animation_schema import AnimationPlan
from .h3 import fingerprint

ROOT = Path(__file__).resolve().parent.parent


def now():
    return int(time.time())


def stable_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def shot_revision(data):
    return hashlib.sha256(stable_json(data).encode()).hexdigest()


def confirmation_text(project_id, shot_id, request, estimated_cents, new_take=False):
    """Bind consent to the full reviewed request, including references and model."""
    review = hashlib.sha256(stable_json([project_id, shot_id, request, estimated_cents, new_take]).encode()).hexdigest()[:12]
    return f"GENERATE {shot_id} ${estimated_cents / 100:.2f} {review}"


class StudioDatabase:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or ROOT / "data/studio.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def initialize(self):
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS characters (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
                    personality TEXT NOT NULL, asset_id TEXT, approved_sha256 TEXT
                );
                CREATE TABLE IF NOT EXISTS assets (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL,
                    purpose TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL,
                    approved INTEGER NOT NULL DEFAULT 0, metadata_json TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY, data_json TEXT NOT NULL, created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS shots (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    ordinal INTEGER NOT NULL, data_json TEXT NOT NULL, selected_job_id TEXT,
                    UNIQUE(project_id, ordinal)
                );
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    shot_id TEXT NOT NULL REFERENCES shots(id), request_hash TEXT NOT NULL UNIQUE,
                    request_json TEXT NOT NULL, state TEXT NOT NULL, remote_task_id TEXT,
                    estimated_cents INTEGER NOT NULL, usage_json TEXT, output_path TEXT,
                    error TEXT, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS continuity (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    entry TEXT NOT NULL, created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS series_notes (
                    id TEXT PRIMARY KEY, series_id TEXT NOT NULL, category TEXT NOT NULL,
                    entry TEXT NOT NULL, created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS job_reviews (
                    job_id TEXT PRIMARY KEY REFERENCES jobs(id), clip_sha256 TEXT NOT NULL,
                    notes TEXT NOT NULL, reviewed_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS animation_plans (
                    shot_id TEXT PRIMARY KEY REFERENCES shots(id), project_id TEXT NOT NULL REFERENCES projects(id),
                    source_revision TEXT NOT NULL, data_json TEXT NOT NULL, updated_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS character_rigs (
                    id TEXT PRIMARY KEY, character_id TEXT NOT NULL REFERENCES characters(id),
                    name TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL,
                    reference_sha256 TEXT NOT NULL, approved_sha256 TEXT, manifest_json TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS shot_audio (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    shot_id TEXT NOT NULL REFERENCES shots(id), asset_id TEXT NOT NULL REFERENCES assets(id),
                    role TEXT NOT NULL, start_offset REAL NOT NULL, duration REAL NOT NULL,
                    source_revision TEXT NOT NULL, asset_sha256 TEXT NOT NULL,
                    created_at INTEGER NOT NULL, UNIQUE(shot_id,role)
                );
            """)
            for char in CHARACTERS:
                db.execute("INSERT OR IGNORE INTO characters(id,name,description,personality) VALUES (?,?,?,?)",
                           (char["id"], char["name"], char["description"], char["personality"]))
            monu = CHARACTERS[0]
            # Monu's identity is managed by the draft manifest. Never rewrite a reviewed identity.
            db.execute("UPDATE characters SET description=?,personality=? WHERE id=? AND approved_sha256 IS NULL",
                       (monu["description"], monu["personality"], monu["id"]))
            self._seed_project(db, "demo_mystery_box", DEMO_PROJECT, DEMO_SHOTS)
            windmill = {"title": "Monu and the paper windmill", "idea": "A short animation test.",
                        "genre": "Adventure", "language": "Hindi", "audience": "Family",
                        "style_id": "monu_storybook_v1", "ratio": "16:9", "fps": 24,
                        "continuity": "Use the approved Monu and environment references."}
            self._seed_project(db, "storybook_test", windmill, [load_storybook_test_shot()])
            self._seed_project(db, "monu_bird_pilot_v2", BIRD_PROJECT, BIRD_SHOTS)

    def _seed_project(self, db, project_id, data, shots):
        inserted = db.execute("INSERT OR IGNORE INTO projects VALUES (?,?,?,?)",
                              (project_id, stable_json(data), now(), now())).rowcount
        if inserted:
            for index, shot in enumerate(shots, start=1):
                self._put_shot(db, project_id, index, shot, f"{project_id}_{index}")

    @staticmethod
    def _put_shot(db, project_id, ordinal, data, shot_id=None):
        shot_id = shot_id or uuid.uuid4().hex
        db.execute("INSERT INTO shots(id,project_id,ordinal,data_json) VALUES (?,?,?,?)",
                   (shot_id, project_id, ordinal, stable_json(data)))
        return shot_id

    def characters(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM characters ORDER BY rowid")]

    def character(self, character_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM characters WHERE id=?", (character_id,)).fetchone()
            if not row:
                raise KeyError("Character not found.")
            return dict(row)

    def edit_supporting_character(self, character_id, description, personality):
        if character_id == "monu_v1":
            raise ValueError("Monu's permanent identity is managed in character.json and requires a new review when changed.")
        if not description.strip() or len(description) > 3000 or len(personality) > 1000:
            raise ValueError("Enter a character description of up to 3,000 characters.")
        with self.connect() as db:
            changed = db.execute("UPDATE characters SET description=?,personality=?,approved_sha256=NULL WHERE id=?",
                                 (description.strip(), personality.strip(), character_id)).rowcount
            if not changed:
                raise KeyError("Character not found.")
        return self.character(character_id)

    def set_character_reference(self, character_id, asset_id):
        asset = self.asset(asset_id)
        if asset["kind"] != "image" or asset["purpose"] != "character":
            raise ValueError("A character reference must be a character image.")
        with self.connect() as db:
            changed = db.execute("UPDATE characters SET asset_id=?, approved_sha256=NULL WHERE id=?",
                                 (asset_id, character_id)).rowcount
            if not changed:
                raise KeyError("Character not found.")

    def approve_character(self, character_id, expected_sha256):
        char = self.character(character_id)
        if not char["asset_id"]:
            raise ValueError("Choose a reference image before approving this character.")
        asset = self.asset(char["asset_id"])
        self._require_unchanged(asset, expected_sha256)
        with self.connect() as db:
            db.execute("UPDATE characters SET approved_sha256=? WHERE id=?", (expected_sha256, character_id))
            db.execute("UPDATE assets SET approved=1 WHERE id=?", (asset["id"],))

    def clear_character_approval(self, character_id):
        with self.connect() as db:
            db.execute("UPDATE characters SET approved_sha256=NULL WHERE id=?", (character_id,))

    @staticmethod
    def _require_unchanged(asset, expected_sha256=None):
        path = Path(asset["path"])
        if not path.is_file() or fingerprint(path) != asset["sha256"] or (expected_sha256 and expected_sha256 != asset["sha256"]):
            raise ValueError("The reference changed or is missing; review and upload it again.")

    def add_asset(self, name, kind, purpose, path, metadata=None):
        path = Path(path).resolve(strict=True)
        if kind not in {"image", "video", "audio"} or purpose not in {"character", "environment", "sprite", "reference", "dialogue"}:
            raise ValueError("Unsupported asset type or purpose.")
        asset_id = uuid.uuid4().hex
        digest = fingerprint(path)
        with self.connect() as db:
            db.execute("INSERT INTO assets VALUES (?,?,?,?,?,?,0,?,?)",
                       (asset_id, name, kind, purpose, str(path), digest, stable_json(metadata or {}), now()))
        return self.asset(asset_id)

    def assets(self):
        with self.connect() as db:
            return [self._asset_dict(row) for row in db.execute("SELECT * FROM assets ORDER BY created_at DESC")]

    @staticmethod
    def _asset_dict(row):
        item = dict(row)
        item["metadata"] = json.loads(item.pop("metadata_json"))
        return item

    def asset(self, asset_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM assets WHERE id=?", (asset_id,)).fetchone()
            if not row:
                raise KeyError("Asset not found.")
            return self._asset_dict(row)

    def approve_asset(self, asset_id, expected_sha256):
        asset = self.asset(asset_id)
        self._require_unchanged(asset, expected_sha256)
        with self.connect() as db:
            db.execute("UPDATE assets SET approved=1 WHERE id=?", (asset_id,))

    def add_character_rig(self, character_id, name, path, manifest):
        character = self.character(character_id)
        if character_id != "monu_v1" or not character["asset_id"] or not character["approved_sha256"]:
            raise ValueError("Approve Monu's character sheet before importing a rig.")
        self._require_unchanged(self.asset(character["asset_id"]), character["approved_sha256"])
        path = Path(path).resolve(strict=True)
        rig_id = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO character_rigs VALUES (?,?,?,?,?,?,NULL,?,?)",
                       (rig_id, character_id, name[:160], str(path), fingerprint(path),
                        character["approved_sha256"], stable_json(manifest), now()))
        return self.character_rig(rig_id)

    def character_rig(self, rig_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM character_rigs WHERE id=?", (rig_id,)).fetchone()
        if not row:
            raise KeyError("Character rig not found.")
        item = dict(row)
        item["manifest"] = json.loads(item.pop("manifest_json"))
        return item

    def character_rigs(self, character_id="monu_v1"):
        with self.connect() as db:
            rows = db.execute("SELECT id FROM character_rigs WHERE character_id=? ORDER BY created_at DESC, id",
                              (character_id,)).fetchall()
        return [self.character_rig(row["id"]) for row in rows]

    def approve_character_rig(self, rig_id, expected_sha256):
        rig = self.character_rig(rig_id)
        character = self.character(rig["character_id"])
        if not character["approved_sha256"] or character["approved_sha256"] != rig["reference_sha256"]:
            raise ValueError("The approved character sheet changed; import a matching rig.")
        self._require_unchanged(self.asset(character["asset_id"]), character["approved_sha256"])
        self._require_unchanged(rig, expected_sha256)
        with self.connect() as db:
            db.execute("UPDATE character_rigs SET approved_sha256=? WHERE id=?", (expected_sha256, rig_id))
        return self.character_rig(rig_id)

    def require_approved_rig(self, rig_id):
        rig = self.character_rig(rig_id)
        character = self.character(rig["character_id"])
        if not rig["approved_sha256"] or rig["approved_sha256"] != rig["sha256"]:
            raise ValueError("Review and approve the layered character rig before rendering.")
        if not character["approved_sha256"] or character["approved_sha256"] != rig["reference_sha256"]:
            raise ValueError("The approved character sheet changed; review a matching rig.")
        self._require_unchanged(self.asset(character["asset_id"]), character["approved_sha256"])
        self._require_unchanged(rig, rig["approved_sha256"])
        return rig

    def shot_audio(self, project_id):
        project = self.project(project_id)
        revisions = {shot["id"]: shot["revision"] for shot in project["shots"]}
        with self.connect() as db:
            rows = db.execute(
                """SELECT shot_audio.*,assets.name FROM shot_audio JOIN assets ON assets.id=shot_audio.asset_id
                   WHERE shot_audio.project_id=? ORDER BY shot_audio.created_at,shot_audio.id""", (project_id,)).fetchall()
        return [{**dict(row), "stale": revisions.get(row["shot_id"]) != row["source_revision"]} for row in rows]

    def set_shot_audio(self, project_id, shot_id, asset_id, role, start_offset, duration, expected_revision=None):
        import math
        if role not in {"narration", "dialogue", "effect", "music"} or not math.isfinite(start_offset) or not math.isfinite(duration) or start_offset < 0 or duration <= 0:
            raise ValueError("Choose a valid audio role, start time and duration.")
        asset = self.asset(asset_id)
        if asset["kind"] != "audio" or asset["purpose"] != "dialogue":
            raise ValueError("Choose an uploaded narration or dialogue recording.")
        self._require_unchanged(asset)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data_json FROM shots WHERE id=? AND project_id=?", (shot_id, project_id)).fetchone()
            if not row:
                raise KeyError("Shot not found.")
            shot = json.loads(row["data_json"])
            if expected_revision is not None and shot_revision(shot) != expected_revision:
                raise ValueError("The shot changed while the voice was generated. Review the recording before assigning it.")
            if start_offset + duration > shot["duration"] + 0.001:
                raise ValueError("The recording is longer than the remaining shot. Choose a shorter recording or extend the shot.")
            db.execute(
                """INSERT INTO shot_audio VALUES (?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(shot_id,role) DO UPDATE SET id=excluded.id,asset_id=excluded.asset_id,
                   start_offset=excluded.start_offset,duration=excluded.duration,source_revision=excluded.source_revision,
                   asset_sha256=excluded.asset_sha256,created_at=excluded.created_at""",
                (uuid.uuid4().hex, project_id, shot_id, asset_id, role, start_offset, duration,
                 shot_revision(shot), asset["sha256"], now()))
        return self.shot_audio(project_id)

    def remove_shot_audio(self, project_id, track_id):
        with self.connect() as db:
            changed = db.execute("DELETE FROM shot_audio WHERE id=? AND project_id=?", (track_id, project_id)).rowcount
            if not changed:
                raise KeyError("Audio track not found.")
        return self.shot_audio(project_id)

    def projects(self):
        with self.connect() as db:
            rows = db.execute("SELECT * FROM projects ORDER BY updated_at DESC, id").fetchall()
        return [{"id": row["id"], **json.loads(row["data_json"]), "updated_at": row["updated_at"]} for row in rows]

    def project(self, project_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
            if not row:
                raise KeyError("Project not found.")
            shots = db.execute("SELECT * FROM shots WHERE project_id=? ORDER BY ordinal", (project_id,)).fetchall()
        return {"id": row["id"], "series_id": "monu_series", **json.loads(row["data_json"]),
                "shots": [{**json.loads(s["data_json"]), "id": s["id"], "ordinal": s["ordinal"],
                           "revision": shot_revision(json.loads(s["data_json"])),
                           "selected_job_id": s["selected_job_id"]} for s in shots]}

    def shot_revision(self, project_id, shot_id):
        with self.connect() as db:
            row = db.execute("SELECT data_json FROM shots WHERE id=? AND project_id=?", (shot_id, project_id)).fetchone()
        if not row:
            raise KeyError("Shot not found.")
        return shot_revision(json.loads(row["data_json"]))

    def animation_plan(self, project_id, shot_id):
        revision = self.shot_revision(project_id, shot_id)
        with self.connect() as db:
            row = db.execute("SELECT * FROM animation_plans WHERE shot_id=? AND project_id=?", (shot_id, project_id)).fetchone()
        if not row:
            return {"plan": None, "stale": False, "source_revision": revision}
        return {"plan": json.loads(row["data_json"]), "stale": row["source_revision"] != revision,
                "source_revision": row["source_revision"]}

    def save_animation_plan(self, project_id, shot_id, revision, plan):
        plan = AnimationPlan.model_validate(plan)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            shot = db.execute("SELECT data_json FROM shots WHERE id=? AND project_id=?", (shot_id, project_id)).fetchone()
            if not shot:
                raise KeyError("Shot not found.")
            data = json.loads(shot["data_json"])
            if revision != shot_revision(data):
                raise ValueError("The shot changed; review and rebuild its motion plan.")
            if plan.shot_id != shot_id or plan.duration_seconds != data["duration"]:
                raise ValueError("Motion plan shot and duration must match the storyboard.")
            allowed_characters = set(data.get("character_ids", ["monu_v1"]))
            if {c.character_id for c in plan.characters} != allowed_characters:
                raise ValueError("Motion plan characters must match the storyboard selection.")
            db.execute("INSERT OR REPLACE INTO animation_plans VALUES (?,?,?,?,?)",
                       (shot_id, project_id, revision, stable_json(plan.model_dump(mode="json")), now()))
        return self.animation_plan(project_id, shot_id)

    def create_project(self, data, shots):
        if not data.get("title", "").strip() or not shots:
            raise ValueError("A project needs a title and at least one shot.")
        project_id = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO projects VALUES (?,?,?,?)", (project_id, stable_json(data), now(), now()))
            for index, shot in enumerate(shots, 1):
                self._put_shot(db, project_id, index, shot)
        return self.project(project_id)

    def update_shot(self, project_id, shot_id, data):
        with self.connect() as db:
            changed = db.execute("UPDATE shots SET data_json=?, selected_job_id=NULL WHERE id=? AND project_id=?",
                                 (stable_json(data), shot_id, project_id)).rowcount
            if not changed:
                raise KeyError("Shot not found.")
            db.execute("UPDATE projects SET updated_at=? WHERE id=?", (now(), project_id))
        return self.project(project_id)

    def add_shot(self, project_id, data):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
                raise KeyError("Project not found.")
            ordinal = db.execute("SELECT COALESCE(MAX(ordinal),0)+1 FROM shots WHERE project_id=?", (project_id,)).fetchone()[0]
            self._put_shot(db, project_id, ordinal, data)
            db.execute("UPDATE projects SET updated_at=? WHERE id=?", (now(), project_id))
        return self.project(project_id)

    def move_shot(self, project_id, shot_id, direction):
        if direction not in (-1, 1):
            raise ValueError("Choose up or down.")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            shot = db.execute("SELECT ordinal FROM shots WHERE id=? AND project_id=?", (shot_id, project_id)).fetchone()
            if not shot:
                raise KeyError("Shot not found.")
            other = db.execute("SELECT id FROM shots WHERE project_id=? AND ordinal=?", (project_id, shot["ordinal"] + direction)).fetchone()
            if other:
                db.execute("UPDATE shots SET ordinal=0 WHERE id=?", (shot_id,))
                db.execute("UPDATE shots SET ordinal=? WHERE id=?", (shot["ordinal"], other["id"]))
                db.execute("UPDATE shots SET ordinal=? WHERE id=?", (shot["ordinal"] + direction, shot_id))
                db.execute("UPDATE projects SET updated_at=? WHERE id=?", (now(), project_id))
        return self.project(project_id)

    def notes(self, series_id="monu_series"):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM series_notes WHERE series_id=? ORDER BY created_at,id", (series_id,))]

    def add_note(self, category, entry, series_id="monu_series"):
        if category not in {"character", "relationship", "location", "event", "unresolved"} or not entry.strip() or len(entry) > 2000:
            raise ValueError("Choose a continuity category and enter a note of up to 2,000 characters.")
        with self.connect() as db:
            db.execute("INSERT INTO series_notes VALUES (?,?,?,?,?)", (uuid.uuid4().hex, series_id, category, entry.strip(), now()))
        return self.notes(series_id)

    def select_take(self, project_id, shot_id, job_id):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT j.state,j.request_json,j.output_path,s.data_json FROM jobs j
                               JOIN shots s ON s.id=j.shot_id WHERE j.id=? AND j.shot_id=? AND j.project_id=?""",
                             (job_id, shot_id, project_id)).fetchone()
            if not row:
                raise KeyError("Take not found for this shot.")
            if row["state"] != "completed" or not row["output_path"] or not Path(row["output_path"]).is_file():
                raise ValueError("Only completed, available clips can be selected.")
            if json.loads(row["request_json"]).get("source_revision") != shot_revision(json.loads(row["data_json"])):
                raise ValueError("This take was created for a different version of the shot.")
            db.execute("UPDATE shots SET selected_job_id=? WHERE id=?", (job_id, shot_id))
        return self.project(project_id)

    def approved_series_references(self, character_id, environment_asset_id, supporting_ids=None):
        ids = [character_id, *(supporting_ids or [])]
        if len(ids) != len(set(ids)) or len(ids) > 8:
            raise ValueError("Choose up to eight distinct characters, including Monu.")
        references = []
        for identity in ids:
            character = self.character(identity)
            if not character["asset_id"] or not character["approved_sha256"]:
                raise ValueError(f"Approve the character reference for {character['name']} before generating a series shot.")
            character_asset = self.asset(character["asset_id"])
            self._require_unchanged(character_asset, character["approved_sha256"])
            references.append({**character_asset, "kind": "image", "role": "reference_image", "purpose": f"{character['name']} character identity"})
        if not environment_asset_id:
            raise ValueError("Select an approved environment reference before generating a series shot.")
        environment = self.asset(environment_asset_id)
        if environment["purpose"] != "environment" or environment["kind"] != "image" or not environment["approved"]:
            raise ValueError("Select an approved environment image.")
        self._require_unchanged(environment)
        return [*references, {**environment, "kind": "image", "role": "reference_image", "purpose": "Environment and visual continuity"}]

    def reserve_job(self, project_id, shot_id, request, estimated_cents, maximum_cents, confirmation, new_take=False):
        if confirmation != confirmation_text(project_id, shot_id, request, estimated_cents, new_take):
            raise ValueError("The shot, settings or references changed. Run a new dry check and confirm its exact request.")
        token = uuid.uuid4().hex if new_take else "original"
        request_hash = hashlib.sha256(stable_json([project_id, shot_id, request, token]).encode()).hexdigest()
        job_id = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data_json FROM shots WHERE id=? AND project_id=?", (shot_id, project_id)).fetchone()
            if not row:
                raise KeyError("Shot not found.")
            if request.get("source_revision") and request["source_revision"] != shot_revision(json.loads(row["data_json"])):
                raise ValueError("The shot changed; run a new dry check before generating.")
            pending = db.execute("""SELECT 1 FROM jobs WHERE project_id=? AND shot_id=?
                                   AND state IN ('submission_unknown','submitted','processing','downloading','validating')""",
                                 (project_id, shot_id)).fetchone()
            if pending:
                raise ValueError("This shot has an unresolved generation. Resume or reconcile that job before another submission.")
            reserved = db.execute("SELECT COALESCE(SUM(estimated_cents),0) FROM jobs WHERE project_id=?", (project_id,)).fetchone()[0]
            if estimated_cents < 0 or reserved + estimated_cents > maximum_cents:
                raise ValueError("The project budget would be exceeded; prior attempts count.")
            try:
                db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,'submission_unknown',NULL,?,NULL,NULL,NULL,?,?)",
                           (job_id, project_id, shot_id, request_hash, stable_json(request), estimated_cents, now(), now()))
            except sqlite3.IntegrityError as exc:
                raise ValueError("Duplicate request blocked; use an explicit new take after review.") from exc
        return self.job(job_id)

    def import_local_clip(self, project_id, shot_id, revision, path, references):
        """Register a user-supplied silent clip without an external provider or charge."""
        job_id = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data_json FROM shots WHERE id=? AND project_id=?", (shot_id, project_id)).fetchone()
            if not row:
                raise KeyError("Shot not found.")
            shot = json.loads(row["data_json"])
            if shot_revision(shot) != revision:
                raise ValueError("The shot changed while the clip was uploaded; review and try again.")
            request = {"provider": "local_import", "source_revision": revision, "duration": shot["duration"],
                       "references": [{"sha256": r["sha256"], "purpose": r["purpose"]} for r in references]}
            request_hash = hashlib.sha256(("local_import:" + job_id).encode()).hexdigest()
            db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,'completed',NULL,0,NULL,?,NULL,?,?)",
                       (job_id, project_id, shot_id, request_hash, stable_json(request), str(path), now(), now()))
            db.execute("UPDATE shots SET selected_job_id=? WHERE id=? AND project_id=?", (job_id, shot_id, project_id))
        return self.job(job_id)

    def job(self, job_id):
        with self.connect() as db:
            row = db.execute("""SELECT jobs.*, r.clip_sha256 AS reviewed_sha256, r.notes AS review_notes,
                                r.reviewed_at FROM jobs LEFT JOIN job_reviews r ON r.job_id=jobs.id
                                WHERE jobs.id=?""", (job_id,)).fetchone()
            if not row:
                raise KeyError("Job not found.")
            return self._job_dict(row)

    @staticmethod
    def _job_dict(row):
        item = dict(row)
        item["request"] = json.loads(item.pop("request_json"))
        raw_usage = item.pop("usage_json")
        item["usage"] = json.loads(raw_usage) if raw_usage else None
        return item

    def jobs(self, project_id=None):
        with self.connect() as db:
            rows = db.execute("""SELECT jobs.*, r.clip_sha256 AS reviewed_sha256, r.notes AS review_notes,
                                 r.reviewed_at FROM jobs LEFT JOIN job_reviews r ON r.job_id=jobs.id
                                 WHERE (? IS NULL OR jobs.project_id=?) ORDER BY jobs.created_at DESC""",
                              (project_id, project_id)).fetchall()
        return [self._job_dict(row) for row in rows]

    def review_job(self, job_id, identity_checked, motion_checked, notes=""):
        if not identity_checked or not motion_checked or len(notes) > 2000:
            raise ValueError("Review the character identity and motion before approving the clip.")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            job = db.execute("SELECT state,output_path FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not job:
                raise KeyError("Job not found.")
            path = Path(job["output_path"] or "")
            if job["state"] != "completed" or not path.is_file():
                raise ValueError("Only an available completed clip can be reviewed.")
            db.execute("INSERT OR REPLACE INTO job_reviews VALUES (?,?,?,?)",
                       (job_id, fingerprint(path), notes.strip(), now()))
        return self.job(job_id)

    def update_job(self, job_id, *, state, remote_task_id=None, output_path=None, usage=None, error=None):
        allowed = {"submission_unknown", "submitted", "processing", "downloading", "validating", "completed", "failed", "cancelled"}
        if state not in allowed:
            raise ValueError("Unknown job state.")
        with self.connect() as db:
            changed = db.execute("""UPDATE jobs SET state=?, remote_task_id=COALESCE(?,remote_task_id),
                                  output_path=COALESCE(?,output_path), usage_json=COALESCE(?,usage_json),
                                  error=?, updated_at=? WHERE id=?""",
                                 (state, remote_task_id, output_path, stable_json(usage) if usage is not None else None,
                                  error, now(), job_id)).rowcount
            if not changed:
                raise KeyError("Job not found.")
            if state == "completed":
                job = db.execute("SELECT shot_id,request_json FROM jobs WHERE id=?", (job_id,)).fetchone()
                shot = db.execute("SELECT data_json FROM shots WHERE id=?", (job["shot_id"],)).fetchone()
                revision = json.loads(job["request_json"]).get("source_revision")
                if shot and revision and revision == shot_revision(json.loads(shot["data_json"])):
                    db.execute("UPDATE shots SET selected_job_id=? WHERE id=?", (job_id, job["shot_id"]))
        return self.job(job_id)
