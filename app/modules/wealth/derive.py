"""Derive judged figures from the raw event/reading layer.

Design (2026-12-26): store raw occurrences, derive every
judgment. Aggregation semantics:

- ``count`` — metric_event rows in the trailing window
  ``(as_of - window_days, as_of]``. No events ever recorded → None
  ("no record", status null — a dentist never logged is not "behind");
  events exist but none in window → 0.
- ``sum`` / ``avg`` — metric_reading values in the trailing window.
  No readings ever → None; readings exist, none in window → sum 0,
  avg None.
- ``latest`` — most recent reading at or before as_of (window ignored).
- ``diff`` — mean of readings in the trailing window minus mean of
  readings in the immediately preceding window of the same length
  (weight_change_1w: this week's avg minus last week's). Either side
  empty → None.
- ``ratio`` — latest reading, stored by its source already as the
  computed ratio/percent (numerator/denominator are not modeled).

Goals use avg/latest and never get a status.
"""

from datetime import UTC, datetime, timedelta


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _in_window(times, as_of, window_days):
    if window_days is None:
        return [t for t in times if t <= as_of]
    start = as_of - timedelta(days=window_days)
    return [t for t in times if start < t <= as_of]


def derive_value(aggregation, window_days, events, readings, as_of):
    """Judged figure as of a moment, or None when there is no data.

    events: iterable of occurred_at datetimes.
    readings: iterable of (measured_at, value) pairs.
    """
    as_of = _aware(as_of)
    ev = sorted(_aware(t) for t in events)
    rd = sorted((_aware(t), float(v)) for t, v in readings)
    agg = str(aggregation) if aggregation is not None else None

    if agg == "count":
        if not ev:
            return None
        return float(len(_in_window(ev, as_of, window_days)))
    if agg in ("sum", "avg"):
        if not rd:
            return None
        start = (as_of - timedelta(days=window_days)
                 if window_days is not None else None)
        vals = [v for t, v in rd
                if t <= as_of and (start is None or t > start)]
        if not vals:
            return 0.0 if agg == "sum" else None
        return sum(vals) if agg == "sum" else sum(vals) / len(vals)
    if agg in ("latest", "ratio", None):
        past = [v for t, v in rd if t <= as_of]
        return past[-1] if past else None
    if agg == "diff":
        if window_days is None:
            return None
        cur = [v for t, v in rd
               if as_of - timedelta(days=window_days) < t <= as_of]
        prev = [v for t, v in rd
                if as_of - timedelta(days=2 * window_days) < t
                <= as_of - timedelta(days=window_days)]
        if not cur or not prev:
            return None
        return sum(cur) / len(cur) - sum(prev) / len(prev)
    return None


def due_date(window_days, events):
    """Next due date for a count metric: last event + window.

    None when there is no event yet (no record) or no window.
    """
    ev = sorted(_aware(t) for t in events)
    if not ev or window_days is None:
        return None
    return (ev[-1] + timedelta(days=window_days)).date()


def derive_status(kind, target, comparison, value):
    """Binary status; None for goals, unset targets, or missing values.

    The single backend authority for status judgment. The frontend
    mirror (web/src/pages/metrics/status.ts) exists only so sample
    data and per-week history can be judged client-side; keep the
    two rules identical.
    """
    if str(kind) == "goal" or target is None or value is None \
            or comparison is None:
        return None
    ok = {
        "gte": value >= target,
        "lte": value <= target,
        "eq": value == target,
    }[str(comparison)]
    return "on_track" if ok else "behind"
