"""J4's B1, B3, B5 and B6 check the history's copy at a start (I14.23,
``devenv/j4/history_copy.py``): what the start read, from the plugin's diagnostics over Home
Assistant's REST API, and the Boiler page's days and burns before the stop and after the start.
Held here against the plugin's real diagnostics and commands across a real reload — on the
recorder stand-in of ``test_history_copy.py`` — and each check finds what it is there to find."""

# The fixture ``recorder`` is imported by name: each test's parameter of that name is the fixture
# pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import importlib.util
import logging
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from .test_history_copy import Recorder, _burns, _reload, _start, recorder  # noqa: F401
from .test_j4_page import OverWebSocket
from .test_websocket import Client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

J4 = Path(__file__).resolve().parents[2] / "devenv" / "j4"


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("j4_history_copy", J4 / "history_copy.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


history_copy = _module()


class Clients:
    """The runner's ``rest`` — the diagnostics over Home Assistant's REST API — and ``ws_cmd``,
    on the plugin's real commands, as an administrator. The recorder stand-in moves the clock by
    days, past an access token's half hour: each request gets a token made at its own time."""

    def __init__(self, hass: HomeAssistant, user: Any, credential: Any) -> None:
        self.hass, self.user, self.credential = hass, user, credential

    async def token(self) -> str:
        refresh = await self.hass.auth.async_create_refresh_token(
            self.user, "https://example.com/app", credential=self.credential
        )
        return self.hass.auth.async_create_access_token(refresh)

    async def open(self, hass_client_no_auth: Any, hass_ws_client: Any) -> tuple[Any, Any]:
        """Set up before the test client starts the web server, whose routes then freeze."""
        assert await async_setup_component(self.hass, "diagnostics", {})
        assert await async_setup_component(self.hass, "websocket_api", {})
        socket = await hass_ws_client(self.hass, access_token=await self.token())
        page = OverWebSocket(Client(socket)).ws_cmd
        client = await hass_client_no_auth()

        async def rest(
            method: str, path: str, body: dict[str, Any] | None = None
        ) -> tuple[int, Any]:
            headers = {"Authorization": f"Bearer {await self.token()}"}
            response = await client.request(method, path, json=body, headers=headers)
            try:
                return response.status, await response.json()
            except ValueError:
                return response.status, await response.text()

        return rest, page


@pytest.fixture
def clients(hass: HomeAssistant, hass_admin_user: Any, hass_admin_credential: Any) -> Clients:
    return Clients(hass, hass_admin_user, hass_admin_credential)


class Checked:
    """The runner's ``Run`` as ``check_kept`` uses it."""

    def __init__(self, rest: Any, page: Any) -> None:
        class Ha:
            pass

        self.ha = Ha()
        self.ha.rest = rest  # type: ignore[attr-defined]
        self.ha.ws_cmd = page  # type: ignore[attr-defined]
        self.notes: list[str] = []
        self.ok = True

    def check(self, cond: bool, what: str) -> bool:
        self.notes.append(("ok   " if cond else "FAIL ") + what)
        self.ok &= bool(cond)
        return bool(cond)

    def note(self, what: str) -> None:
        self.notes.append("     " + what)


async def test_a_reload_reads_the_copy_and_keeps_the_pages_days_and_burns(
    hass: HomeAssistant,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    clients: Clients,
    freezer: Any,
    recorder: Recorder,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """B1's checks after a real reload: the start read the copy, then the recorder from its end
    — as the diagnostics give it to the runner and the log line says — and the page's days and
    burns are those before it; the first start, which had no copy, is told apart."""
    caplog.set_level(logging.INFO)
    entry = await _start(hass, recorder, freezer)
    rest, page = await clients.open(hass_client_no_auth, hass_ws_client)
    first = await history_copy.history_start(rest, entry.entry_id, tries=1)
    assert history_copy.start_problems(first) == [
        "the copy not used: 'no copy yet'",
        "the recorder read from None",
    ]
    before = await history_copy.page_record(page)
    assert before["burns"]["burns"]  # two days of burns, one every half hour
    _burns(recorder, freezer, 1)
    stopped = dt_util.utcnow().timestamp()
    caplog.clear()
    await _reload(hass, entry)
    r = Checked(rest, page)

    async def log() -> str:
        return "\n".join(f"INFO [coordinator] {rec.getMessage()}" for rec in caplog.records)

    await history_copy.check_kept(r, entry.entry_id, before, stopped, log=log)
    assert r.ok, r.notes
    after = await history_copy.page_record(page, after=stopped, tries=1)
    assert after["days"] == before["days"]
    assert len(after["burns"]["burns"]) >= len(before["burns"]["burns"])


async def test_a_reload_that_lost_the_copy_is_found(
    hass: HomeAssistant,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    clients: Clients,
    hass_storage: dict[str, Any],
    freezer: Any,
    recorder: Recorder,
) -> None:
    """The copy gone before the start (as a crash before its first write leaves it): the start
    reads the recorder in full, and B1's check says so with the plugin's reason."""
    entry = await _start(hass, recorder, freezer)
    rest, page = await clients.open(hass_client_no_auth, hass_ws_client)
    before = await history_copy.page_record(page)
    stopped = dt_util.utcnow().timestamp()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    del hass_storage[f"vtherm_smart_boiler.{entry.entry_id}.history"]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    r = Checked(rest, page)
    await history_copy.check_kept(r, entry.entry_id, before, stopped)
    assert not r.ok
    assert r.notes[0].startswith("FAIL the history at the start from its copy (I14.23)")
    assert "the copy not used: 'no copy yet'" in r.notes[0]
    assert r.notes[1].startswith("ok   the page's days and burns kept across it")


DAY = {"start": 1000.0, "gas": 1.2, "settings": "a"}
BURN = {"start": 50_000.0, "end": 50_600.0, "kind": "ch", "start_seen": True, "end_seen": True}


def _burns_at(at: float, *burns: dict[str, Any]) -> dict[str, Any]:
    return {"at": at, "burns": list(burns)}


@pytest.mark.parametrize(
    ("after_days", "found"),
    [
        ([DAY], []),
        ([DAY, {"start": 87_400.0}], []),  # midnight passed: a newer day kept since
        ([], ["the day of 1000.0 is gone"]),
        ([DAY | {"gas": 1.3}], ["the day of 1000.0 changed"]),
        ([{"start": 500.0}, DAY], ["a day of 500.0 appeared among the older ones"]),
    ],
    ids=["same", "newer_day", "gone", "changed", "older_appeared"],
)
def test_the_days_must_be_those_kept_before(after_days: list[dict], found: list[str]) -> None:
    assert history_copy.days_problems([DAY], after_days) == found


@pytest.mark.parametrize(
    ("after", "same"),
    [
        (_burns_at(60_000.0, BURN), True),
        (_burns_at(60_000.0, BURN | {"end": 50_600.4}), True),  # to the second
        # F28: the runner's slack stays a second at both ends (the copy keeps milliseconds now, O14,
        # so a burn read from it is within a millisecond; an older record may still be a second).
        (_burns_at(60_000.0, BURN | {"start": 49_999.0, "end": 50_599.0}), True),
        (_burns_at(60_000.0, BURN | {"start": 49_998.9}), False),
        (_burns_at(60_000.0, BURN | {"end": 50_601.5}), False),
        (_burns_at(60_000.0), False),  # gone
        (_burns_at(60_000.0, BURN | {"kind": "dhw"}), False),
        (_burns_at(60_000.0, BURN | {"end_seen": False}), False),
        (_burns_at(60_000.0, BURN, BURN | {"start": 52_000.0, "end": 52_300.0}), False),
        (_burns_at(60_000.0, BURN, BURN), False),  # kept twice
        # Cut by the first analysis, or by the stop, or at the day's old end: not compared.
        (_burns_at(60_000.0, BURN, BURN | {"start": 58_500.0, "end": 59_100.0}), True),
        (_burns_at(60_000.0, BURN, BURN | {"start": 50_000.0 - 86_400.0 + 10_500.0}), True),
    ],
    ids=[
        "same",
        "to_the_second",
        "a_second_earlier",
        "start_over_a_second",
        "end_over_a_second",
        "gone",
        "kind",
        "edge_seen",
        "extra",
        "twice",
        "after_the_stop",
        "old_end",
    ],
)
def test_the_burns_must_be_those_before_where_both_cover_them(
    after: dict[str, Any], same: bool
) -> None:
    before = _burns_at(59_000.0, BURN)
    found = history_copy.burns_problems(before, after, stopped=59_200.0)
    assert (found == []) is same, found


def test_f28_a_burn_read_from_the_copy_is_the_same_burn() -> None:
    """F28 (J4 on qas 65d4f8d, B5): the copy then kept whole seconds, so after the reloads a burn
    read 1 s earlier at both ends once rounded — the same burn, not a problem; one 2 s off is one.
    The runner's slack of a second stays (O14: the copy keeps milliseconds now)."""
    before = _burns_at(59_000.0, BURN | {"start": 50_000.6, "end": 50_600.7})
    floored = _burns_at(60_000.0, BURN | {"start": 50_000.0, "end": 50_600.0})
    assert round(50_000.6) - 50_000 == 1  # what B5 compared, and failed on
    assert history_copy.burns_problems(before, floored, stopped=59_200.0) == []
    moved = _burns_at(60_000.0, BURN | {"start": 49_998.6, "end": 50_598.7})
    assert history_copy.burns_problems(before, moved, stopped=59_200.0) == [
        "burns before [(50000.6, 50600.7, 'ch', True, True)], "
        "after [(49998.6, 50598.7, 'ch', True, True)]"
    ]


def test_a_burn_the_second_moves_across_the_windows_edge_is_found() -> None:
    """A burn at the window's old end in one analysis and a second outside it in the other is
    still the same burn: looked for among all the other's."""
    since = 60_000.0 - 86_400.0 + 15 * 60.0  # the later analysis' day back, less the slack
    edge = BURN | {"start": since + 0.4, "end": since + 600.0}
    before = _burns_at(59_000.0, edge)
    after = _burns_at(60_000.0, edge | {"start": since - 0.6, "end": since + 599.0})
    assert history_copy.burns_problems(before, after, stopped=59_200.0) == []


def test_burns_never_analysed_are_a_problem() -> None:
    found = history_copy.burns_problems({"at": None, "burns": []}, _burns_at(1.0), stopped=0.0)
    assert found == ["not analysed: before None, after 1.0"]


@pytest.mark.parametrize(
    ("start", "found"),
    [
        (
            {"copy_used": True, "recorder_read_from": 5.0, "samples_total": 300},
            [],
        ),
        (None, ["no start read: None"]),
        (
            {
                "copy_used": False,
                "copy_not_used_because": "no copy yet",
                "recorder_read_from": None,
                "samples_total": 300,
            },
            ["the copy not used: 'no copy yet'", "the recorder read from None"],
        ),
        (
            {"copy_used": True, "recorder_read_from": 5.0, "samples_total": 0},
            ["0 samples kept"],
        ),
    ],
    ids=["from_the_copy", "not_done", "in_full", "empty"],
)
def test_the_start_must_read_the_copy(start: Any, found: list[str]) -> None:
    assert history_copy.start_problems(start) == found


@pytest.mark.parametrize(
    ("lines", "starts", "found"),
    [
        (["The history at the start, from its copy, then the recorder since x"], 1, []),
        (["The history at the start, from its copy"] * 3, 3, []),
        ([], 1, ["0 start lines, 1 starts"]),
        (
            ["The history at the start, from the recorder (copy not used: no copy yet)"],
            1,
            [
                "not from the copy: The history at the start, from the recorder (copy not used: "
                "no copy yet)"
            ],
        ),
    ],
    ids=["one", "three_reloads", "none", "in_full"],
)
def test_one_log_line_per_start_each_from_the_copy(
    lines: list[str], starts: int, found: list[str]
) -> None:
    text = "\n".join(["something else", *lines])
    assert history_copy.log_problems(text, starts) == found


def test_the_log_is_read_since_the_stop_for_the_plugins_line() -> None:
    command = history_copy.log_command("2026-11-30T10:00:00", "ha-test")
    assert command.startswith("docker logs --since 2026-11-30T10:00:00 ha-test 2>&1")
    assert "grep -a 'The history at the start'" in command
