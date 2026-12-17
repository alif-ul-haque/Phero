"""Divide sessions over train, val and test."""

import hashlib
from collections import Counter, defaultdict
from collections.abc import Hashable, Iterable, Mapping, Sequence

SHARES = {"train": 0.8, "val": 0.1, "test": 0.1}


class LeakError(Exception):
    """Photos of one session ended up in more than one split."""


def split_sessions(
    sessions: Sequence[str],
    contents: Sequence[Iterable[Hashable]],
    shares: Mapping[str, float] = SHARES,
) -> dict[str, str]:
    """Give every session to one split.

    `contents` says what each photo counts for, for example its dataset and classes. Every split
    gets close to its share of each of these, so a rare class is not missing from the test set.
    The result depends only on the input: no random numbers, so everybody gets the same split.
    """
    load: dict[str, Counter[Hashable]] = defaultdict(Counter)
    for session, content in zip(sessions, contents, strict=True):
        load[session].update(content)
    total: Counter[Hashable] = Counter()
    for counts in load.values():
        total.update(counts)

    def order(session: str) -> tuple[float, str]:
        # Big sessions first: the small ones can still even things out afterwards.
        weight = sum(count / total[key] for key, count in load[session].items())
        return -weight, hashlib.sha256(session.encode()).hexdigest()

    placed: dict[str, Counter[Hashable]] = {name: Counter() for name in shares}
    result = {}
    for session in sorted(load, key=order):
        # The split that is furthest behind on what this session contains.
        def need(name: str, counts: Counter[Hashable] = load[session]) -> float:
            return sum(
                count / total[key] * (1 - placed[name][key] / (shares[name] * total[key]))
                for key, count in counts.items()
            )

        best = max(shares, key=need)
        # A session that is too big for a small split goes to the biggest one.
        if any(
            placed[best][key] + count > 1.5 * shares[best] * total[key] and count > 5
            for key, count in load[session].items()
        ):
            best = max(shares, key=lambda name: shares[name])
        placed[best].update(load[session])
        result[session] = best
    return result


def check_no_leak(sessions: Sequence[str], splits: Sequence[str]) -> None:
    """Stop the build when one session is in two splits."""
    seen: dict[str, str] = {}
    for session, split in zip(sessions, splits, strict=True):
        if seen.setdefault(session, split) != split:
            raise LeakError(f"{session} is in {seen[session]} and in {split}")
