"""Operational hours and night-time contextual analysis."""
from datetime import datetime, time
from typing import Optional, Union


def parse_time_str(time_str: str) -> time:
    """Parse HH:MM string to time object."""
    parts = time_str.strip().split(":")
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    return time(hour, minute)


def is_night(
    timestamp_input: Union[str, float, datetime],
    night_start_str: str = "19:00",
    night_end_str: str = "06:00",
) -> bool:
    """Determine whether a given timestamp falls within night-time operational hours.
    
    Handles midnight crossover (e.g., 19:00 to 06:00).
    
    Example:
        - 20:00 -> True
        - 02:30 -> True
        - 11:00 -> False
    """
    dt: datetime
    if isinstance(timestamp_input, datetime):
        dt = timestamp_input
    elif isinstance(timestamp_input, (int, float)):
        dt = datetime.fromtimestamp(timestamp_input)
    elif isinstance(timestamp_input, str):
        # Try parsing ISO 8601 or standard string
        try:
            dt = datetime.fromisoformat(timestamp_input.replace("Z", "+00:00"))
        except ValueError:
            # Fallback format parsing
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%H:%M:%S"):
                try:
                    dt = datetime.strptime(timestamp_input, fmt)
                    break
                except ValueError:
                    pass
            else:
                # If parsing fails, default to current local time
                dt = datetime.now()
    else:
        dt = datetime.now()

    check_time = dt.time()
    start_t = parse_time_str(night_start_str)
    end_t = parse_time_str(night_end_str)

    if start_t <= end_t:
        # Standard daytime window (e.g. 08:00 to 18:00)
        return start_t <= check_time <= end_t
    else:
        # Midnight crossover window (e.g. 19:00 to 06:00)
        return check_time >= start_t or check_time <= end_t
