"""Small persistent recipes for faster, repeatable Windows UI workflows."""
from __future__ import annotations

import json
import re
from pathlib import Path


_ROOT = Path(__file__).resolve().parents[1]
_RECIPES_PATH = _ROOT / "assistant_memory" / "ui_workflow_recipes.json"


def relevant_workflow_memory(request: str) -> str:
    """Return a saved browser-search recipe only for matching requests."""
    text = str(request or "")
    is_browser_task = bool(re.search(r"\b(brave|browser|google|chrome|edge|firefox)\b", text, re.I))
    is_search_task = bool(re.search(r"\b(search|look\s+up|find|first\s+(?:webpage|website|result))\b", text, re.I))
    if not (is_browser_task and is_search_task):
        return ""

    try:
        data = json.loads(_RECIPES_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    recipes = data.get("recipes", []) if isinstance(data, dict) else []
    for recipe in recipes:
        if not isinstance(recipe, dict) or recipe.get("id") != "google_search_open_first_result":
            continue
        steps = recipe.get("steps")
        if not isinstance(steps, list) or not steps:
            return ""
        status = "verified" if recipe.get("verified") else "saved"
        return (
            f"Reusable local browser workflow ({status}; version {recipe.get('version', 1)}):\n"
            + "\n".join(f"{index}. {str(step).strip()}" for index, step in enumerate(steps, 1))
        )
    return ""
