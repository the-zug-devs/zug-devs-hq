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

Exemptions (metric_exemption): a period where the opportunity did
not exist — vacation, office closure, no scheduled event. The raw
value is never rewritten; derivation computes an *expected target*
for the window. Exempt days shrink a gte count/sum target in
proportion to the window they cover; a fully exempt window has
expected target 0 and is unscored (status None), so aggregations
(year reviews, on-track rates) count only judged windows. lte/eq
targets are never scaled: an exempt week does not raise a ceiling.
"""

from datetime import UTC, date, datetime, timedelta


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


def exempt_days(periods, window_start: date, window_end: date) -> int:
    """Days of [window_start, window_end] covered by exemption periods.

    periods: iterable of (start_date, end_date), inclusive both ends.
    Overlapping periods union — a vacation inside an office closure
    is still one absence, not two.
    """
    covered: set[date] = set()
    for start, end in periods:
        day = max(start, window_start)
        last = min(end, window_end)
        while day <= last:
            covered.add(day)
            day += timedelta(days=1)
    return len(covered)


def derive_expected_target(target, comparison, window_days, exempt):
    """Target adjusted for exempt days in the window, or None.

    None means "no adjustment applies" (unset target, no window, or
    a comparison exemptions do not scale) — judge against the
    nominal target. A fully exempt window returns 0.0: expected
    zero, unscored. Partial coverage scales proportionally, which
    matches cadence-style targets (sessions per week); a metric
    scheduled on specific weekdays is approximated, not exact.
    """
    if target is None or window_days is None or str(comparison) != "gte":
        return None
    if exempt <= 0:
        return float(target)
    remaining = max(window_days - exempt, 0)
    return float(target) * remaining / window_days


def derive_status(kind, target, comparison, value, expected_target=None):
    """Binary status; None for goals, unset targets, or missing values.

    expected_target (from derive_expected_target) replaces the
    nominal target when given; expected 0 is unscored — the
    opportunity did not exist that window, so a raw 0 is not a miss.

    The single backend authority for status judgment. The frontend
    mirror (web/src/pages/metrics/status.ts) exists only so sample
    data can be judged client-side; keep the two rules identical.
    """
    if str(kind) == "goal" or target is None or value is None \
            or comparison is None:
        return None
    judged = target if expected_target is None else expected_target
    if judged == 0:
        return None
    ok = {
        "gte": value >= judged,
        "lte": value <= judged,
        "eq": value == judged,
    }[str(comparison)]
    return "on_track" if ok else "behind"
