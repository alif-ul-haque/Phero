"""Fingerprint of a pile: the same pile again is recognised, another pile is not (FR-INT-02)."""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pytest

from phero.config import Settings
from phero.infrastructure.ai.tools.mat import (
    Fingerprint,
    _items_only,
    _straighten,
    decode_photo,
    find_mat,
    fingerprint,
    hash_distance,
)
from tests.agents.photos import Photo, jpeg, mat_photo, photograph, pile

SETTINGS = Settings(app_env="test")


def _fingerprint(photo: Photo) -> Fingerprint:
    seen = decode_photo(jpeg(photo))
    corners = find_mat(seen)
    assert corners is not None
    return fingerprint(seen, corners)


def _distance(new: Fingerprint, old: Fingerprint) -> int:
    return min(hash_distance(turn, old.value) for turn in new.turns)


@pytest.mark.parametrize("markers", [True, False])
def test_same_pile_from_another_angle_is_recognised(markers: bool) -> None:
    for seed in range(5):
        mat = pile(seed, markers=markers)
        first, again = (_fingerprint(photograph(mat, shot=seed * 2 + i)) for i in (0, 1))
        assert _distance(again, first) <= SETTINGS.phash_hold_max


@pytest.mark.parametrize("quarter_turns", [1, 2, 3])
def test_turning_the_phone_does_not_hide_the_pile(quarter_turns: int) -> None:
    mat = pile(3)
    first = _fingerprint(photograph(mat, shot=1))
    again = _fingerprint(np.rot90(photograph(mat, shot=2), quarter_turns))
    assert _distance(again, first) <= SETTINGS.phash_hold_max


@pytest.mark.parametrize("markers", [True, False])
def test_different_piles_on_the_same_mat_are_different(markers: bool) -> None:
    prints = [_fingerprint(photograph(pile(s, markers=markers), shot=1)) for s in range(8)]
    assert min(_distance(a, b) for a, b in combinations(prints, 2)) > SETTINGS.phash_hold_max


def test_mat_becomes_one_flat_colour_in_uneven_light() -> None:
    """Only the items may shape the fingerprint, not the mat or a shadow on it."""
    photo = photograph(pile(4), shot=1)
    corners = find_mat(photo)
    assert corners is not None
    grey, covered = _items_only(_straighten(photo, corners))
    _, pixels_per_colour = np.unique(grey, return_counts=True)
    assert pixels_per_colour.max() / grey.size == pytest.approx(1 - covered, abs=0.01)


def test_nearly_empty_mats_are_below_the_limit_for_comparing() -> None:
    for items in (0, 1, 2):
        covered = _fingerprint(photograph(pile(5, items=items), shot=1)).covered
        assert covered < SETTINGS.mat_min_covered
    assert _fingerprint(photograph(pile(5), shot=1)).covered > 2 * SETTINGS.mat_min_covered


def test_photo_without_the_whole_mat_has_no_corners() -> None:
    close_up = mat_photo()
    cropped = photograph(pile(1, markers=False), shot=1)[:, 500:]
    for photo in (close_up, cropped):
        assert find_mat(decode_photo(jpeg(photo))) is None


def test_hash_fits_a_signed_database_number() -> None:
    values = [t for s in range(3) for t in _fingerprint(photograph(pile(s), shot=1)).turns]
    assert all(-(2**63) <= v < 2**63 for v in values)
    assert hash_distance(-1, 0) == 64
    assert hash_distance(-(2**63), 2**63 - 1) == 64
