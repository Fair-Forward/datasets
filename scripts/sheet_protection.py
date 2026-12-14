"""Protected ranges of the master Google Sheet, read once and checked per cell.

The service account cannot edit a protected cell or its note, and one such cell in a batch makes
the API refuse the whole batch. Every script that writes to the Sheet checks a cell here first.
"""


def read_protected(spreadsheet, worksheet):
    """The worksheet's protected ranges as (r0, r1, c0, c1, exceptions): zero-based, end-exclusive
    row and column bounds (None is unbounded), with the unprotected ranges inside each one."""
    def bounds(rng):
        return (rng.get('startRowIndex'), rng.get('endRowIndex'),
                rng.get('startColumnIndex'), rng.get('endColumnIndex'))

    named = {n.get('namedRangeId'): n.get('range') or {} for n in spreadsheet.list_named_ranges()}
    protected = []
    for item in spreadsheet.list_protected_ranges(worksheet.id):
        # A range protected by name has no 'range' of its own; an unknown name stays the whole sheet.
        rng = item.get('range') or named.get(item.get('namedRangeId')) or {}
        exceptions = tuple(bounds(u) for u in item.get('unprotectedRanges') or [])
        protected.append(bounds(rng) + (exceptions,))
    return protected


def is_protected(r, c, ranges):
    """r, c zero-based. ranges: (r0, r1, c0, c1) or (r0, r1, c0, c1, exceptions), where exceptions
    are the unprotected ranges inside a protected one, in the same shape as the bounds."""
    def inside(bounds):
        r0, r1, c0, c1 = bounds
        return all((start is None or value >= start) and (end is None or value < end)
                   for value, start, end in ((r, r0, r1), (c, c0, c1)))
    return any(inside(entry[:4]) and not any(inside(e) for e in (entry[4] if len(entry) > 4 else ()))
               for entry in ranges)
