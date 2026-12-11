"""
storage.py
----------
Saves and loads meeting plans in a simple JSON file (meeting_plans.json).

A "plan" is just a dictionary:
{
  "id": "...", "title": "...", "created_at": "...",
  "start_utc": "2026-12-14T09:00:00+00:00", "duration_min": 60,
  "members": [ {name, city, timezone, start_hour, end_hour}, ... ],
  "schedule": [ {name, city, timezone, local_date, local_time}, ... ]
}
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

PLANS_FILE = Path(__file__).parent / "meeting_plans.json"


def load_plans():
    """Return all saved plans (newest first). Missing/broken file -> []."""
    if not PLANS_FILE.exists():
        return []
    try:
        with open(PLANS_FILE, "r", encoding="utf-8") as f:
            plans = json.load(f)
        if not isinstance(plans, list):
            return []
    except (json.JSONDecodeError, OSError):
        return []
    return sorted(plans, key=lambda p: p.get("created_at", ""), reverse=True)


def _write_all(plans):
    with open(PLANS_FILE, "w", encoding="utf-8") as f:
        json.dump(plans, f, indent=2, ensure_ascii=False)


def save_plan(plan):
    """Add a plan to the JSON file. Gives it an id and timestamp. Returns the plan."""
    plan = dict(plan)
    plan["id"] = uuid.uuid4().hex[:10]
    plan["created_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    plans = load_plans()
    plans.append(plan)
    _write_all(plans)
    return plan


def delete_plan(plan_id):
    """Remove one plan by id."""
    plans = [p for p in load_plans() if p.get("id") != plan_id]
    _write_all(plans)


def clear_plans():
    """Remove every saved plan."""
    _write_all([])
