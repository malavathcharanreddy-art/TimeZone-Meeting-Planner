"""
calendar_invite.py
------------------
Creates .ics calendar invite files (works with Google Calendar, Outlook,
Apple Calendar...).

An .ics file is plain text. We store the meeting time in UTC (the "Z" at the
end), so every calendar app shows it in each person's own local time.
"""

import uuid
from datetime import datetime, timedelta, timezone


def _escape(text):
    """ICS requires escaping of backslash, semicolon, comma and new lines."""
    return (str(text).replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _fold(line):
    """ICS lines must be 75 bytes or fewer; longer lines continue with a space."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts = []
    while len(raw) > 75:
        cut = 75
        while (raw[cut] & 0xC0) == 0x80:   # do not cut inside a UTF-8 character
            cut -= 1
        parts.append(raw[:cut].decode("utf-8"))
        raw = b" " + raw[cut:]
    parts.append(raw.decode("utf-8"))
    return "\r\n".join(parts)


def _utc_text(moment):
    """Format a datetime as 20261214T090000Z."""
    return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def build_ics(title, start_utc, duration_min, description="", attendees=None):
    """
    Return the text of an .ics file.

    title        : meeting title
    start_utc    : aware datetime
    duration_min : length in minutes
    description  : extra text (we put every member's local time here)
    attendees    : optional list of member names
    """
    end_utc = start_utc + timedelta(minutes=duration_min)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Time Zone Meeting Planner//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uuid.uuid4()}@timezone-meeting-planner",
        f"DTSTAMP:{_utc_text(datetime.now(timezone.utc))}",
        f"DTSTART:{_utc_text(start_utc)}",
        f"DTEND:{_utc_text(end_utc)}",
        f"SUMMARY:{_escape(title)}",
        f"DESCRIPTION:{_escape(description)}",
    ]
    for name in attendees or []:
        lines.append(f"COMMENT:{_escape('Attendee: ' + name)}")
    lines += [
        "BEGIN:VALARM",
        "TRIGGER:-PT15M",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_escape(title)}",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def safe_filename(title):
    """Turn a meeting title into a safe file name."""
    cleaned = "".join(c if c.isalnum() else "_" for c in title.strip()).strip("_")
    return (cleaned or "meeting") + ".ics"
