"""
main.py
-------
Time Zone Meeting Planner - the NiceGUI user interface.

Run with:   python main.py
Then open:  http://localhost:8080

All the "thinking" is done in the other files:
    timezone_utils.py  - time zone lookup and conversion (zoneinfo)
    meeting_planner.py - common free hours and the schedule table
    storage.py         - saving plans in meeting_plans.json
    calendar_invite.py - building the .ics calendar file
"""

import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from nicegui import ui

import calendar_invite
import meeting_planner
import storage
import timezone_utils as tz

# ---------------------------------------------------------------------------
# Shared application data (kept in memory while the app is running)
# ---------------------------------------------------------------------------
state = {
    "members": [],            # list of dicts: name, city, timezone, start_hour, end_hour
    "windows": [],            # common overlapping windows found by the planner
    "slots": [],              # suggested meeting start times (best first)
    "searched": False,        # True after the user pressed "Find best times"
    "start_utc": None,        # the chosen meeting start (aware datetime in UTC)
    "duration": 60,           # meeting length in minutes
    "title": "Team Sync",     # meeting title
}

HOUR_OPTIONS_START = {h: f"{h:02d}:00" for h in range(0, 24)}
HOUR_OPTIONS_END = {h: f"{h:02d}:00" for h in range(1, 25)}
DURATION_OPTIONS = {30: "30 minutes", 45: "45 minutes", 60: "1 hour",
                    90: "1.5 hours", 120: "2 hours"}

SAMPLE_TEAM = [
    {"name": "Asha", "city": "Hyderabad", "timezone": "Asia/Kolkata", "start_hour": 9, "end_hour": 18},
    {"name": "Tom", "city": "London", "timezone": "Europe/London", "start_hour": 9, "end_hour": 17},
    {"name": "Omar", "city": "Dubai", "timezone": "Asia/Dubai", "start_hour": 9, "end_hour": 18},
    {"name": "Mei", "city": "Singapore", "timezone": "Asia/Singapore", "start_hour": 8, "end_hour": 20},
]


def reset_results():
    """Forget old suggestions (called whenever the team changes)."""
    state["windows"], state["slots"] = [], []
    state["searched"] = False
    state["start_utc"] = None


def reference_zone():
    """The time zone used for 'dates' = the first team member's zone."""
    return state["members"][0]["timezone"] if state["members"] else "UTC"


def hours_text(member):
    return f"{member['start_hour']:02d}:00 - {member['end_hour']:02d}:00"


def download_ics(title, start_utc, duration, schedule):
    """Build an .ics file and send it to the browser as a download."""
    description = "\n".join(
        f"{r['name']} ({r['city']}): {r['local_date']}, {r['local_time']} [{r['timezone']}]"
        for r in schedule)
    text = calendar_invite.build_ics(title, start_utc, duration, description,
                                     [r["name"] for r in schedule])
    filename = calendar_invite.safe_filename(title)
    data = text.encode("utf-8")
    try:
        ui.download.content(data, filename, "text/calendar")
    except AttributeError:                      # very old NiceGUI versions
        ui.download(data, filename)
    ui.notify(f"Calendar invite '{filename}' generated", type="positive", icon="event")


def section_title(icon, text, subtitle=None):
    """Small helper: a card heading with an icon."""
    with ui.row().classes("items-center gap-2"):
        ui.icon(icon, size="26px").classes("text-primary")
        with ui.column().classes("gap-0"):
            ui.label(text).classes("text-lg font-bold")
            if subtitle:
                ui.label(subtitle).classes("text-sm text-gray-500")


def card():
    return ui.card().classes("w-full rounded-2xl shadow-md p-5")


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------
@ui.page("/")
def index():
    ui.colors(primary="#4f46e5", secondary="#0ea5e9", accent="#f59e0b", positive="#10b981")
    dark = ui.dark_mode()

    # ----- header ---------------------------------------------------------
    with ui.header().classes("items-center justify-between bg-primary text-white shadow-lg"):
        with ui.row().classes("items-center gap-2"):
            ui.button(icon="menu", on_click=lambda: drawer.toggle()).props("flat round dense color=white")
            ui.icon("public", size="30px")
            ui.label("Time Zone Meeting Planner").classes("text-xl font-bold")
        with ui.row().classes("items-center gap-3"):
            clock = ui.label().classes("text-sm font-mono")
            ui.button(icon="dark_mode", on_click=dark.toggle).props("flat round dense color=white")

    ui.timer(1.0, lambda: clock.set_text("UTC " + datetime.now(timezone.utc).strftime("%H:%M:%S")))

    # ----- sidebar --------------------------------------------------------
    with ui.left_drawer(bordered=True).classes("pt-4") as drawer:
        ui.label("MENU").classes("text-xs font-bold text-gray-500 px-4 pb-2")
        tabs = ui.tabs().props("vertical").classes("w-full")
        with tabs:
            ui.tab("dashboard", label="Dashboard", icon="dashboard")
            ui.tab("planner", label="Find Meeting Time", icon="event_available")
            ui.tab("schedule", label="Meeting Schedule", icon="calendar_month")
            ui.tab("saved", label="Saved Plans", icon="folder_open")

    # ======================================================================
    # Refreshable pieces (they redraw themselves when .refresh() is called)
    # ======================================================================
    @ui.refreshable
    def stats_cards():
        zones = {m["timezone"] for m in state["members"]}
        items = [("groups", "Team members", len(state["members"]), "primary"),
                 ("language", "Time zones", len(zones), "secondary"),
                 ("folder", "Saved plans", len(storage.load_plans()), "accent")]
        with ui.row().classes("w-full gap-4 flex-wrap"):
            for icon, label, value, color in items:
                with ui.card().classes("flex-1 min-w-[180px] rounded-2xl shadow-md"):
                    with ui.row().classes("items-center gap-3"):
                        ui.icon(icon, size="36px", color=color)
                        with ui.column().classes("gap-0"):
                            ui.label(str(value)).classes("text-3xl font-bold")
                            ui.label(label).classes("text-sm text-gray-500")

    @ui.refreshable
    def member_list():
        if not state["members"]:
            with ui.column().classes("w-full items-center py-6 gap-1"):
                ui.icon("group_add", size="48px").classes("text-gray-400")
                ui.label("No team members yet. Add one above or load the sample team.").classes("text-gray-500")
            return
        for index_, m in enumerate(state["members"]):
            with ui.row().classes("w-full items-center justify-between rounded-xl border p-3 no-wrap"):
                with ui.row().classes("items-center gap-3 no-wrap"):
                    ui.avatar(m["name"][0].upper(), color="primary", text_color="white")
                    with ui.column().classes("gap-0"):
                        ui.label(m["name"]).classes("font-bold")
                        ui.label(f"{m['city']}  |  {m['timezone']}").classes("text-sm text-gray-500")
                with ui.row().classes("items-center gap-2 no-wrap"):
                    ui.chip(hours_text(m), icon="schedule").props("outline dense color=primary")
                    ui.button(icon="delete", on_click=lambda i=index_: remove_member(i)) \
                        .props("flat round dense color=negative").tooltip("Remove member")

    @ui.refreshable
    def comparison_table():
        """Live 'what time is it for everyone right now' table."""
        if not state["members"]:
            ui.label("Add team members to compare their current local time.").classes("text-gray-500")
            return
        now = datetime.now(timezone.utc)
        rows = []
        for i, m in enumerate(state["members"]):
            local = tz.convert_to_zone(now, m["timezone"])
            working = meeting_planner.fits_in_window(m, now, now)
            rows.append({
                "id": i, "name": m["name"], "city": m["city"], "timezone": m["timezone"],
                "date": tz.format_date(local), "time": local.strftime("%I:%M %p"),
                "offset": tz.utc_offset_text(local) + (" (DST)" if tz.is_dst(local) else ""),
                "status": "Working hours" if working else "Outside hours",
            })
        columns = [
            {"name": "name", "label": "Name", "field": "name", "align": "left"},
            {"name": "city", "label": "City", "field": "city", "align": "left"},
            {"name": "timezone", "label": "Time zone", "field": "timezone", "align": "left"},
            {"name": "offset", "label": "UTC offset", "field": "offset", "align": "left"},
            {"name": "date", "label": "Local date", "field": "date", "align": "left"},
            {"name": "time", "label": "Local time", "field": "time", "align": "left"},
            {"name": "status", "label": "Status now", "field": "status", "align": "left"},
        ]
        ui.table(columns=columns, rows=rows, row_key="id").props("flat bordered").classes("w-full")

    # ---------------------------------------------------------------- planner
    @ui.refreshable
    def results_view():
        if not state["members"]:
            ui.label("Add at least one team member first (Dashboard tab).").classes("text-gray-500")
            return
        if not state["searched"]:
            ui.label("Choose a date and press 'Find best times'.").classes("text-gray-500")
            return
        if not state["windows"]:
            with ui.row().classes("items-center gap-2"):
                ui.icon("warning", color="warning", size="28px")
                ui.label("No common free hours on this date. Try another date or widen "
                         "someone's working hours.").classes("font-medium")
            return

        ref = ZoneInfo(reference_zone())
        ui.label("Common free hours (everyone is available):").classes("font-bold")
        with ui.row().classes("gap-2 flex-wrap"):
            for w in state["windows"]:
                text = (f"{w['start'].astimezone(ref).strftime('%a %d %b %H:%M')} - "
                        f"{w['end'].astimezone(ref).strftime('%H:%M')} ({reference_zone()})")
                ui.chip(text, icon="check_circle", color="positive", text_color="white")

        if not state["slots"]:
            ui.label(f"The overlap is shorter than the {state['duration']}-minute meeting. "
                     "Choose a shorter duration.").classes("text-orange-600")
            return

        ui.label("Suggested meeting start times (best first) - local time for each person:") \
            .classes("font-bold mt-2")
        columns = [{"name": "rank", "label": "#", "field": "rank", "align": "left"},
                   {"name": "quality", "label": "Quality", "field": "quality", "align": "left"}]
        for i, m in enumerate(state["members"]):
            columns.append({"name": f"m{i}", "label": f"{m['name']} ({m['city']})",
                            "field": f"m{i}", "align": "left"})
        rows = []
        for n, slot in enumerate(state["slots"]):
            row = {"id": n, "rank": ("★ Best" if n == 0 else str(n + 1)), "quality": slot["label"]}
            for i, m in enumerate(state["members"]):
                local = tz.convert_to_zone(slot["start"], m["timezone"])
                row[f"m{i}"] = f"{local.strftime('%a %d %b, %I:%M %p')}"
            rows.append(row)

        def on_select(e):
            if e.selection:
                state["start_utc"] = state["slots"][e.selection[0]["id"]]["start"]
                schedule_view.refresh()

        table = ui.table(columns=columns, rows=rows, row_key="id", selection="single",
                         on_select=on_select).props("flat bordered").classes("w-full")
        # pre-select the slot that is currently chosen (the best one by default)
        chosen = [r for n, r in enumerate(rows) if state["slots"][n]["start"] == state["start_utc"]]
        table.selected = chosen or [rows[0]]

        ui.button("Use selected time - go to Meeting Schedule", icon="arrow_forward",
                  on_click=lambda: tabs.set_value("schedule")).classes("mt-2")

    # --------------------------------------------------------------- schedule
    @ui.refreshable
    def schedule_view():
        if not state["members"] or state["start_utc"] is None:
            with ui.column().classes("items-center w-full py-6 gap-1"):
                ui.icon("event_busy", size="48px").classes("text-gray-400")
                ui.label("No meeting time selected yet. Use 'Find Meeting Time' or enter a "
                         "custom time above.").classes("text-gray-500")
            return
        schedule = meeting_planner.build_schedule(state["members"], state["start_utc"], state["duration"])
        ref = tz.convert_to_zone(state["start_utc"], reference_zone())
        ui.label(f"{state['title']} - {tz.format_date(ref)}, {tz.format_time(ref)} "
                 f"({reference_zone()}) for {state['duration']} minutes").classes("text-base font-bold")
        columns = [
            {"name": "name", "label": "Team member", "field": "name", "align": "left"},
            {"name": "city", "label": "City", "field": "city", "align": "left"},
            {"name": "timezone", "label": "Time zone", "field": "timezone", "align": "left"},
            {"name": "local_date", "label": "Local meeting date", "field": "local_date", "align": "left"},
            {"name": "local_time", "label": "Local meeting time", "field": "local_time", "align": "left"},
            {"name": "utc_offset", "label": "UTC offset", "field": "utc_offset", "align": "left"},
            {"name": "ok", "label": "Working hours?", "field": "ok", "align": "left"},
        ]
        rows = [dict(r, id=i, ok="Yes" if r["in_working_hours"] else "No - outside hours")
                for i, r in enumerate(schedule)]
        ui.table(columns=columns, rows=rows, row_key="id").props("flat bordered").classes("w-full")
        if not all(r["in_working_hours"] for r in schedule):
            ui.label("Note: at least one person is outside their working hours at this time.") \
                .classes("text-orange-600 text-sm")

    # ------------------------------------------------------------ saved plans
    @ui.refreshable
    def saved_view():
        plans = storage.load_plans()
        if not plans:
            with ui.column().classes("items-center w-full py-6 gap-1"):
                ui.icon("folder_off", size="48px").classes("text-gray-400")
                ui.label("No saved plans yet. Save one from the Meeting Schedule tab.").classes("text-gray-500")
            return
        for plan in plans:
            created = plan.get("created_at", "")[:16].replace("T", " ")
            with ui.expansion(f"{plan.get('title', 'Meeting')}  |  saved {created} UTC",
                              icon="event_note").classes("w-full border rounded-xl"):
                columns = [
                    {"name": "name", "label": "Team member", "field": "name", "align": "left"},
                    {"name": "city", "label": "City", "field": "city", "align": "left"},
                    {"name": "timezone", "label": "Time zone", "field": "timezone", "align": "left"},
                    {"name": "local_date", "label": "Local date", "field": "local_date", "align": "left"},
                    {"name": "local_time", "label": "Local time", "field": "local_time", "align": "left"},
                ]
                rows = [dict(r, id=i) for i, r in enumerate(plan.get("schedule", []))]
                ui.table(columns=columns, rows=rows, row_key="id").props("flat bordered dense").classes("w-full")
                with ui.row().classes("gap-2 pt-2"):
                    ui.button("Load plan", icon="upload", on_click=lambda p=plan: load_plan(p))
                    ui.button("Download .ics", icon="download",
                              on_click=lambda p=plan: download_saved(p)).props("color=secondary")
                    ui.button("Delete", icon="delete", on_click=lambda p=plan: delete_saved(p["id"])) \
                        .props("color=negative outline")

    # ======================================================================
    # Actions (what the buttons do)
    # ======================================================================
    def update_zone_choices():
        """Keep the 'time entered in' list in sync with the team's time zones."""
        zones = sorted({m["timezone"] for m in state["members"]}) or ["UTC"]
        custom_zone.set_options(zones, value=zones[0])

    def refresh_team_views():
        reset_results()
        update_zone_choices()
        stats_cards.refresh()
        member_list.refresh()
        comparison_table.refresh()
        results_view.refresh()
        schedule_view.refresh()

    def add_member():
        name = name_input.value.strip() if name_input.value else ""
        city = city_input.value.strip() if city_input.value else ""
        manual = zone_input.value.strip() if zone_input.value else ""

        # --- validation: empty inputs ---
        if not name:
            ui.notify("Please enter the member's name.", type="warning")
            return
        if not city:
            ui.notify("Please enter a city.", type="warning")
            return
        if any(m["name"].lower() == name.lower() for m in state["members"]):
            ui.notify(f"A member named '{name}' already exists.", type="warning")
            return

        # --- time zone: manual override first, otherwise detect from the city ---
        if manual:
            zone_name = tz.find_timezone(manual)
            if zone_name is None:
                ui.notify(f"'{manual}' is not a valid time zone. Example: Asia/Kolkata", type="negative")
                return
        else:
            zone_name = tz.find_timezone(city)
            if zone_name is None:
                ui.notify(f"Could not find a time zone for '{city}'. Try a larger nearby city "
                          "or type the time zone (e.g. Europe/Paris) in the optional field.",
                          type="negative", multi_line=True)
                return

        # --- working hours ---
        start_hour, end_hour = start_select.value, end_select.value
        if start_hour == end_hour:
            ui.notify("Start and end hour cannot be the same.", type="warning")
            return

        state["members"].append({"name": name, "city": city.title(), "timezone": zone_name,
                                 "start_hour": start_hour, "end_hour": end_hour})
        name_input.set_value("")
        city_input.set_value("")
        zone_input.set_value("")
        refresh_team_views()
        ui.notify(f"{name} added ({zone_name})", type="positive")

    def remove_member(i):
        removed = state["members"].pop(i)
        refresh_team_views()
        ui.notify(f"{removed['name']} removed", type="info")

    def load_sample():
        state["members"] = [dict(m) for m in SAMPLE_TEAM]
        refresh_team_views()
        ui.notify("Sample team loaded", type="positive")

    def clear_team():
        state["members"].clear()
        refresh_team_views()

    def show_detected_zone():
        """Show the detected time zone while the user types the city."""
        text = city_input.value or ""
        if not text.strip():
            zone_hint.set_text("")
            return
        zone_name = tz.find_timezone(text)
        if zone_name:
            now = tz.now_in_zone(zone_name)
            zone_hint.set_text(f"Detected: {zone_name} ({tz.utc_offset_text(now)})")
            zone_hint.classes(replace="text-sm text-green-600")
        else:
            zone_hint.set_text("City not found - try a nearby big city or fill the optional time zone")
            zone_hint.classes(replace="text-sm text-red-500")

    def find_times():
        if not state["members"]:
            ui.notify("Add team members first.", type="warning")
            return
        try:
            datetime.strptime(date_input.value, "%Y-%m-%d")
        except (ValueError, TypeError):
            ui.notify("Please choose a valid date (YYYY-MM-DD).", type="negative")
            return
        state["duration"] = duration_select.value
        state["windows"], state["slots"] = meeting_planner.find_meeting_slots(
            state["members"], date_input.value, state["duration"], reference_zone())
        state["searched"] = True
        state["start_utc"] = state["slots"][0]["start"] if state["slots"] else None
        results_view.refresh()
        schedule_view.refresh()
        if state["slots"]:
            ui.notify(f"Found {len(state['slots'])} suggested time(s)!", type="positive")
        else:
            ui.notify("No meeting time works for everyone on that date.", type="warning")

    def use_custom_time():
        """Let the user type their own meeting time (even outside common hours)."""
        if not state["members"]:
            ui.notify("Add team members first.", type="warning")
            return
        try:
            hh, mm = [int(x) for x in custom_time.value.split(":")]
            start = tz.make_aware(custom_date.value, hh, mm, custom_zone.value)
        except (ValueError, TypeError, AttributeError):
            ui.notify("Please enter a valid date and time.", type="negative")
            return
        state["start_utc"] = start.astimezone(timezone.utc)
        state["duration"] = custom_duration.value
        schedule_view.refresh()
        ui.notify("Custom meeting time set", type="positive")

    def current_schedule():
        if state["start_utc"] is None or not state["members"]:
            ui.notify("Select a meeting time first.", type="warning")
            return None
        state["title"] = (title_input.value or "").strip() or "Team Meeting"
        return meeting_planner.build_schedule(state["members"], state["start_utc"], state["duration"])

    def save_plan():
        schedule = current_schedule()
        if schedule is None:
            return
        storage.save_plan({
            "title": state["title"],
            "start_utc": state["start_utc"].isoformat(),
            "duration_min": state["duration"],
            "members": state["members"],
            "schedule": [{k: v for k, v in r.items()} for r in schedule],
        })
        stats_cards.refresh()
        saved_view.refresh()
        ui.notify("Meeting plan saved to meeting_plans.json", type="positive", icon="save")

    def make_invite():
        schedule = current_schedule()
        if schedule is None:
            return
        download_ics(state["title"], state["start_utc"], state["duration"], schedule)

    def load_plan(plan):
        state["members"] = [dict(m) for m in plan["members"]]
        state["start_utc"] = datetime.fromisoformat(plan["start_utc"])
        state["duration"] = plan.get("duration_min", 60)
        state["title"] = plan.get("title", "Meeting")
        state["windows"], state["slots"], state["searched"] = [], [], False
        title_input.set_value(state["title"])
        update_zone_choices()
        stats_cards.refresh()
        member_list.refresh()
        comparison_table.refresh()
        results_view.refresh()
        schedule_view.refresh()
        tabs.set_value("schedule")
        ui.notify("Plan loaded", type="positive")

    def download_saved(plan):
        download_ics(plan.get("title", "Meeting"), datetime.fromisoformat(plan["start_utc"]),
                     plan.get("duration_min", 60), plan.get("schedule", []))

    def delete_saved(plan_id):
        storage.delete_plan(plan_id)
        stats_cards.refresh()
        saved_view.refresh()
        ui.notify("Plan deleted", type="info")

    def clear_saved():
        with ui.dialog() as dialog, ui.card():
            ui.label("Delete ALL saved plans?")
            with ui.row():
                ui.button("Cancel", on_click=dialog.close).props("flat")
                ui.button("Delete all", color="negative",
                          on_click=lambda: (storage.clear_plans(), stats_cards.refresh(),
                                            saved_view.refresh(), dialog.close()))
        dialog.open()

    # ======================================================================
    # Main content - one panel per sidebar tab
    # ======================================================================
    with ui.tab_panels(tabs, value="dashboard").classes("w-full bg-transparent"):

        # ---------------------------------------------------- Dashboard panel
        with ui.tab_panel("dashboard").classes("gap-4 p-2"):
            stats_cards()

            with card():
                section_title("person_add", "Add Team Member",
                              "Enter a name and city - the time zone is detected automatically")
                with ui.row().classes("w-full gap-4 flex-wrap items-start"):
                    name_input = ui.input("Name", placeholder="e.g. Asha").props("outlined dense") \
                        .classes("flex-1 min-w-[180px]")
                    with ui.column().classes("flex-1 min-w-[180px] gap-0"):
                        city_input = ui.input("City", placeholder="e.g. Hyderabad",
                                              autocomplete=tz.city_suggestions()) \
                            .props("outlined dense").classes("w-full")
                        city_input.on_value_change(show_detected_zone)
                        zone_hint = ui.label().classes("text-sm")
                    zone_input = ui.input("Time zone (optional)", placeholder="e.g. Asia/Kolkata") \
                        .props("outlined dense").classes("flex-1 min-w-[180px]")
                with ui.row().classes("w-full gap-4 flex-wrap items-center"):
                    ui.label("Available hours (local time):").classes("font-medium")
                    start_select = ui.select(HOUR_OPTIONS_START, value=9, label="From") \
                        .props("outlined dense").classes("w-28")
                    end_select = ui.select(HOUR_OPTIONS_END, value=17, label="To") \
                        .props("outlined dense").classes("w-28")
                with ui.row().classes("gap-2 flex-wrap"):
                    ui.button("Add member", icon="add", on_click=add_member)
                    ui.button("Load sample team", icon="auto_fix_high", on_click=load_sample).props("outline")
                    ui.button("Clear team", icon="delete_sweep", on_click=clear_team) \
                        .props("outline color=negative")

            with card():
                section_title("groups", "Team Members")
                member_list()

            with card():
                section_title("public", "Time Zone Comparison", "Current local time for everyone (updates every 30 s)")
                comparison_table()
                ui.timer(30, comparison_table.refresh)

        # ------------------------------------------------------ Planner panel
        with ui.tab_panel("planner").classes("gap-4 p-2"):
            with card():
                section_title("event_available", "Find Common Free Hours",
                              "Overlapping working hours of every team member")
                ui.label("The date you pick is the date in the first member's time zone.") \
                    .classes("text-sm text-gray-500")
                with ui.row().classes("w-full gap-4 items-center flex-wrap"):
                    today = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%d")
                    with ui.input("Date", value=today).props("outlined dense").classes("w-48") as date_input:
                        with ui.menu().props("no-parent-event") as date_menu:
                            with ui.date().bind_value(date_input):
                                with ui.row().classes("justify-end"):
                                    ui.button("Close", on_click=date_menu.close).props("flat")
                        with date_input.add_slot("append"):
                            ui.icon("edit_calendar").on("click", date_menu.open).classes("cursor-pointer")
                    duration_select = ui.select(DURATION_OPTIONS, value=60, label="Duration") \
                        .props("outlined dense").classes("w-40")
                    ui.button("Find best times", icon="search", on_click=find_times)
            with card():
                section_title("star", "Common Available Meeting Slots")
                results_view()

        # ----------------------------------------------------- Schedule panel
        with ui.tab_panel("schedule").classes("gap-4 p-2"):
            with card():
                section_title("edit_calendar", "Meeting Details")
                title_input = ui.input("Meeting title", value=state["title"]).props("outlined dense") \
                    .classes("w-full max-w-md")
                with ui.expansion("Or enter a custom meeting time", icon="more_time").classes("w-full"):
                    with ui.row().classes("w-full gap-4 items-center flex-wrap"):
                        with ui.input("Date", value=datetime.now(timezone.utc).strftime("%Y-%m-%d")) \
                                .props("outlined dense").classes("w-44") as custom_date:
                            with ui.menu().props("no-parent-event") as cd_menu:
                                with ui.date().bind_value(custom_date):
                                    ui.button("Close", on_click=cd_menu.close).props("flat")
                            with custom_date.add_slot("append"):
                                ui.icon("edit_calendar").on("click", cd_menu.open).classes("cursor-pointer")
                        with ui.input("Time", value="10:00").props("outlined dense").classes("w-36") as custom_time:
                            with ui.menu().props("no-parent-event") as ct_menu:
                                with ui.time().bind_value(custom_time):
                                    ui.button("Close", on_click=ct_menu.close).props("flat")
                            with custom_time.add_slot("append"):
                                ui.icon("access_time").on("click", ct_menu.open).classes("cursor-pointer")
                        custom_zone = ui.select(["UTC"], value="UTC", label="Time entered in") \
                            .props("outlined dense").classes("w-56")
                        custom_duration = ui.select(DURATION_OPTIONS, value=60, label="Duration") \
                            .props("outlined dense").classes("w-40")
                        ui.button("Use this time", icon="check", on_click=use_custom_time)
                    ui.label("Tip: add team members first - the zone list shows their time zones.") \
                        .classes("text-xs text-gray-500")

            with card():
                section_title("calendar_month", "Meeting Schedule", "Local date and time for every team member")
                schedule_view()
                with ui.row().classes("gap-2 pt-3 flex-wrap"):
                    ui.button("Save Plan", icon="save", on_click=save_plan)
                    ui.button("Generate Calendar Invite", icon="event", on_click=make_invite) \
                        .props("color=secondary")

        # ---------------------------------------------------- Saved plans panel
        with ui.tab_panel("saved").classes("gap-4 p-2"):
            with card():
                with ui.row().classes("w-full items-center justify-between"):
                    section_title("folder_open", "Saved Meeting Plans", "Stored in meeting_plans.json")
                    ui.button("Delete all", icon="delete_forever", on_click=clear_saved) \
                        .props("outline color=negative")
                saved_view()


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="Time Zone Meeting Planner", port=8080, reload=False, favicon="🌍")
