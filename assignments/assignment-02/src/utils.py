"""Small shared helpers: slugify, file hashing, and the processing manifest
that makes Phase 1 re-runnable without redoing work."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return re.sub(r"-+", "-", text).strip("-") or "untitled"


# --------------------------------------------------------------------------
# Skill normalization — shared by Phase 2 (resume gap analysis) and Phase 3
# (fit scoring), so "does this posting's skill appear on the resume" is
# computed identically in both places instead of two slightly-different
# copies drifting apart.
# --------------------------------------------------------------------------

# Keys and values are already normalized (lowercase). Not exhaustive by design —
# false negatives (missed match) are safer here than false positives.
SKILL_ALIASES: dict[str, str] = {
    "js": "javascript",
    "ts": "typescript",
    "node": "node.js",
    "nodejs": "node.js",
    "reactjs": "react",
    "react.js": "react",
    "postgres": "postgresql",
    "mongo": "mongodb",
    "k8s": "kubernetes",
    "aws": "amazon web services",
    "gcp": "google cloud platform",
    "ci/cd": "cicd",
    "restful apis": "rest apis",
    "rest api": "rest apis",
}


def normalize_skill(skill: str) -> str:
    key = skill.strip().lower()
    key = re.sub(r"[^a-z0-9./+#\s]", "", key)
    key = re.sub(r"\s+", " ", key).strip()
    return SKILL_ALIASES.get(key, key)


def skill_overlap(candidate_skills: list[str], target_skills: list[str]) -> tuple[list[str], list[str]]:
    """
    Compare two skill lists (already normalized-agnostic — pass raw display strings).
    Returns (matched, missing) using `target_skills`' display names, matched against
    `candidate_skills` via normalize_skill().
    """
    candidate_norm = {normalize_skill(s) for s in candidate_skills if s.strip()}
    matched, missing = [], []
    for skill in target_skills:
        if normalize_skill(skill) in candidate_norm:
            matched.append(skill)
        else:
            missing.append(skill)
    return matched, missing


def file_hash(path: str | Path) -> str:
    """Content hash used to detect if a source PDF changed since last processed."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


class Manifest:
    """
    Tracks which source PDFs have already been processed into which output
    JSON slug, keyed by content hash. Lets Phase 1 skip postings that
    haven't changed on re-run, per the assignment's re-runnable requirement.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._data: dict[str, dict] = {}
        if self.path.exists():
            self._data = json.loads(self.path.read_text())

    def already_processed(self, source_file: str, content_hash: str) -> str | None:
        entry = self._data.get(source_file)
        if entry and entry.get("hash") == content_hash:
            return entry.get("slug")
        return None

    def record(self, source_file: str, content_hash: str, slug: str) -> None:
        self._data[source_file] = {"hash": content_hash, "slug": slug}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._data, indent=2))
