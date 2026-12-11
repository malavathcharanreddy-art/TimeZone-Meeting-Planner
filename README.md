# Time Zone Meeting Planner

Python Hackathon - A.Y. 2026-27. Built with Python + NiceGUI (no HTML/CSS/JS written).

## Features
- Add team members (name + city); the time zone is detected automatically (or typed manually, e.g. `Asia/Kolkata`)
- Live time zone comparison table (daylight saving time handled by `zoneinfo`)
- Common free hours across all time zones + ranked meeting suggestions
- Meeting schedule table (local date and time for each person)
- Save plans to `meeting_plans.json` and view / load / delete them later
- Download `.ics` calendar invites (Google Calendar, Outlook, Apple Calendar)

## Install
    python -m venv venv
    venv\Scripts\activate          (Windows)   |   source venv/bin/activate   (Mac/Linux)
    pip install -r requirements.txt

## Run
    python main.py
Open http://localhost:8080 (it opens automatically).

## Files
| File | Purpose |
|------|---------|
| main.py | NiceGUI interface |
| timezone_utils.py | city -> time zone lookup, conversion, formatting |
| meeting_planner.py | overlap of working hours, slot ranking, schedule rows |
| storage.py | JSON save / load / delete |
| calendar_invite.py | builds the `.ics` text |

## How the overlap works (for your viva)
1. Each member's working hours (local) are converted to UTC time ranges using `zoneinfo`.
2. The ranges of all members are intersected - what is left is when everyone is free.
3. The overlap is cut into 30-minute start times, ranked by comfort (not too early/late) and closeness to each person's mid-day.
