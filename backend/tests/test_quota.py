from datetime import date

import pytest

from backend.config import ASPECTS, CONFIG
from backend.providers.cloudflare import estimate_neurons
from backend.quota import Quota, estimate_runs
from backend.storage import make_storage


def test_pricing_uses_published_units():
    size = ASPECTS["1:1"]
    assert estimate_neurons(CONFIG.models["fast"], size, 8) == pytest.approx(96)
    assert estimate_neurons(CONFIG.models["fast"], size, 4) == pytest.approx(57.6)
    assert estimate_neurons(CONFIG.models["balanced"], size, 4) == pytest.approx(104.2)
    best = estimate_neurons(CONFIG.models["best"], ASPECTS["16:9"], 4)
    assert best == pytest.approx(1363.64)
    assert estimate_runs(CONFIG.cloudflare.daily_neurons, best) == 7


def test_quota_reservation_release_and_utc_reset(tmp_path):
    quota = Quota(make_storage(tmp_path), 100)
    today, tomorrow = date(2026, 11, 27), date(2026, 11, 28)
    assert quota.reserve(today, 75)
    assert quota.remaining(today) == 25
    assert not quota.reserve(today, 26)
    assert quota.reserve(today, 25)
    quota.release(today, 25)
    assert quota.remaining(today) == 25
    quota.mark_exhausted(today)
    assert quota.remaining(today) == 0
    assert not quota.reserve(today, 1)
    assert quota.remaining(tomorrow) == 100
