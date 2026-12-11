"""
timezone_utils.py
-----------------
Everything related to time zones lives here.

We use Python's built-in `zoneinfo` module (the IANA time zone database).
`zoneinfo` knows the daylight saving time (DST) rules, so we never have to
add or subtract hours by hand.

NOTE: On Windows, Python does not ship the time zone database, so we install
the `tzdata` package (see requirements.txt).
"""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, available_timezones

# A friendly list of popular cities -> IANA time zone names.
# Users can type any of these. If a city is not here we also try to match
# the zoneinfo database (for example "Kolkata" or "Asia/Kolkata").
CITY_TIMEZONES = {
    "hyderabad": "Asia/Kolkata",
    "mumbai": "Asia/Kolkata",
    "delhi": "Asia/Kolkata",
    "new delhi": "Asia/Kolkata",
    "bengaluru": "Asia/Kolkata",
    "bangalore": "Asia/Kolkata",
    "chennai": "Asia/Kolkata",
    "kolkata": "Asia/Kolkata",
    "pune": "Asia/Kolkata",
    "karachi": "Asia/Karachi",
    "lahore": "Asia/Karachi",
    "dhaka": "Asia/Dhaka",
    "kathmandu": "Asia/Kathmandu",
    "colombo": "Asia/Colombo",
    "dubai": "Asia/Dubai",
    "abu dhabi": "Asia/Dubai",
    "riyadh": "Asia/Riyadh",
    "doha": "Asia/Qatar",
    "tehran": "Asia/Tehran",
    "istanbul": "Europe/Istanbul",
    "tel aviv": "Asia/Jerusalem",
    "jerusalem": "Asia/Jerusalem",
    "singapore": "Asia/Singapore",
    "kuala lumpur": "Asia/Kuala_Lumpur",
    "bangkok": "Asia/Bangkok",
    "jakarta": "Asia/Jakarta",
    "manila": "Asia/Manila",
    "hong kong": "Asia/Hong_Kong",
    "shanghai": "Asia/Shanghai",
    "beijing": "Asia/Shanghai",
    "taipei": "Asia/Taipei",
    "seoul": "Asia/Seoul",
    "tokyo": "Asia/Tokyo",
    "osaka": "Asia/Tokyo",
    "sydney": "Australia/Sydney",
    "melbourne": "Australia/Melbourne",
    "brisbane": "Australia/Brisbane",
    "perth": "Australia/Perth",
    "auckland": "Pacific/Auckland",
    "london": "Europe/London",
    "dublin": "Europe/Dublin",
    "lisbon": "Europe/Lisbon",
    "paris": "Europe/Paris",
    "berlin": "Europe/Berlin",
    "madrid": "Europe/Madrid",
    "rome": "Europe/Rome",
    "amsterdam": "Europe/Amsterdam",
    "zurich": "Europe/Zurich",
    "vienna": "Europe/Vienna",
    "stockholm": "Europe/Stockholm",
    "warsaw": "Europe/Warsaw",
    "athens": "Europe/Athens",
    "kyiv": "Europe/Kyiv",
    "moscow": "Europe/Moscow",
    "cairo": "Africa/Cairo",
    "nairobi": "Africa/Nairobi",
    "lagos": "Africa/Lagos",
    "johannesburg": "Africa/Johannesburg",
    "cape town": "Africa/Johannesburg",
    "new york": "America/New_York",
    "boston": "America/New_York",
    "washington": "America/New_York",
    "toronto": "America/Toronto",
    "chicago": "America/Chicago",
    "dallas": "America/Chicago",
    "houston": "America/Chicago",
    "mexico city": "America/Mexico_City",
    "denver": "America/Denver",
    "phoenix": "America/Phoenix",
    "los angeles": "America/Los_Angeles",
    "san francisco": "America/Los_Angeles",
    "seattle": "America/Los_Angeles",
    "san jose": "America/Los_Angeles",
    "vancouver": "America/Vancouver",
    "anchorage": "America/Anchorage",
    "honolulu": "Pacific/Honolulu",
    "bogota": "America/Bogota",
    "lima": "America/Lima",
    "santiago": "America/Santiago",
    "buenos aires": "America/Argentina/Buenos_Aires",
    "sao paulo": "America/Sao_Paulo",
    "rio de janeiro": "America/Sao_Paulo",
    "utc": "UTC",
}


def get_zone(tz_name):
    """Return a ZoneInfo object, or None if the name is not a valid time zone."""
    try:
        return ZoneInfo(tz_name)
    except Exception:  # unknown key, bad format, missing data...
        return None


def is_valid_timezone(tz_name):
    """True if `tz_name` (e.g. 'Asia/Kolkata') is a real IANA time zone."""
    if not tz_name or not tz_name.strip():
        return False
    return get_zone(tz_name.strip()) is not None


def find_timezone(text):
    """
    Try to turn what the user typed into an IANA time zone name.

    Order of attempts:
      1. Our own city list           ("Hyderabad"  -> "Asia/Kolkata")
      2. A full zone name            ("Asia/Tokyo" -> "Asia/Tokyo")
      3. The last part of any zone   ("Kolkata"    -> "Asia/Kolkata")

    Returns None when nothing matches (the UI then shows an error).
    """
    if not text or not text.strip():
        return None

    cleaned = text.strip()
    key = cleaned.lower()

    # 1. our city list
    if key in CITY_TIMEZONES:
        return CITY_TIMEZONES[key]

    # 2. exact IANA name typed by the user (case-insensitive)
    all_zones = available_timezones()
    for zone in all_zones:
        if zone.lower() == key:
            return zone

    # 3. match the city part of an IANA name: "America/New_York" -> "new york"
    for zone in sorted(all_zones):
        city_part = zone.split("/")[-1].replace("_", " ").lower()
        if city_part == key:
            return zone

    return None


def city_suggestions():
    """Nicely formatted city names for the autocomplete box."""
    return sorted(name.title() for name in CITY_TIMEZONES)


def now_in_zone(tz_name):
    """Current date and time in the given time zone."""
    return datetime.now(timezone.utc).astimezone(ZoneInfo(tz_name))


def convert_to_zone(moment, tz_name):
    """
    Convert an aware datetime to another time zone.
    `astimezone` automatically applies the right DST offset for that date.
    """
    return moment.astimezone(ZoneInfo(tz_name))


def make_aware(year_month_day, hour, minute, tz_name):
    """
    Build a datetime from a 'YYYY-MM-DD' string plus a local hour/minute
    in the given time zone.
    """
    day = datetime.strptime(year_month_day, "%Y-%m-%d")
    return datetime(day.year, day.month, day.day, hour, minute,
                    tzinfo=ZoneInfo(tz_name))


def utc_offset_text(moment):
    """Return the UTC offset of an aware datetime as text, e.g. 'UTC+05:30'."""
    offset = moment.utcoffset()
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    total_minutes = abs(total_minutes)
    return f"UTC{sign}{total_minutes // 60:02d}:{total_minutes % 60:02d}"


def is_dst(moment):
    """True when daylight saving time is active for this datetime."""
    dst = moment.dst()
    return bool(dst and dst.total_seconds() != 0)


def format_date(moment):
    """Example: 'Mon, 14 Dec 2026'."""
    return moment.strftime("%a, %d %b %Y")


def format_time(moment):
    """Example: '09:30 PM'."""
    return moment.strftime("%I:%M %p")
