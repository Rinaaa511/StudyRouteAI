from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).parent / "data" / "site_data.json"


def load_data() -> dict[str, Any]:
    with DATA_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


SITE_DATA = load_data()


def normalize(text: str) -> str:
    return text.strip().lower()


def find_program(query: str) -> dict[str, Any] | None:
    q = normalize(query)
    for program in SITE_DATA["programs"]:
        haystack = [program["name"].lower(), *[k.lower() for k in program["keywords"]]]
        if any(token in q for token in haystack):
            return program
    return None


def get_program_catalog_text() -> str:
    lines = []
    for program in SITE_DATA["programs"]:
        lines.append(f"- {program['name']}: {program['description']}")
    return "\n".join(lines)
