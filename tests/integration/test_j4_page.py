"""J4's scenario P2 reads the Boiler page's commands on a test Home Assistant, and the boiler
diagnosis's attributes the page shows (``devenv/j4/page_checks.py``): its checks hold against the
plugin's real answers here, and each one finds what it is there to find — so a change to the
commands fails here first."""

# The fixtures ``rig`` and ``j4`` are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import importlib.util
import json
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.json import JSONEncoder

from custom_components.vtherm_smart_boiler.const import DOMAIN
from tests.test_j4_q5 import j4  # noqa: F401

from .harness import VT_HELPER
from .test_control import Rig, calling, rig, start  # noqa: F401
from .test_websocket import Client, connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

J4 = Path(__file__).resolve().parents[2] / "devenv" / "j4"
DAY = 86400.0


def _checks() -> ModuleType:
    spec = importlib.util.spec_from_file_location("j4_page_checks", J4 / "page_checks.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checks = _checks()


def _zones(installation: dict[str, Any]) -> list[str]:
    return [z["entity_id"] for c in installation["circuits"] for z in c["zones"]]


def _entities(hass: HomeAssistant) -> dict[str, str]:
    """The plugin's entities by translation key, as the runner reads them before a scenario."""
    return {
        e.translation_key: e.entity_id
        for e in er.async_get(hass).entities.values()
        if e.platform == DOMAIN and e.translation_key
    }


class OverWebSocket:
    """The runner's ``HA``, on the plugin's real commands — and Home Assistant's own, such as
    ``get_config``, as they are; an entity's state as the REST API gives it."""

    def __init__(
        self, client: Client, advance: Any = None, hass: HomeAssistant | None = None
    ) -> None:
        self.client = client
        self.advance = advance  # the test's clock moved on for the runner's waits
        self.hass = hass
        self.asked: list[str] = []
        self.answers: list[tuple[dict[str, Any], dict[str, Any]]] = []

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        assert self.hass is not None, "the runner reads a state: give Home Assistant"
        found = self.hass.states.get(entity_id)
        return None if found is None else json.loads(json.dumps(found.as_dict(), cls=JSONEncoder))

    async def wait(self, seconds: float) -> None:
        assert self.advance is not None, "the runner waits: give the test's clock"
        await self.advance(seconds)

    async def ws_cmd(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not payload["type"].startswith(f"{DOMAIN}/"):
            self.client.next_id += 1
            await self.client.ws.send_json({**payload, "id": self.client.next_id})
            own = await self.client.ws.receive_json()
            assert own["id"] == self.client.next_id
            return own["result"]
        fields = {k: v for k, v in payload.items() if k != "type"}
        command = payload["type"].removeprefix(f"{DOMAIN}/")
        self.asked.append(command)
        reply = await self.client.ask(command, **fields)
        self.answers.append((payload, reply))
        if not reply.get("success"):
            raise RuntimeError(f"{command}: {reply.get('error')}")
        return reply["result"]


async def test_p2_passes_on_the_plugins_real_answers(
    rig: Rig, hass_ws_client: Any, j4: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scenario itself, through the real commands: every check passes, the commands the
    page uses are each asked, and the draft leaves the stored options as they were."""
    run, _corrections = j4
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    zones = _zones((await client.ask("installation"))["result"])
    monkeypatch.setattr(run, "ZONES", tuple((z.removeprefix("climate."), 20.0) for z in zones))
    assert rig.entry is not None
    stored = copy.deepcopy(dict(rig.entry.options))
    # The rig starts at Home Assistant's local midnight: P2 waits out today's first minute.
    ha = OverWebSocket(client, advance=rig.advance, hass=rig.hass)
    r = run.Run(ha, _entities(rig.hass))
    await run.SCENARIOS["P2"](r)
    assert r.ok, r.notes
    assert set(ha.asked) == {
        "installation",
        "curve",
        "days",
        "burns",
        "hot_water",
        "hot_water_request",
    }
    assert any(n.startswith("ok   the diagnosis: as the page needs it") for n in r.notes)
    assert dict(rig.entry.options) == stored
    # L46: the last 24 h as the monitor's own, the page's windows, a reversed and a future one.
    burns = [(p, reply) for p, reply in ha.answers if p["type"].endswith("/burns")]
    assert [("start" in p, reply["success"]) for p, reply in burns] == [
        (False, True),
        *[(True, True)] * 4,
        (True, False),
        (True, False),
    ]
    assert [reply["error"]["code"] for _p, reply in burns[-2:]] == [
        "window_reversed",
        "window_outside",
    ]


# Home Assistant's time zone in the tests (``hass.config.time_zone``): local midnight at 08:00 UTC
# in January.
PACIFIC = ZoneInfo("US/Pacific")


async def test_p2_adds_up_the_days_in_home_assistants_zone(
    rig: Rig, hass_ws_client: Any, j4: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L46 (J4 on qas 69ece67): P2 asks the burns as the Burner tab asks them (I18) — today,
    yesterday and the 7 days by Home Assistant's local days —, and today, yesterday and the days
    before add up to the 7 days. A burn across midnight is whole and counts where it starts:
    yesterday's start, though today's window lists it too."""
    from aiohttp.web import WebSocketResponse

    run, _corrections = j4
    assert rig.hass.config.time_zone == "US/Pacific"
    # Connected before the clock moves on, past the access token's half hour; no heartbeat,
    # whose pongs no one reads while the clock jumps (as in ``test_j4_tank.py``).
    opened = WebSocketResponse.__init__

    def without_heartbeat(self: WebSocketResponse, *args: Any, **kwargs: Any) -> None:
        opened(self, *args, **{**kwargs, "heartbeat": None})

    monkeypatch.setattr(WebSocketResponse, "__init__", without_heartbeat)
    client = await connect(rig.hass, hass_ws_client)
    rig.freezer.move_to(datetime(2026, 1, 12, 23, 30, tzinfo=PACIFIC))
    await start(rig)
    for flame, minutes in ((False, 5), (True, 10), (False, 10), (True, 15), (False, 10)):
        rig.flame = flame  # yesterday 23:35–23:45, then 23:55–00:10 across midnight
        await rig.advance(minutes * 60)
    for flame, minutes in ((True, 10), (False, 10)):  # today 00:20–00:30
        rig.flame = flame
        await rig.advance(minutes * 60)
    zones = _zones((await client.ask("installation"))["result"])
    monkeypatch.setattr(run, "ZONES", tuple((z.removeprefix("climate."), 20.0) for z in zones))
    ha = OverWebSocket(client, hass=rig.hass)
    r = run.Run(ha, _entities(rig.hass))
    await run.SCENARIOS["P2"](r)
    assert r.ok, r.notes
    windows = [
        reply["result"]
        for p, reply in ha.answers
        if p["type"].endswith("/burns") and "start" in p and reply["success"]
    ]
    today, yesterday, earlier, week = windows
    midnight = datetime(2026, 1, 13, tzinfo=PACIFIC).timestamp()
    assert today["start"] == midnight
    assert (yesterday["start"], yesterday["end"]) == (midnight - DAY, midnight)
    assert week["start"] == midnight - 6 * DAY
    assert (earlier["start"], earlier["end"]) == (midnight - 6 * DAY, midnight - DAY)

    def by_start(answer: dict[str, Any]) -> int:
        return len([b for b in answer["burns"] if answer["start"] <= b["start"] < answer["end"]])

    assert [by_start(a) for a in (today, yesterday, earlier, week)] == [1, 2, 0, 3]
    assert len(today["burns"]) == 2  # the burn across midnight is listed, not counted


async def test_p2_fails_when_a_command_is_refused(rig: Rig, hass_ws_client: Any, j4: Any) -> None:
    """A command the page needs and cannot get does not pass: the scenario stops with its
    error, which the runner reports as a failure."""
    run, _corrections = j4
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)

    class Refusing(OverWebSocket):
        async def ws_cmd(self, payload: dict[str, Any]) -> dict[str, Any]:
            if payload["type"].endswith("/days"):
                raise RuntimeError("days: not_running")
            return await super().ws_cmd(payload)

    r = run.Run(Refusing(client), {})
    with pytest.raises(RuntimeError, match="days"):
        await run.SCENARIOS["P2"](r)


INSTALLATION: dict[str, Any] = {
    "circuits": [{"zones": [{"entity_id": "climate.a"}]}],
    "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
    "entities": {"control": "binary_sensor.control", "control_state": "sensor.control_state"},
    "curve": {
        "slope": 1.0,
        "shift": 0.0,
        "design_flow": 55.0,
        # I14.12: what the page may change, with the settings' bounds.
        "page": {
            "slope": {"min": 0.2, "max": 4.0, "step": 0.05, "unit": None},
            "shift": {"min": -15.0, "max": 15.0, "step": 0.5, "unit": "°C"},
        },
    },
    "vt_thresholds": {"devices": None, "power": None},
    "boiler": {"condensing_return": 51.0},  # I22.9: the heat source's, LPG's here
}


@pytest.mark.parametrize(
    ("change", "found"),
    [
        ({"circuits": []}, "no circuit"),
        ({"circuits": [{"zones": [{"entity_id": "climate.b"}]}]}, "zones"),
        ({"signals": {"flow": "sensor.flow"}}, "no signal flame"),
        ({"entities": {"control": "switch.control", "control_state": "sensor.s"}}, "control is"),
        ({"entities": {"control": "binary_sensor.c"}}, "control state is"),
        ({"curve": None}, "no curve"),
        ({"curve": {"slope": 1.0, "page": {"slope": {"min": 0.2}}}}, "cannot change slope"),
        ({"vt_thresholds": None}, "VT's thresholds"),
        ({"boiler": {"condensing_return": None}}, "condensing return"),
        ({"boiler": {"condensing_return": 75.0}}, "condensing return"),
    ],
)
def test_the_installation_check_finds(change: dict[str, Any], found: str) -> None:
    assert checks.installation_problems(INSTALLATION, ["climate.a"]) == []
    problems = checks.installation_problems(INSTALLATION | change, ["climate.a"])
    assert any(found in problem for problem in problems), problems


@pytest.mark.parametrize(
    ("answer", "found"),
    [
        ({"points": [[0, 40]], "problems": []}, "1 points"),
        ({"points": [[0, 40], [0]], "problems": []}, "not (outdoor"),
        ({"points": [[1, 40], [0, 39]], "problems": []}, "does not rise"),
        ({"points": [[0, 40], [1, 41]], "problems": []}, "water rises"),
        ({"points": [[0, 40], [1, 39]], "problems": ["hard_min"]}, "problems named"),
    ],
)
def test_the_curve_check_finds(answer: dict[str, Any], found: str) -> None:
    assert checks.curve_problems({"points": [[0, 40], [1, 39]], "problems": []}) == []
    assert any(found in problem for problem in checks.curve_problems(answer))


@pytest.mark.parametrize(
    ("draft", "found"),
    [
        ([[0, 40]], "points against"),
        ([[0, 39], [1, 40]], "cooler"),
        ([[0, 40], [1, 39]], "changes nothing"),
    ],
)
def test_the_draft_check_finds(draft: list[list[float]], found: str) -> None:
    saved = {"points": [[0, 40], [1, 39]]}
    assert checks.draft_problems(saved, {"points": [[0, 41], [1, 39]]}) == []
    assert any(found in p for p in checks.draft_problems(saved, {"points": draft}))


DAYS: dict[str, Any] = {
    "days": [{"start": 1.0}, {"start": 2.0}],
    "weeks": [dict.fromkeys(checks.WEEK_KEYS)],
    "signature": dict.fromkeys(checks.SIGNATURE_KEYS),
    "gas_unit": None,
}


@pytest.mark.parametrize(
    ("change", "found"),
    [
        ({"days": [{"start": 2.0}, {"start": 1.0}]}, "oldest first"),
        ({"weeks": [{}] * 13}, "weeks"),
        ({"weeks": [{"start": 0}]}, "a week lacks"),
        ({"signature": {"days": []}}, "signature"),
    ],
)
def test_the_days_check_finds(change: dict[str, Any], found: str) -> None:
    assert checks.days_problems(DAYS) == []
    assert any(found in problem for problem in checks.days_problems(DAYS | change))
    assert "no gas unit" in checks.days_problems({k: v for k, v in DAYS.items() if k != "gas_unit"})


BURN = {"start": 1.0, "end": 2.0, "kind": "ch", "start_seen": True, "end_seen": False}


@pytest.mark.parametrize(
    ("answer", "found"),
    [
        ({"at": None, "burns": [BURN]}, "before any analysis"),
        ({"at": "soon", "burns": []}, "analysed at"),
        ({"at": 5.0, "burns": None}, "burns:"),
        ({"at": 5.0, "burns": [BURN | {"end": 0.5}]}, "ends before"),
        ({"at": 5.0, "burns": [BURN | {"start": None}]}, "times"),
        ({"at": 5.0, "burns": [BURN | {"kind": "heat"}]}, "kind"),
        ({"at": 5.0, "burns": [BURN | {"end_seen": 1}]}, "edges"),
    ],
)
def test_the_burns_check_finds(answer: dict[str, Any], found: str) -> None:
    assert checks.burns_problems({"at": None, "burns": []}) == []
    assert checks.burns_problems({"at": 5.0, "burns": [BURN]}) == []
    assert any(found in problem for problem in checks.burns_problems(answer))


CHARGE = {"start": 1.0, "end": 2.0, "seconds": 1.0}
HOT_WATER = {
    "mapped": True,
    "last": CHARGE,
    "ongoing": CHARGE | {"end": None},
    "count": 2,
    "seconds": 60.0,
    "start_difference": {"kelvin": 5.5, "charges": 3},
}


@pytest.mark.parametrize(
    ("change", "found"),
    [
        ({"mapped": None}, "mapped"),
        ({"last": CHARGE | {"end": None}}, "last's end"),
        ({"ongoing": CHARGE}, "ongoing's end"),
        ({"last": {"start": "soon"}}, "last:"),
        ({"count": 1.5}, "today"),
        ({"start_difference": {"kelvin": None, "charges": 3}}, "start difference"),
    ],
)
def test_the_hot_water_check_finds(change: dict[str, Any], found: str) -> None:
    """I14.20: the charges as the page reads them; none mapped, nothing yet, is well too."""
    assert checks.hot_water_problems(HOT_WATER) == []
    nothing = {"mapped": False, "last": None, "ongoing": None, "count": 0, "seconds": 0.0}
    assert checks.hot_water_problems(nothing | {"start_difference": None}) == []
    assert any(found in problem for problem in checks.hot_water_problems(HOT_WATER | change))


REQUEST = {
    "available": True,
    "on": True,
    "asked_at": 1000.0,
    "until": 1300.0,
    "limit_s": 300.0,
    "refusal": "already_on",
    "last": {"asked_at": 10.0, "ended_at": 70.0, "outcome": "charge_started", "charge_at": 70.0},
}
REQUEST_OFF = {"on": False, "asked_at": None, "until": None, "refusal": None}


@pytest.mark.parametrize(
    ("change", "found"),
    [
        ({"available": None}, "available"),
        ({"on": "yes"}, "on:"),
        ({"available": False}, "not available"),
        ({"refusal": "busy"}, "refusal"),
        ({"refusal": None}, "on, and the refusal"),
        ({"limit_s": 0}, "limit"),
        ({"until": 1200.0}, "not the limit after the press"),
        ({"asked_at": None}, "on, asked at"),
        (REQUEST_OFF | {"asked_at": 1000.0}, "off, yet asked"),
        ({"last": {"asked_at": 10.0, "ended_at": 5.0, "outcome": "unknown"}}, "ended at"),
        ({"last": {"asked_at": 10.0, "ended_at": 20.0, "outcome": "done"}}, "last outcome"),
        ({"last": {"asked_at": 10.0, "ended_at": 20.0, "outcome": "charge_started"}}, "charge"),
        (
            {"last": {"asked_at": 10.0, "ended_at": 20.0, "outcome": "no_charge", "charge_at": 1}},
            "beside the outcome",
        ),
        ({"last": "charge_started"}, "last:"),
    ],
)
def test_the_request_check_finds(change: dict[str, Any], found: str) -> None:
    """I22: the hot-water request as the tile reads it; one off, none made yet, or not there
    with its reason, is well too."""
    assert checks.request_problems(REQUEST) == []
    assert checks.request_problems(REQUEST | REQUEST_OFF | {"last": None}) == []
    absent = REQUEST | REQUEST_OFF | {"available": False, "refusal": "no_hot_water", "last": None}
    assert checks.request_problems(absent) == []
    problems = checks.request_problems(REQUEST | change)
    assert any(found in problem for problem in problems), problems


RESTARTS = {
    "state": "ok",
    "readings": [],
    "facts": {
        "restarts_24h": 1,
        "restarts_7d": 1,
        "more": False,
        "last_restart": 500.0,
        "since": 100.0,
    },
    "lists": {},
    "notes": [],
}


@pytest.mark.parametrize(
    ("change", "facts", "found"),
    [
        ({"state": "unavailable"}, {}, "state"),
        ({"facts": None}, {}, "facts"),
        ({}, {"restarts_24h": 2}, "restarts_24h: 2, not 1"),
        ({}, {"restarts_24h": True}, "restarts_24h: True"),
        ({}, {"restarts_7d": None}, "restarts_7d: None"),
        ({}, {"more": True}, "more"),
        ({}, {"last_restart": None}, "last restart"),
        ({}, {"since": None}, "since"),
        ({}, {"since": 600.0}, "before the count began"),
    ],
)
def test_the_restarts_check_finds(
    change: dict[str, Any], facts: dict[str, Any], found: str
) -> None:
    """W29: C8's reading of the page's group after one restart; none yet is well with a count of
    0 and no last one."""
    assert checks.restarts_problems({"gateway": RESTARTS}, 1) == []
    none_yet = RESTARTS["facts"] | {"restarts_24h": 0, "restarts_7d": 0, "last_restart": None}
    assert checks.restarts_problems({"gateway": RESTARTS | {"facts": none_yet}}, 0) == []
    late = none_yet | {"last_restart": 500.0}
    assert checks.restarts_problems({"gateway": RESTARTS | {"facts": late}}, 0)
    group = RESTARTS | {"facts": RESTARTS["facts"] | facts} | change
    problems = checks.restarts_problems({"gateway": group}, 1)
    assert any(found in problem for problem in problems), problems


@pytest.mark.parametrize("answer", [None, {}, {"gateway": None}, "gateway"])
def test_the_restarts_check_finds_no_group(answer: Any) -> None:
    """W29: no answer, or no indicator picked: C8 says so rather than counting none."""
    assert any("no group" in problem for problem in checks.restarts_problems(answer, 0))


IGNITION = {
    "state": None,
    "readings": [
        {"signal": "failed_ignitions", "state": "ok", "value": 8},
        {"signal": "flame_losses", "state": "ok", "value": 2},
    ],
    "facts": {
        "failed_ignitions_24h": 3,
        "failed_ignitions_7d": 5,
        "flame_losses_24h": 1,
        "flame_losses_7d": 1,
    },
    "lists": {},
    "notes": [],
}
RISES = {"failed_ignitions": 3, "flame_losses": 1}
COUNTS = {"failed_ignitions": 8, "flame_losses": 2}


@pytest.mark.parametrize(
    ("change", "facts", "found"),
    [
        ({"facts": None}, {}, "facts"),
        ({"readings": None}, {}, "failed_ignitions: {}, not 8"),
        ({"readings": IGNITION["readings"][:1]}, {}, "flame_losses: {}, not 2"),
        ({"readings": [{"signal": "failed_ignitions", "state": "stale", "value": 8}]}, {}, "stale"),
        ({}, {"failed_ignitions_24h": 2}, "failed_ignitions in 24 h: 2, not 3"),
        ({}, {"flame_losses_24h": True}, "flame_losses in 24 h: True"),
        ({}, {"failed_ignitions_7d": 2}, "failed_ignitions in 7 days: 2"),
        ({}, {"flame_losses_7d": None}, "flame_losses in 7 days: None"),
    ],
)
def test_the_ignition_check_finds(
    change: dict[str, Any], facts: dict[str, Any], found: str
) -> None:
    """W29.8: Z7's reading of the card's counts."""
    assert checks.ignition_problems({"ignition": IGNITION}, RISES, COUNTS) == []
    group = IGNITION | {"facts": IGNITION["facts"] | facts} | change
    problems = checks.ignition_problems({"ignition": group}, RISES, COUNTS)
    assert any(found in problem for problem in problems), problems


@pytest.mark.parametrize("answer", [None, {}, {"ignition": None}, "ignition"])
def test_the_ignition_check_finds_no_group(answer: Any) -> None:
    """W29.8: no answer, or no count mapped: Z7 says so."""
    assert any("no group" in p for p in checks.ignition_problems(answer, RISES, COUNTS))


DIAGNOSIS = {
    "starts_method": "plain",
    "provisional": True,
    "provisional_cause": "days_without_bands",
    "days_read_back": 6,
    "reasons": [{"code": "starts", "window_days": 29.0, "triggers_days": 3.0}],
}


@pytest.mark.parametrize(
    ("change", "found"),
    [
        ({"starts_method": "weighted"}, "starts method"),
        ({"provisional_cause": "soon"}, "provisional cause"),
        ({"provisional": False}, "provisional False"),
        ({"provisional_cause": None}, "provisional True"),
        ({"days_read_back": -1}, "days read back"),
        ({"days_read_back": 1.5}, "days read back"),
        ({"reasons": [{"code": "condensing", "mean_return_days": 2.5}]}, "mean_return_days"),
    ],
)
def test_the_diagnosis_check_finds(change: dict[str, Any], found: str) -> None:
    """I22.10, I22.12, I22.14: the diagnosis's method, the cause of "provisional" exactly where
    it is provisional, the days read back and the spans; nothing before a diagnosis is well."""
    assert checks.diagnosis_problems(DIAGNOSIS) == []
    before = {"starts_method": None, "provisional": None, "provisional_cause": None}
    assert checks.diagnosis_problems(before | {"days_read_back": None, "reasons": []}) == []
    problems = checks.diagnosis_problems(DIAGNOSIS | change)
    assert any(found in problem for problem in problems), problems


# --- L46: the Burner tab's windows (I18) ---------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "zone", "today", "yesterday_h", "week_start"),
    [
        pytest.param(
            datetime(2026, 12, 6, 5, 22, tzinfo=ZoneInfo("UTC")),
            "UTC",
            datetime(2026, 12, 6, tzinfo=ZoneInfo("UTC")),
            24,
            datetime(2026, 11, 30, tzinfo=ZoneInfo("UTC")),
            id="the_bench_in_utc",
        ),
        pytest.param(
            datetime(2026, 3, 30, 12, tzinfo=ZoneInfo("Europe/Warsaw")),
            "Europe/Warsaw",
            datetime(2026, 3, 30, tzinfo=ZoneInfo("Europe/Warsaw")),
            23,  # the clocks went forward on 2026-03-29
            datetime(2026, 3, 24, tzinfo=ZoneInfo("Europe/Warsaw")),
            id="after_the_clocks_change",
        ),
    ],
)
def test_the_windows_are_the_pages(
    now: datetime, zone: str, today: datetime, yesterday_h: int, week_start: datetime
) -> None:
    """As ``frontend/src/range.ts`` builds them: today and the 7 days to now, yesterday the
    whole local day before today, and the days before it within the 7 days."""
    at = now.timestamp()
    windows = checks.burn_windows(at, zone)
    assert windows["today"] == (today.timestamp(), at)
    start, end = windows["yesterday"]
    assert end == today.timestamp()
    assert end - start == yesterday_h * 3600
    assert windows["days_7"] == (week_start.timestamp(), at)
    assert windows["earlier"] == (week_start.timestamp(), start)


WINDOW = (1000.0, 5000.0)
ANSWER: dict[str, Any] = {
    "at": 5000.0,
    "start": 1000.0,
    "end": 5000.0,
    "burns": [BURN | {"start": 900.0, "end": 1100.0}, BURN | {"start": 2000.0, "end": 2600.0}],
    "heating": {
        "starts": 1,
        "complete_burns": 1,
        "short_burns": 0,
        "very_short_burns": 0,
        "burn_s": 600.0,
    },
    "metrics": {},
}


@pytest.mark.parametrize(
    ("change", "found"),
    [
        ({"start": 900.0}, "outside the one asked"),
        ({"end": None}, "the window used"),
        ({"burns": [BURN | {"start": 6000.0, "end": 6100.0}]}, "outside the window"),
        ({"burns": [BURN | {"kind": "heat"}]}, "kind"),
        ({"heating": {"starts": 1}}, "heating"),
        ({"heating": None}, "heating"),
        ({"metrics": None}, "tiles"),
        ({"at": None}, "before any analysis"),
    ],
)
def test_the_window_check_finds(change: dict[str, Any], found: str) -> None:
    assert checks.window_problems(ANSWER, WINDOW) == []
    problems = checks.window_problems(ANSWER | change, WINDOW)
    assert any(found in problem for problem in problems), problems


def _window(start: float, end: float, starts: int, burn_s: float, burns: list[float]) -> dict:
    heating = dict(ANSWER["heating"]) | {"starts": starts, "burn_s": burn_s}
    listed = [BURN | {"start": b, "end": b + 60.0} for b in burns]
    return ANSWER | {"start": start, "end": end, "heating": heating, "burns": listed}


PARTS = [
    _window(300.0, 400.0, 1, 60.0, [350.0]),
    _window(200.0, 300.0, 2, 120.0, [210.0, 290.0]),
    _window(100.0, 200.0, 0, 0.0, [90.0]),  # one started before the 7 days: listed, not counted
]
WEEK = _window(100.0, 400.0, 3, 180.0, [90.0, 210.0, 290.0, 350.0])


@pytest.mark.parametrize(
    ("week", "slack_s", "found"),
    [
        (WEEK, 0.0, None),
        (_window(100.0, 400.0, 4, 180.0, [90.0, 210.0, 290.0, 350.0]), 0.0, "heating starts"),
        (_window(100.0, 400.0, 3, 180.0, [90.0, 210.0, 350.0]), 0.0, "burns"),
        (_window(100.0, 400.0, 3, 185.0, [90.0, 210.0, 290.0, 350.0]), 1.0, "burning time"),
        (_window(100.0, 400.0, 3, 185.0, [90.0, 210.0, 290.0, 350.0]), 6.0, None),
        (WEEK | {"heating": None}, 0.0, "cannot be added up"),
    ],
)
def test_the_sum_check_finds(week: dict, slack_s: float, found: str | None) -> None:
    """Today, yesterday and the days before add up to the 7 days: heating starts and burns
    counted where they start, exactly; burning time within the seconds between the asks (a
    burn running then grows)."""
    problems = checks.sum_problems(PARTS, week, slack_s)
    if found is None:
        assert problems == []
    else:
        assert any(found in problem for problem in problems), problems


@pytest.mark.parametrize(
    ("refused", "found"),
    [
        (None, "not refused"),
        ("burns: {'code': 'window_outside', 'message': 'x'}", "refused otherwise"),
    ],
)
def test_the_refusal_check_finds(refused: str | None, found: str) -> None:
    error = "burns: {'code': 'window_reversed', 'message': 'The window ends before it starts'}"
    assert checks.refusal_problems(error, "window_reversed") == []
    problems = checks.refusal_problems(refused, "window_reversed")
    assert any(found in problem for problem in problems), problems


# --- W46: Boiler now's three states, as V11 reads them (``now_problems``) -----------------------


def _now_shown(rig: Rig) -> dict[str, Any]:
    """What V11 reads of the plugin and VT's helper, from the entities as Home Assistant holds them
    — a state a string, a list an attribute — keyed as ``now_problems`` takes them."""
    control = rig.state("sensor", "control_state")
    called = rig.state("binary_sensor", "boiler_called")
    count = rig.state("sensor", "demand_count")
    helper = rig.hass.states.get(VT_HELPER)
    return {
        "helper": None if helper is None else helper.state,
        "state": control.state,
        "reasons": control.attributes.get("reasons"),
        "unknown_zones": control.attributes.get("unknown_zones"),
        "call_reason": control.attributes.get("call_reason"),  # Control state's
        "called": called.state,
        "count": count.state,
        "calling_zones": count.attributes.get("calling_zones"),
        "calling_circuits": count.attributes.get("calling_circuits"),
    }


async def _to_the_hold(rig: Rig) -> dict[str, Any]:
    """The rooms calling on VT's call with the burner burning (the first reading, returned); then
    every room satisfied and VT's helper off, 40 s into the hold of its "off"."""
    rig.flame = True
    rig.zones.set_helper("on")
    await rig.switch(True)
    await rig.advance(30)
    calls = _now_shown(rig)
    calling(rig, False)
    rig.zones.set_helper("off")
    await rig.advance(40)
    return calls


async def test_now_problems_finds_nothing_wrong_in_the_plugins_three_states(rig: Rig) -> None:
    """VT calls, VT's "off" held, then nothing calls — each state as the plugin really shows it
    in Home Assistant passes its phase of ``now_problems``, and not the other two."""
    await start(rig)
    calls = await _to_the_hold(rig)
    held = _now_shown(rig)
    await rig.advance(100)  # past the hold of 120 s
    none = _now_shown(rig)
    assert checks.now_problems("calls", calls) == [], calls
    assert checks.now_problems("held", held) == [], held
    assert checks.now_problems("none", none) == [], none
    assert held["reasons"]
    assert "vt_off_held" in held["reasons"]
    assert checks.now_problems("held", calls)
    assert checks.now_problems("none", held)
    assert checks.now_problems("calls", none)


async def test_now_problems_finds_demand_where_the_hold_s_reason_is_forced_back_to_it(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plugin before W46 said ``demand`` in the hold: the same hold, its reason mapped back,
    is found by the ``held`` phase — and the calling phase, which says ``demand``, still passes."""
    from custom_components.vtherm_smart_boiler.core import controller
    from custom_components.vtherm_smart_boiler.core.controller import Reason

    original = controller._want_heat

    def before_w46(*args: Any, **kwargs: Any) -> Any:
        heat, reason = original(*args, **kwargs)
        return heat, (Reason.DEMAND if reason == "vt_off_held" else reason)

    monkeypatch.setattr(controller, "_want_heat", before_w46)
    await start(rig)
    calls = await _to_the_hold(rig)
    held = _now_shown(rig)
    assert held["state"] == "heating"  # the hold itself is as before; only its reason differs
    assert checks.now_problems("calls", calls) == [], calls
    problems = checks.now_problems("held", held)
    assert problems, held
    assert any("demand" in problem for problem in problems), problems


async def test_now_problems_finds_a_room_unknown_to_the_plugin(rig: Rig) -> None:
    """A room whose state is unavailable shows in ``unknown_zones``: the hold's reading with it
    is not a clean one."""
    await start(rig)
    await _to_the_hold(rig)
    held = _now_shown(rig)
    assert checks.now_problems("held", held) == []
    held["unknown_zones"] = ["climate.living"]
    assert checks.now_problems("held", held)


async def test_now_problems_finds_vt_s_helper_gone_from_home_assistant(rig: Rig) -> None:
    """The helper removed: its reading is none, never a state — wrong in every phase."""
    await start(rig)
    await _to_the_hold(rig)
    rig.zones.set_helper(None)
    shown = _now_shown(rig)
    assert shown["helper"] is None
    for phase in ("calls", "held", "none"):
        assert checks.now_problems(phase, shown), phase
