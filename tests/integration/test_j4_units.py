"""J4's T1 (``devenv/j4/run.py``) as written, on the runner's ``HA`` in-process
(``j4_inprocess.py``) with the simulator's gateway and Home Assistant's own recorder — nothing
connects anywhere.

F29 (J4 on qas 9924a54, fixed in I17.2): after T1 — Home Assistant in US customary units for half
an hour, then back — E7's options save changed what the history is read from, so the plugin read
the recorder in full, and the half hour came back in °F taken as °C: the outdoor sensor was
taken for far off the weather and control skipped it, while T1 tolerated that alarm. T1 now
tolerates no alarm, makes the full read itself once back in °C — the entry started again with
its history's copy removed (``j4_faults.restart_with_stores``) — and watches for any outdoor
suspicion with control on (I17.5). It passes on the plugin, and fails on it as it was before
I17.2. VT's own temperature limits (``_vt_central_temps``) need VT's central configuration, which
the rig has not: they are taken as saved."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler import config_flow
from custom_components.vtherm_smart_boiler.core.history import UnitsSeen
from custom_components.vtherm_smart_boiler.core.signal_check import OutdoorStatus
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.sensor import BoilerSensor
from custom_components.vtherm_smart_boiler.units import shown_unit, stored_value

from .j4_inprocess import InProcessHA, OverTheNetwork, in_sequence, runner  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401

# The recorder is set up before Home Assistant's test instance, which it needs to be.
pytestmark = pytest.mark.usefixtures("recorder_mock", "enable_custom_integrations")

# How long the instance ran before T1: instance 6 had run about 2 hours when E7's save read the
# recorder in full; the half hour in °F weighs on the outdoor check's mean while the overlap is
# short.
RUNNING_BEFORE_S = 90 * 60.0


class _InTheUnitsShown(OverTheNetwork):
    """The runner's ``HA``; VT's zones report in the unit system Home Assistant is switched to,
    as VT does."""

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        result = await super().ws_cmd(payload)
        if payload.get("type") == "config/core/update" and "unit_system" in payload:
            self.rig.fahrenheit = payload["unit_system"] == "us_customary"
        return result


async def _t1(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
    control: dict[str, Any] | None = None,
) -> Any:
    """T1 on instance 1's base; ``control``: what the started entry's control section holds
    besides its base."""
    run = runner("run")

    async def vt_limits(_r: Any, _low: float, _high: float) -> dict[str, Any]:
        return {"type": "create_entry"}

    monkeypatch.setattr(run, "_vt_central_temps", vt_limits)

    async def running(rig: Rig) -> None:
        """Instance 1's base, running this long before T1: the outdoor check compares the
        sensor with the weather once they overlap 2 hours."""
        await start(rig, entry_options={"level": "advanced"}, **(control or {}))
        await rig.advance(RUNNING_BEFORE_S, step=60.0)

    _ha, done = await in_sequence(
        ("T1",),
        rig,
        runner,
        monkeypatch,
        clients,
        admin,
        started=running,
        ha_class=_InTheUnitsShown,
    )
    return done["T1"][1]


async def test_t1_reads_the_recorder_in_full_back_in_celsius(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """T1 passes, no alarm tolerated: back in °C the start read the recorder in full, the half
    hour in °F came back in °C, no outdoor suspicion came and the curve used the sensor."""
    r = await _t1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, r.notes
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    assert coordinator.start_read["copy_used"] is False  # read in full
    outdoor = [s.value for s in coordinator.history.signals[Signal.OUTDOOR] if s.value is not None]
    assert outdoor
    assert max(outdoor) < 10.0  # none of the half hour's 37.4 °F read as °C
    check = coordinator.outdoor_check(dt_util.utcnow().timestamp())
    assert check is not None
    assert check.status is OutdoorStatus.OK  # judged, the overlap long enough


async def test_t1_finds_f29_on_the_plugin_before_its_fix(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The plugin as it was before I17.2 — every recorded state read in its entity's unit now:
    T1's full read takes the half hour's 37.4 °F for 37.4 °C, and T1 finds the outdoor sensor
    suspected, as E7's save made it on the bench."""

    def nothing_seen(self: UnitsSeen, *_args: Any) -> UnitsSeen:
        return UnitsSeen()

    monkeypatch.setattr(UnitsSeen, "note", nothing_seen)
    monkeypatch.setattr(UnitsSeen, "resumed", nothing_seen)
    r = await _t1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    failed = [n.split(":")[0] for n in r.notes if n.startswith("FAIL")]
    # T1 always finds it back in °C, after the full read. In °F already, where T1 tolerated the
    # alarm before, the check raises it only once its overlap has grown: in some runs, not all
    # (CI on #343), so that one may be there or not; nothing else fails.
    assert "FAIL back in °C, read in full" in failed, r.notes
    assert set(failed) <= {
        "FAIL alarms ['alarm_outdoor_sensor_suspect']",
        "FAIL back in °C, read in full",
    }, r.notes


async def _t1_failures(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> list[str]:
    """T1's failed checks, each as its note."""
    r = await _t1(rig, runner, monkeypatch, clients, admin)
    return [n for n in r.notes if n.startswith("FAIL")]


async def test_t1_finds_f40_in_the_plugin_s_temperature_sensors(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L66: the plugin as it was before F40's fix — a temperature declares Home Assistant's unit
    and is not converted, 15 °C told as 15 °F: T1 finds the sensors wrong, and nothing else."""
    original = BoilerSensor.native_unit_of_measurement

    def declares_the_system_unit(self: BoilerSensor) -> str | None:
        if self._own_unit() == "°C":
            return shown_unit("°C", self.system)
        return original.fget(self)  # type: ignore[misc, no-any-return]

    monkeypatch.setattr(
        BoilerSensor, "native_unit_of_measurement", property(declares_the_system_unit)
    )
    failed = await _t1_failures(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    sensors = [n for n in failed if n.startswith("FAIL the plugin's temperature sensors in °F")]
    assert sensors, failed
    assert failed == sensors, failed


async def test_t1_finds_the_cutoff_texts_in_celsius_with_home_assistant_in_fahrenheit(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L66 (O8): the form's cut-off texts named in °C whatever the system's unit: T1 finds them,
    and nothing else."""
    original = config_flow.cutoff_placeholders
    monkeypatch.setattr(config_flow, "cutoff_placeholders", lambda _system: original("°C"))
    failed = await _t1_failures(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert failed
    assert all(n.startswith("FAIL 'Control mode''s cut-off texts in °F") for n in failed), failed


async def test_t1_finds_a_field_shown_unchanged_not_kept(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L66: a save in °F that takes every answer back from °F, also the band shown unchanged
    (1 K shown as 2 °F, taken back as 1.11 K): T1 finds the journal's band changed, and nothing
    else."""

    def converts_every_answer(
        user_input: dict[str, Any], shown: Any, system: str
    ) -> dict[str, Any]:
        answers = dict(user_input)
        for key, field in shown.items():
            value = answers.get(key)
            if isinstance(value, bool) or not isinstance(value, int | float):
                continue
            answers[key] = stored_value(float(value), field.unit, system, field.bounds)
        return answers

    monkeypatch.setattr(config_flow, "answers_in_own_units", converts_every_answer)
    failed = await _t1_failures(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert failed
    assert all(" °F journaled as " in n for n in failed), failed
    assert any("outdoor_cutoff_band" in n for n in failed), failed


def _cutoff_stored(rig: Rig) -> dict[str, Any]:
    """What the entry's options hold of the outdoor cut-off."""
    assert rig.entry is not None
    control = rig.entry.options["control"]
    keys = ("outdoor_cutoff", "outdoor_cutoff_temperature", "outdoor_cutoff_band")
    return {key: control.get(key) for key in keys}


async def test_t1_passes_with_the_cutoff_left_off_and_puts_it_back_on(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """An earlier scenario left the cut-off off: T1 sets it on at its defaults in °C before its
    saves in °F, so they store what they enter, and leaves it at 20 °C with 1 K, on."""
    r = await _t1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        control={"outdoor_cutoff": False},
    )
    assert r.ok, r.notes
    stored = _cutoff_stored(rig)
    assert stored["outdoor_cutoff"] is True
    assert stored["outdoor_cutoff_temperature"] in (None, 20.0)
    assert stored["outdoor_cutoff_band"] in (None, 1.0)


async def test_t1_with_the_cutoff_off_and_no_defaults_back_finds_its_saves_stored_nothing(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """Without the defaults put back first, a cut-off left off makes the saves in °F store
    nothing, and T1 does not pass: what the put-back is for."""

    async def nothing(_r: Any) -> None:
        return None

    monkeypatch.setattr(runner("cutoff"), "defaults_back", nothing)
    r = await _t1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        control={"outdoor_cutoff": False},
    )
    assert not r.ok, r.notes
    assert any(n.startswith("FAIL") and " °F journaled as " in n for n in r.notes), r.notes


async def test_t1_puts_the_cutoff_back_at_20_where_the_save_in_fahrenheit_fails(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The save of 68 °F fails after the one of 70 °F stored 21.11 °C: T1's ``finally`` puts the
    cut-off back at 20 °C with 1 K, in °C, whatever failed."""
    run = runner("run")
    original = run.save_options

    async def fails_at_68(rest: Any, entry_id: str, changes: Any, *args: Any, **kwargs: Any) -> Any:
        if changes.get("outdoor_cutoff_temperature") == 68.0:
            raise RuntimeError("the save refused")
        return await original(rest, entry_id, changes, *args, **kwargs)

    monkeypatch.setattr(run, "save_options", fails_at_68)
    with pytest.raises(RuntimeError, match="the save refused"):
        await _t1(
            rig,
            runner,
            monkeypatch,
            (hass_client_no_auth, hass_ws_client),
            (hass_admin_user, hass_admin_credential),
        )
    stored = _cutoff_stored(rig)
    assert stored["outdoor_cutoff"] in (None, True)
    assert stored["outdoor_cutoff_temperature"] == 20.0  # not the 21.11 of the save before
    assert stored["outdoor_cutoff_band"] in (None, 1.0)
    assert rig.hass.config.units is not None
    assert rig.hass.config.units.temperature_unit == "°C"
