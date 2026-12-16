"""Group photos that were taken together, so that a group never sits in two splits (AI-06).

Public datasets do not say where a photo was taken, but most file names hold the time. Photos
taken within two minutes of each other show the same spot. Photos that look alike are joined too,
which also covers files without a time in their name.
"""

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta

from phero_ml.readers import RawPhoto

MAX_GAP = timedelta(minutes=2)
SERIES = 50  # Camera numbers without a time, such as IMG_8052: 50 in a row are one session.

_TIME = re.compile(
    r"(20\d{2})[-_]?([01]\d)[-_]?([0-3]\d)(?:[-_]|-at-)?([0-2]\d)[_.]?([0-5]\d)[_.]?([0-5]\d)"
)
_DAY = re.compile(r"IMG-(20\d{6})-WA\d+")
_NUMBER = re.compile(r"^IMG_(\d{3,5})(?!\d)")


def taken_at(name: str) -> datetime | None:
    """The capture time in names such as PXL_20250922_054005695 or IMG_20240924_113753."""
    if (match := _TIME.search(name)) is None:
        return None
    try:
        return datetime(*(int(part) for part in match.groups()))  # type: ignore[arg-type]
    except ValueError:  # Digits that only look like a time.
        return None


def name_sessions(photos: Sequence[RawPhoto]) -> list[str]:
    """One session name per photo, from the file name alone."""
    sessions = [f"{photo.dataset}/{photo.original}" for photo in photos]
    timed: dict[str, list[tuple[datetime, int]]] = defaultdict(list)
    for index, photo in enumerate(photos):
        name = photo.original
        if day := _DAY.match(name):
            sessions[index] = f"{photo.dataset}/{day[1]}-whatsapp"
        elif time := taken_at(name):
            timed[photo.dataset].append((time, index))
        elif number := _NUMBER.match(name):
            sessions[index] = f"{photo.dataset}/IMG-{int(number[1]) // SERIES * SERIES:05d}"
    for dataset, rows in timed.items():
        rows.sort()
        previous = None
        for time, index in rows:
            if previous is None or time - previous > MAX_GAP:
                session = f"{dataset}/{time:%Y%m%d-%H%M%S}"
            sessions[index] = session
            previous = time
    return sessions


def join(names: Sequence[str], same: Iterable[tuple[int, int]]) -> list[str]:
    """Merge the sessions of photos that show the same thing. The first name in order wins."""
    parent = {name: name for name in names}

    def root(name: str) -> str:
        while parent[name] != name:
            parent[name] = parent[parent[name]]
            name = parent[name]
        return name

    for i, j in same:
        a, b = sorted((root(names[i]), root(names[j])))
        parent[b] = a
    return [root(name) for name in names]
