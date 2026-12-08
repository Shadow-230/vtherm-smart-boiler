"""The diagnosis's outdoor bands: each check that depends on the weather weighed to a season.

A month in midwinter and one in spring give a boiler different starts, burns and condensing, so
field studies judge a whole season or re-weight by outdoor temperature (Landry et al. 2016:
outdoor bins weighted by a typical year's hours). The owner's decision of 2026-11-30: each day
keeps its heating per 5 K outdoor band; the diagnosis scales each band to the hours a reference
season holds in it — the house's own kept year once a full year is kept, the Ecodesign average
climate until then (Reg. 811/2013, Annex VII, Table 12) — leaves out the bands the window has
not seen, spreading the weight over those it has, and says which share of the season it has
not seen; it stays provisional until it has seen ``FIRM_SEASON_SEEN`` of it.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Any

from .building import LoadModel
from .metrics import START_LIGHT_UP_S, START_LOSS_S, Share

DAY = 86400.0
BAND_K = 5  # the bands' width, as the monitor's outdoor bins
OUTDOOR_LOW, OUTDOOR_HIGH = -30, 30  # the whole °C a day keeps (``daily.outdoor_distribution``)
# Commission Delegated Regulation (EU) No 811/2013, Annex VII, Table 12, the average climate:
# hours a year at each outdoor temperature, 4,910 in all (none below −10 °C, none above 15 °C).
AVERAGE_SEASON: Mapping[int, float] = MappingProxyType(
    {
        -10: 1, -9: 25, -8: 23, -7: 24, -6: 27, -5: 68, -4: 91, -3: 89, -2: 165, -1: 173,
        0: 240, 1: 280, 2: 320, 3: 357, 4: 356, 5: 303, 6: 330, 7: 326, 8: 348, 9: 335,
        10: 315, 11: 215, 12: 169, 13: 151, 14: 105, 15: 74,
    }
)  # fmt: skip
SEASON_TOP = 15  # the house's own year counts its time up to here, as the Ecodesign seasons do
# The house's own year once the kept days reach back 52 weeks (they are kept for 365 days).
FULL_YEAR_S = 364 * DAY
# The plugin's choice: no publication sets how much of a season a diagnosis must have seen
# (searched with the diagnosis's window: ASHRAE Guideline 14, IPMVP, TEST, the SMETER guide,
# Landry et al. 2016, IEA EBC Annex 71). 60 %: about the two middle bands, 0 to 9 °C, which hold
# 65 % of the average season.
FIRM_SEASON_SEEN = 0.6


class SeasonReference(StrEnum):
    AVERAGE_CLIMATE = "average_climate"  # the Ecodesign average heating season
    OWN_YEAR = "own_year"  # the house's own kept year


def band_of(temperature: float) -> int:
    """The band of an outdoor temperature: its whole °C — rounded to the nearest and held within
    the ends a day keeps, as ``daily.outdoor_distribution`` keeps the seconds — floored to
    ``BAND_K``."""
    whole = min(OUTDOOR_HIGH, max(OUTDOOR_LOW, math.floor(temperature + 0.5)))
    return math.floor(whole / BAND_K) * BAND_K


@dataclass(frozen=True, slots=True)
class BandFigures:
    """A day's heating in one outdoor band — the burns that started at its temperatures: their
    starts, the clock-hour time with them, their burn time, at full rate where known, and the
    return over their burn time (the condensing share's parts and the return's integral, °C·s,
    where known)."""

    starts: int
    heating_s: float
    burn_s: float
    full_rate_s: float | None
    condensing_s: float
    condensing_basis_s: float
    return_degree_s: float | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> BandFigures:
        """A stored band; raises ``KeyError``, ``TypeError`` or ``ValueError`` when broken."""

        def optional(key: str) -> float | None:
            return None if data.get(key) is None else float(data[key])

        return cls(
            starts=int(data["starts"]),
            heating_s=float(data["heating_s"]),
            burn_s=float(data["burn_s"]),
            full_rate_s=optional("full_rate_s"),
            condensing_s=float(data["condensing_s"]),
            condensing_basis_s=float(data["condensing_basis_s"]),
            return_degree_s=optional("return_degree_s"),
        )


@dataclass(frozen=True, slots=True)
class Season:
    """The weather's criteria weighed to the reference season, and the share of its weight in
    bands the window held no heating in."""

    reference: SeasonReference
    unseen: float
    starts_per_hour: float | None
    start_loss: float | None
    condensing: float | None
    mean_return: float | None


def _bands(seconds: Iterable[tuple[int, float]], top: float = math.inf) -> dict[int, float]:
    """Seconds per whole °C, up to ``top``, summed per band."""
    found: dict[int, float] = {}
    for temperature, duration in seconds:
        if temperature <= top:
            band = band_of(temperature)
            found[band] = found.get(band, 0.0) + duration
    return found


def reference_weights(
    kept: Sequence[tuple[float, float, Iterable[tuple[int, float]]]],
) -> tuple[dict[int, float], SeasonReference]:
    """The reference season's hours per band: from ``kept`` — each kept day's start, end and
    seconds per whole °C — once those with temperatures reach back ``FULL_YEAR_S``, their time up
    to ``SEASON_TOP``; else the Ecodesign average season."""
    known = [(start, end, list(seconds)) for start, end, seconds in kept]
    known = [day for day in known if day[2]]
    if (
        known
        and max(end for _, end, _ in known) - min(start for start, _, _ in known) >= FULL_YEAR_S
    ):
        own = _bands((pair for _, _, seconds in known for pair in seconds), SEASON_TOP)
        if own:
            return own, SeasonReference.OWN_YEAR
    return _bands(AVERAGE_SEASON.items()), SeasonReference.AVERAGE_CLIMATE


def _nearest(band: int, weights: Mapping[int, float]) -> int:
    """A band beyond the reference season's counts as its nearest end."""
    return min(max(band, min(weights)), max(weights))


def weigh(
    bands: Sequence[Iterable[tuple[int, BandFigures]]],
    outdoor: Sequence[Iterable[tuple[int, float]]],
    weights: Mapping[int, float],
    reference: SeasonReference,
) -> Season:
    """The window's days — each one's band figures and seconds per whole °C — weighed to
    ``weights``: each band's figures scaled by the reference hours over the window's time in it,
    so the criteria are those of a season with the window's heating in each band. Bands with no
    heating, or no time, are left out; the share of the weight they hold is ``unseen``."""
    time: dict[int, float] = {}
    for seconds in outdoor:
        for band, duration in _bands(seconds).items():
            key = _nearest(band, weights)
            time[key] = time.get(key, 0.0) + duration
    starts = heating = burnt = condensing = basis = degrees = returned = 0.0
    seen: set[int] = set()
    for day in bands:
        for band, figures in day:
            key = _nearest(band, weights)
            if time.get(key, 0.0) <= 0:
                continue
            scale = weights.get(key, 0.0) / time[key]
            starts += scale * figures.starts
            heating += scale * figures.heating_s
            full = figures.burn_s if figures.full_rate_s is None else figures.full_rate_s
            burnt += scale * full
            condensing += scale * figures.condensing_s
            basis += scale * figures.condensing_basis_s
            if figures.return_degree_s is not None:
                degrees += scale * figures.return_degree_s
                returned += scale * figures.condensing_basis_s
            if figures.burn_s > 0:
                seen.add(key)
    total = sum(weights.values())
    unseen = sum(w for band, w in weights.items() if band not in seen) / total if total else 1.0
    return Season(
        reference,
        unseen,
        starts / (heating / 3600.0) if heating > 0 else None,
        START_LOSS_S * starts / (burnt + START_LIGHT_UP_S * starts) if starts > 0 else None,
        condensing / basis if basis > 0 else None,
        degrees / returned if returned > 0 else None,
    )


def _part(low: float, high: float, start: float, end: float) -> float:
    """The share of the degree ``[low, high)`` that lies within ``(start, end)``."""
    return max(0.0, min(high, end) - max(low, start)) / (high - low)


def banded_load_share(
    seconds: Iterable[tuple[int, float]],
    model: LoadModel,
    min_power_kw: float,
    weights: Mapping[int, float],
) -> Share:
    """The share of heating-season time with the load below the boiler's minimum power, band by
    band from the kept days' seconds per whole °C, weighed by the reference season over the
    bands that hold any heating-season time; its basis is that time.

    I22.11: a whole °C holds the readings within half a degree of it, taken as spread evenly
    over it: the heating threshold and the crossover each count only the part of a degree on
    their side — a degree counted whole across the crossover read the share up to about 10
    points high."""
    threshold = model.heating_threshold
    crossover = model.outdoor_at_load(min_power_kw)
    season: dict[int, float] = {}
    below: dict[int, float] = {}
    for temperature, duration in seconds:
        low, high = temperature - 0.5, temperature + 0.5
        in_season = _part(low, high, -math.inf, threshold)
        if in_season <= 0:
            continue
        key = _nearest(band_of(temperature), weights)
        season[key] = season.get(key, 0.0) + in_season * duration
        above = _part(low, high, crossover, threshold)
        if above > 0:
            below[key] = below.get(key, 0.0) + above * duration
    seen = {band: weights.get(band, 0.0) for band, time in season.items() if time > 0}
    total = sum(seen.values())
    value = (
        sum(w * below.get(band, 0.0) / season[band] for band, w in seen.items()) / total
        if total > 0
        else None
    )
    return Share(value, sum(season.values()))
