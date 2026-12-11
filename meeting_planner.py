"""
meeting_planner.py
------------------
Finds the hours when EVERY team member is available.

Big idea (easy version):
  1. Each member gives their working hours in THEIR OWN local time
     (for example 09:00 to 17:00).
  2. We turn those hours into real moments in time (UTC datetimes).
     zoneinfo applies daylight saving time for us.
  3. We find the overlap (intersection) of everybody's windows.
  4. We cut the overlap into 30-minute start times and rank them.

A working window may cross midnight (e.g. 22:00 -> 06:00). We handle that
by treating "end <= start" as "ends on the next day".
"""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

SLOT_STEP_MINUTES = 30        # meeting start times are offered every 30 min
COMFORT_START_HOUR = 8        # before this local hour = "early"
COMFORT_END_HOUR = 21         # after this local hour  = "late"


def member_windows(member, day):
    """
    Working windows (start_utc, end_utc) of ONE member around `day`.

    `day` is a datetime.date. A person's local day can overlap the previous or
    next UTC day, so we look at day-1, day and day+1 to be safe.
    """
    zone = ZoneInfo(member["timezone"])
    windows = []
    for offset in (-1, 0, 1):
        d = day + timedelta(days=offset)
        start_local = datetime(d.year, d.month, d.day, member["start_hour"], 0, tzinfo=zone)
        end_day = d if member["end_hour"] > member["start_hour"] else d + timedelta(days=1)
        end_local = datetime(end_day.year, end_day.month, end_day.day,
                             member["end_hour"], 0, tzinfo=zone)
        # 24 means "midnight at the end of the day"
        if member["end_hour"] == 24:
            end_local = datetime(d.year, d.month, d.day, 0, 0, tzinfo=zone) + timedelta(days=1)
        windows.append((start_local.astimezone(timezone.utc),
                        end_local.astimezone(timezone.utc)))
    return windows


def intersect(list_a, list_b):
    """Overlap between two lists of (start, end) windows."""
    result = []
    for a_start, a_end in list_a:
        for b_start, b_end in list_b:
            start = max(a_start, b_start)
            end = min(a_end, b_end)
            if start < end:                      # a real overlap
                result.append((start, end))
    return sorted(result)


def common_windows(members, day):
    """Windows (UTC) when ALL members are available."""
    overlap = member_windows(members[0], day)
    for member in members[1:]:
        overlap = intersect(overlap, member_windows(member, day))
        if not overlap:
            break
    return overlap


def _round_up(moment, step_minutes):
    """Round a datetime UP to the next multiple of `step_minutes`."""
    extra = (moment.minute % step_minutes) * 60 + moment.second + moment.microsecond / 1e6
    if extra == 0:
        return moment.replace(second=0, microsecond=0)
    return (moment.replace(second=0, microsecond=0)
            + timedelta(minutes=step_minutes - moment.minute % step_minutes))


def _comfort_penalty(local_dt):
    """0 if the local hour is comfortable, bigger when it is early/late."""
    hour = local_dt.hour + local_dt.minute / 60
    if hour < COMFORT_START_HOUR:
        return COMFORT_START_HOUR - hour
    if hour > COMFORT_END_HOUR:
        return hour - COMFORT_END_HOUR
    return 0


def _middle_distance(member, start_utc, duration_min):
    """
    How far (in hours) the meeting middle is from the middle of the
    member's own working window. Smaller = more convenient.
    """
    zone = ZoneInfo(member["timezone"])
    mid = (start_utc + timedelta(minutes=duration_min / 2)).astimezone(zone)
    mid_hour = mid.hour + mid.minute / 60
    window_mid = (member["start_hour"] + member["end_hour"]) / 2
    if member["end_hour"] <= member["start_hour"]:      # crosses midnight
        window_mid = (member["start_hour"] + member["end_hour"] + 24) / 2 % 24
    diff = abs(mid_hour - window_mid)
    return min(diff, 24 - diff)


def find_meeting_slots(members, date_text, duration_min=60, reference_tz=None, max_slots=12):
    """
    Main function used by the UI.

    members      : list of dicts (name, city, timezone, start_hour, end_hour)
    date_text    : 'YYYY-MM-DD' - the date in the REFERENCE time zone
    duration_min : meeting length in minutes
    reference_tz : time zone used to decide which "date" we mean
                   (defaults to the first member's zone)

    Returns (windows, slots):
      windows - list of dicts {start, end} of overlapping hours (UTC)
      slots   - list of dicts (best first) with start/end (UTC), score, label
    """
    if not members:
        return [], []

    reference_tz = reference_tz or members[0]["timezone"]
    ref_zone = ZoneInfo(reference_tz)
    day = datetime.strptime(date_text, "%Y-%m-%d").date()

    windows = []
    slots = []
    duration = timedelta(minutes=duration_min)

    for start, end in common_windows(members, day):
        # Keep only overlaps that begin on the chosen date (reference zone)
        if start.astimezone(ref_zone).date() != day and end.astimezone(ref_zone).date() != day:
            continue
        windows.append({"start": start, "end": end})

        # Walk through the overlap in 30-minute steps
        candidate = _round_up(start.astimezone(ref_zone), SLOT_STEP_MINUTES).astimezone(timezone.utc)
        while candidate + duration <= end:
            if candidate.astimezone(ref_zone).date() == day:
                slots.append(_score_slot(members, candidate, duration_min))
            candidate += timedelta(minutes=SLOT_STEP_MINUTES)

    # Best slots first: lowest score wins
    slots.sort(key=lambda s: (s["score"], s["start"]))
    return windows, slots[:max_slots]


def _score_slot(members, start_utc, duration_min):
    """Give a slot a score (lower = better) and a friendly label."""
    comfort = 0.0
    middle = 0.0
    for m in members:
        local_start = start_utc.astimezone(ZoneInfo(m["timezone"]))
        local_end = (start_utc + timedelta(minutes=duration_min)).astimezone(ZoneInfo(m["timezone"]))
        comfort += _comfort_penalty(local_start) + _comfort_penalty(local_end)
        middle += _middle_distance(m, start_utc, duration_min)

    score = comfort * 10 + middle      # comfort matters most
    label = "Great for everyone" if comfort == 0 else "Early/late for someone"
    return {
        "start": start_utc,
        "end": start_utc + timedelta(minutes=duration_min),
        "score": round(score, 2),
        "label": label,
    }


def fits_in_window(member, start_utc, end_utc):
    """True if the whole meeting [start, end] is inside the member's working hours."""
    local_day = start_utc.astimezone(ZoneInfo(member["timezone"])).date()
    for w_start, w_end in member_windows(member, local_day):
        if w_start <= start_utc and end_utc <= w_end:
            return True
    return False


def build_schedule(members, start_utc, duration_min):
    """
    Convert ONE meeting time (UTC) into every member's local date and time.
    Returns a list of dicts - one per member - ready for the schedule table.
    """
    from timezone_utils import convert_to_zone, format_date, format_time, utc_offset_text, is_dst

    end_utc = start_utc + timedelta(minutes=duration_min)
    rows = []
    for m in members:
        local_start = convert_to_zone(start_utc, m["timezone"])
        local_end = convert_to_zone(end_utc, m["timezone"])
        rows.append({
            "name": m["name"],
            "city": m["city"],
            "timezone": m["timezone"],
            "local_date": format_date(local_start),
            "local_time": f"{format_time(local_start)} - {format_time(local_end)}",
            "utc_offset": utc_offset_text(local_start) + (" (DST)" if is_dst(local_start) else ""),
            "in_working_hours": fits_in_window(m, start_utc, end_utc),
        })
    return rows
