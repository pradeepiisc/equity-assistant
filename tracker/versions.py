"""
Which rules, prompt and code made a call. Every agent has a RULE_VERSION and a PROMPT_VERSION (bumped by hand when its
rules or prompt change on purpose) and a code sha: sha-256 of its module source files plus its section of the settings,
taken when this module is first imported. A sha that changes while both versions stay the same means the code was edited
without a version bump (as on 30 Nov 2026, when zones.py changed mid-session); the review (review.py) flags it.

`ledger.record` stamps proposals and `pm.persist` stamps decisions with rule_version, prompt_version, code_sha and model
(the model the agent's model step was set to use; NULL for rule-only agents, and for a zone call the rule made alone).

Shadow candidates are agents named `<agent>~<cand>` (source 'shadow'); they carry their base agent's stamps.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Bump RULE_VERSION when an agent's rules change on purpose and PROMPT_VERSION when its prompt does.
AGENTS: dict[str, dict] = {
    "zone": {"RULE_VERSION": "zone-r1", "PROMPT_VERSION": "zone-p1", "files": ("tracker/zones.py", "tracker/zones_stats.json"),
             "config": "zones", "model": True},
    "swing": {"RULE_VERSION": "swing-r1", "PROMPT_VERSION": None, "files": ("swing/live.py", "swing/engine.py"),
              "config": None, "model": False},
    "pm": {"RULE_VERSION": "pm-r1", "PROMPT_VERSION": "pm-p1", "files": ("tracker/pm.py",), "config": "pm", "model": True},
    "thesis": {"RULE_VERSION": "thesis-r1", "PROMPT_VERSION": "thesis-p1", "files": ("tracker/thesis.py",),
               "config": "thesis", "model": True},
    "conviction": {"RULE_VERSION": "conviction-r1", "PROMPT_VERSION": None, "files": ("tracker/conviction.py",),
                   "config": "conviction", "model": False},
    "alloc": {"RULE_VERSION": "alloc-r2", "PROMPT_VERSION": None, "files": ("tracker/allocation.py", "tracker/developments.py"),
              "config": "allocation", "model": False},
    "manual": {"RULE_VERSION": "manual-r1", "PROMPT_VERSION": None, "files": ("tracker/conviction.py",),
               "config": None, "model": False},
}
COLUMNS = (("rule_version", "TEXT"), ("prompt_version", "TEXT"), ("code_sha", "TEXT"), ("model", "TEXT"))


def _settings() -> dict:
    try:
        from .config import load_settings
        return load_settings()
    except Exception:
        return {}


def _model_name(settings: dict) -> str | None:
    llm = settings.get("llm") or {}
    if not llm.get("enabled", True):
        return None
    name = llm.get("client")
    try:
        from llm.client import get_model_name
        return get_model_name(name) or name
    except Exception:
        return name


def code_sha(agent: str, settings: dict | None = None) -> str | None:
    spec = AGENTS.get(base(agent))
    if not spec:
        return None
    h = hashlib.sha256()
    for f in spec["files"]:
        p = ROOT / f
        h.update(f.encode())
        h.update(p.read_bytes() if p.exists() else b"<missing>")
    if spec["config"]:
        cfg = (settings if settings is not None else _settings()).get(spec["config"])
        h.update(json.dumps(cfg, sort_keys=True, default=str).encode())
    return h.hexdigest()[:12]


def base(agent: str) -> str:
    return agent.split("~", 1)[0]


def current(settings: dict | None = None) -> dict[str, dict]:
    """{agent: {rule_version, prompt_version, code_sha, model}} for every agent, from the files on disk now."""
    s = _settings() if settings is None else settings
    model = _model_name(s)
    return {a: {"rule_version": v["RULE_VERSION"], "prompt_version": v["PROMPT_VERSION"], "code_sha": code_sha(a, s),
                "model": model if v["model"] else None} for a, v in AGENTS.items()}


try:                                       # taken once per process, close to when the agents' modules are loaded
    STAMPS = current()
except Exception:                          # never break the caller's import
    STAMPS = {}


def ensure_columns(conn: sqlite3.Connection, table: str) -> None:
    """Add the nullable stamp columns to `table` (proposals or decisions) when missing."""
    have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    for col, typ in COLUMNS:
        if col not in have:
            try:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
            except sqlite3.OperationalError as exc:
                if "duplicate column" not in str(exc):
                    raise


def stamp(conn: sqlite3.Connection, table: str, rowid: int | None, agent: str, evidence: dict | None = None) -> None:
    """Write the agent's stamps on one new row. A zone call the rule made alone (no AI) gets no model. Never raises."""
    try:
        st = STAMPS.get(base(agent))
        if not st or rowid is None:
            return
        model = st["model"]
        if base(agent) == "zone" and not (evidence or {}).get("ai"):
            model = None
        conn.execute(f"UPDATE {table} SET rule_version=?, prompt_version=?, code_sha=?, model=? WHERE id=?",
                     (st["rule_version"], st["prompt_version"], st["code_sha"], model, rowid))
    except Exception:
        pass
