from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"

TASKS_FILE = DATA_DIR / "tasks.json"
KB_FILE = DATA_DIR / "kb.json"
AUDIT_FILE = DATA_DIR / "audit.jsonl"
CONFIRM_FILE = DATA_DIR / "confirmations.jsonl"

DEFAULT_MODEL = "qwen3.5:4b"
DEFAULT_OLLAMA_BASE = "http://127.0.0.1:11434"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_tasks() -> dict:
    return load_json(TASKS_FILE)


def load_kb() -> dict:
    return load_json(KB_FILE)
