"""The diagnosis's outdoor bands, weighed to a reference season (the owner's decision of
2026-11-30)."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.building import LoadModel
from custom_components.vtherm_smart_boiler.core.metrics import Share
from custom_components.vtherm_smart_boiler.core.season import (
    AVERAGE_SEASON,
    FIRM_SEASON_SEEN,
    BandFigures,
    SeasonReference,
    band_of,
    banded_load_share,
    reference_weights,
    weigh,
)

HOUR = 3600.0
DAY = 86400.0
# The Ecodesign average season in 5 K bands (Reg. 811/2013, Annex VII, Table 12).
AVERAGE_BANDS = {-10: 100, -5: 586, 0: 1553, 5: 1642, 10: 955, 15: 74}


def figures(starts: int, burn_s: float, **more: float | None) -> BandFigures:
    """A band's heating: ``starts`` burns over ``burn_s``, an hour of heating per start."""
    values: dict = {
        "heating_s": starts * HOUR,
        "full_rate_s": None,
        "condensing_s": 0.0,
        "condensing_basis_s": 0.0,
        "return_degree_s": None,
    }
    return BandFigures(starts, burn_s=burn_s, **(values | more))


def test_the_average_season_is_the_regulations_table() -> None:
    """Reg. 811/2013, Annex VII, Table 12, the average climate: 4,910 hours from −10 to +15 °C;
    in 5 K bands as the diagnosis weighs them."""
    assert sum(AVERAGE_SEASON.values()) == 4910
    assert (min(AVERAGE_SEASON), max(AVERAGE_SEASON)) == (-10, 15)
    weights, reference = reference_weights([])
    assert (weights, reference) == (AVERAGE_BANDS, SeasonReference.AVERAGE_CLIMATE)
    assert 0.6 == FIRM_SEASON_SEEN


@pytest.mark.parametrize(
    ("temperature", "band"),
    [(4.4, 0), (4.6, 5), (-0.4, 0), (-0.6, -5), (-5.6, -10), (15.0, 15), (-31.0, -30), (33.0, 30)],
)
def test_a_temperature_falls_in_the_band_of_its_whole_degree(temperature: float, band: int) -> None:
    """The day's outdoor seconds are kept per whole °C, rounded to the nearest and held within
    −30…+30 °C; a burn's band is taken the same way, so both agree."""
    assert band_of(temperature) == band


def test_the_houses_own_year_once_a_full_year_is_kept() -> None:
    """Days reaching back 52 weeks: the house's own year, its seconds below 16 °C (as the
    Ecodesign seasons end at 15 °C) in bands. One day short: the average climate still."""
    year = [
        (d * DAY, (d + 1) * DAY, ((-3, 0.5 * DAY), (12, 0.25 * DAY), (20, 0.25 * DAY)))
        for d in range(364)
    ]
    weights, reference = reference_weights(year)
    assert reference is SeasonReference.OWN_YEAR
    assert weights == {-5: 364 * 0.5 * DAY, 10: 364 * 0.25 * DAY}
    assert reference_weights(year[1:])[1] is SeasonReference.AVERAGE_CLIMATE
    summer = [(d * DAY, (d + 1) * DAY, ((20, DAY),)) for d in range(364)]
    assert reference_weights(summer)[1] is SeasonReference.AVERAGE_CLIMATE  # no heating range


def test_each_band_is_scaled_to_the_reference_seasons_hours() -> None:
    """A window with as much time at 0…4 °C as at 10…14 °C, 4 starts an hour of heating in the
    mild band and 1 in the cold one: the season weighs the cold band 1,553 hours against 955,
    with the heating each band's time holds. The unseen part: the bands with no heating —
    −10, −5, 5 and 15, 2,402 of 4,910 hours."""
    days = [((0, DAY), (10, DAY))]
    bands = [((0, figures(10, 10 * 1200.0)), (10, figures(40, 40 * 300.0)))]
    season = weigh(bands, days, AVERAGE_BANDS, SeasonReference.AVERAGE_CLIMATE)
    cold, mild = 1553 / DAY, 955 / DAY  # each band's scale: its hours over its time
    starts = cold * 10 + mild * 40
    heating = cold * 10 * HOUR + mild * 40 * HOUR
    assert season.starts_per_hour == pytest.approx(starts / (heating / HOUR))
    burnt = cold * 10 * 1200.0 + mild * 40 * 300.0
    assert season.start_loss == pytest.approx(3.2 * starts / (burnt + 17.0 * starts))
    assert season.unseen == pytest.approx(2402 / 4910)
    assert (season.condensing, season.mean_return) == (None, None)
    assert season.reference is SeasonReference.AVERAGE_CLIMATE


def test_the_burner_share_the_condensing_and_the_return_are_weighed_alike() -> None:
    """A band's time at full rate where known, else its burn time; the condensing share and the
    mean return over the bands that kept them, each weighed by its band's scale."""
    days = [((0, DAY), (10, DAY))]
    cold = figures(10, 6000.0, full_rate_s=2000.0, condensing_s=6000.0, condensing_basis_s=6000.0,
                   return_degree_s=40.0 * 6000.0)  # fmt: skip
    mild = figures(10, 6000.0, condensing_basis_s=6000.0)
    season = weigh([((0, cold), (10, mild))], days, AVERAGE_BANDS, SeasonReference.AVERAGE_CLIMATE)
    a, b = 1553 / DAY, 955 / DAY
    assert season.start_loss == pytest.approx(
        3.2 * (a + b) * 10 / (a * 2000.0 + b * 6000.0 + 17.0 * (a + b) * 10)
    )
    assert season.condensing == pytest.approx(a * 6000.0 / ((a + b) * 6000.0))
    assert season.mean_return == pytest.approx(40.0)


def test_a_band_beyond_the_reference_counts_as_its_nearest() -> None:
    """A cold spell at −15 °C lies outside the average season (−10…+15 °C): it is weighed as the
    coldest band, so its heating still counts; seen, that band is 2 % of the season."""
    days = [((-15, DAY),)]
    season = weigh([((-15, figures(24, 24 * 1800.0)),)], days, AVERAGE_BANDS,
                   SeasonReference.AVERAGE_CLIMATE)  # fmt: skip
    assert season.starts_per_hour == pytest.approx(1.0)
    assert season.unseen == pytest.approx(1 - 100 / 4910)


def test_nothing_weighed_without_heating_or_time() -> None:
    """No heating in the window: every band unseen, no figure; a band's heating with no time
    known for it counts nothing."""
    empty = weigh([()], [((5, DAY),)], AVERAGE_BANDS, SeasonReference.AVERAGE_CLIMATE)
    assert (empty.starts_per_hour, empty.start_loss, empty.unseen) == (None, None, 1.0)
    timeless = weigh([((5, figures(4, 1200.0)),)], [()], AVERAGE_BANDS,
                     SeasonReference.AVERAGE_CLIMATE)  # fmt: skip
    assert (timeless.starts_per_hour, timeless.unseen) == (None, 1.0)


def test_a_band_round_trips_and_an_unknown_figure_stays_unknown() -> None:
    band = figures(3, 900.0, full_rate_s=600.0, return_degree_s=None)
    assert BandFigures.from_dict(band.to_dict()) == band


def test_the_load_is_weighed_by_band_over_the_bands_seen() -> None:
    """Days as often at 0 °C as at 10 °C, the load at the 2.5 kW minimum at 2.5 °C: below it at
    10 °C only — weighed by the season, 955 of 1,553 + 955 hours, however many days of each were
    kept. A band above the heating threshold is no season; nothing below it, no share."""
    model = LoadModel(loss_coefficient=0.2, heating_threshold=15.0)
    seconds = ((0, 3 * DAY), (10, DAY), (17, DAY))
    share = banded_load_share(seconds, model, 2.5, AVERAGE_BANDS)
    assert share == Share(pytest.approx(955 / (1553 + 955)), 4 * DAY)
    assert banded_load_share(((16, DAY),), model, 2.5, AVERAGE_BANDS) == Share(None, 0.0)
