"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``, "The form", fact 9): the
tab "Rooms and limits" on the page's path — ``settings`` reads it, ``settings/save`` opens a fresh
flow and sends the values the page holds. The rooms the fresh form offers may not be those the
page showed, so the page sends, for each list of ticks it shows, the choices it offered
(``offered``: by item, step and field).

Written from the plan, not from the code. A choice the page did not show keeps the value the fresh
form gives it; a page that sends no ``offered`` is answered as before; a room VT hands over
between the page's form and its save never becomes an exception.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest

from .assistants_audit_support import BATH
from .guard_support import SWITCH, running
from .room_limits_support import (
    FROST_KEPT,
    FROST_ROOMS,
    SMALL_ROOMS,
    STEP,
    house,
    limits_stored,
    relay_room,
    remove_room,
)
from .test_control import Rig, rig  # noqa: F401
from .test_settings_ws import answers, item_of, nothing_open, read, save, settings_client
from .test_websocket import Client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOLD = {SWITCH: True}


async def page_form(client: Client) -> dict[str, Any]:
    """The tab's form as the page reads it."""
    view = await read(client, language="en")
    form = item_of(view, STEP)["forms"][0]
    assert form["step_id"] == STEP
    return dict(form)


def offered_by(form: dict[str, Any], name: str) -> list[str]:
    """The choices the page shows for a field of a form: what it sends as ``offered``."""
    [field] = [item for item in form["fields"] if item["name"] == name]
    config = field["selector"]["select"]
    assert config["multiple"] is True
    return [
        str(option["value"] if isinstance(option, dict) else option) for option in config["options"]
    ]


def edit(form: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {STEP: {STEP: answers(form, **changes)}}


def shown(form: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    """``offered`` as the page builds it: for each list of ticks, its choices."""
    return {
        STEP: {
            STEP: {
                name: offered_by(form, name)
                for name in (SMALL_ROOMS, FROST_ROOMS)
                if any(item["name"] == name for item in form["fields"])
            }
        }
    }


async def open_house(rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any, **stored: Any):
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **stored)
    client = await settings_client(rig.hass, hass_ws_client)
    return living, bath, client


async def test_the_page_reads_the_tab_with_its_two_lists_ticked_as_the_form_ticks_them(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client, **{SMALL_ROOMS: []})
    form = await page_form(client)
    names = [item["name"] for item in form["fields"]]
    assert names.index(SMALL_ROOMS) < names.index(FROST_ROOMS)
    assert set(offered_by(form, FROST_ROOMS)) == {living, bath}
    assert set(form["values"][FROST_ROOMS]) == {living, bath}  # every room at first
    assert form["values"].get(SMALL_ROOMS) in (None, [])
    for item in form["fields"]:
        assert item["label"], item["name"]
        assert item["helper"], item["name"]
    assert nothing_open(rig.hass)


async def test_the_tab_is_not_read_while_the_hold_is_off(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    house(rig, monkeypatch)
    await running(rig, **{SWITCH: False})
    client = await settings_client(rig.hass, hass_ws_client)
    view = await read(client, language="en")
    assert STEP not in [item["item"] for item in view["items"]]
    form = item_of(view, "mode")["forms"][0]
    sent = {"mode": {"mode": answers(form)}}
    assert (await save(client, language="en", sections={STEP: {STEP: {}}, **sent}))["stop"][
        "kind"
    ] == "not_offered"
    assert nothing_open(rig.hass)


async def test_a_save_with_offered_stores_the_rooms_unticked_among_those_the_page_showed(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    result = await save(
        client,
        language="en",
        sections=edit(form, **{FROST_ROOMS: [living]}),
        offered=shown(form),
    )
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert limits_stored(rig) == {FROST_KEPT: [bath]}
    form = await page_form(client)
    assert form["values"][FROST_ROOMS] == [living]
    result = await save(
        client,
        language="en",
        sections=edit(form, **{FROST_ROOMS: [living, bath]}),
        offered=shown(form),
    )
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert limits_stored(rig) == {FROST_KEPT: []}
    assert nothing_open(rig.hass)


async def test_a_save_without_offered_is_answered_as_before(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    result = await save(client, language="en", sections=edit(form, **{FROST_ROOMS: [living]}))
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert limits_stored(rig) == {FROST_KEPT: [bath]}


async def test_a_page_that_changes_nothing_writes_nothing_with_offered_or_without(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    kept = {SMALL_ROOMS: [], FROST_KEPT: ["climate.not_handed_over_now"]}
    _living, _bath, client = await open_house(rig, monkeypatch, hass_ws_client, **kept)
    assert rig.entry is not None
    form = await page_form(client)
    before = copy.deepcopy(dict(rig.entry.options))
    for extra in ({}, {"offered": shown(form)}):
        result = await save(client, language="en", sections=edit(form), **extra)
        assert result == {"saved": True}
        await rig.hass.async_block_till_done()
        assert dict(rig.entry.options) == before


async def test_a_room_vt_hands_over_between_the_page_and_its_save_never_becomes_an_exception(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    cellar = relay_room(rig, "cellar")
    result = await save(
        client,
        language="en",
        sections=edit(form, **{FROST_ROOMS: [living, bath]}),
        offered=shown(form),
    )
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert FROST_KEPT not in limits_stored(rig)
    assert cellar in (await page_form(client))["values"][FROST_ROOMS]


async def test_a_room_the_page_did_not_show_stays_ticked_where_it_was_not_an_exception(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    """The page showed the living room alone: the bathroom keeps what the fresh form gives it."""
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    only_living = {STEP: {STEP: {FROST_ROOMS: [living]}}}
    result = await save(
        client, language="en", sections=edit(form, **{FROST_ROOMS: [living]}), offered=only_living
    )
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert FROST_KEPT not in limits_stored(rig)
    assert set((await page_form(client))["values"][FROST_ROOMS]) == {living, bath}


async def test_a_room_the_page_did_not_show_stays_an_exception_where_it_was_one(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, bath, client = await open_house(
        rig, monkeypatch, hass_ws_client, **{FROST_KEPT: [BATH]}
    )
    assert bath == BATH
    form = await page_form(client)
    only_living = {STEP: {STEP: {FROST_ROOMS: [living]}}}
    result = await save(
        client, language="en", sections=edit(form, **{FROST_ROOMS: [living]}), offered=only_living
    )
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert limits_stored(rig)[FROST_KEPT] == [BATH]


async def test_a_room_vt_takes_away_between_the_page_and_its_save_breaks_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    await remove_room(rig, "bath")
    result = await save(
        client,
        language="en",
        sections=edit(form, **{FROST_ROOMS: [living, bath]}),
        offered=shown(form),
    )
    assert "saved" in result
    assert nothing_open(rig.hass)
    assert bath not in limits_stored(rig).get(FROST_KEPT, [])


async def test_a_room_handed_over_after_the_page_read_is_no_exception_after_a_refusal_either(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    """The page marks both rooms that tell their opening as too small, and VT hands over a third
    (it tells none) after the page read: the first save stops on the refusal (every room that
    tells is marked); the form shown again has the third ticked as the fresh form holds it, so the
    page, saving it with one mark less, never makes it an exception."""
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    garage = rig.zones.add("garage", hvac_action="idle")
    first = await save(
        client,
        language="en",
        sections=edit(form, **{SMALL_ROOMS: [living, bath]}),
        offered=shown(form),
    )
    stop = first["stop"]
    assert (stop["kind"], stop["item"]) == ("errors", STEP)
    assert SMALL_ROOMS in stop["form"]["errors"]
    assert limits_stored(rig) == {}
    back = stop["form"]
    assert garage in back["values"][FROST_ROOMS]  # ticked, as the fresh form holds it
    assert {living, bath, garage} <= set(offered_by(back, FROST_ROOMS))
    second = await save(
        client,
        language="en",
        sections=edit(back, **{SMALL_ROOMS: [bath]}),
        offered=shown(back),
    )
    assert second == {"saved": True}
    await rig.hass.async_block_till_done()
    assert limits_stored(rig) == {SMALL_ROOMS: [bath]}  # no exception of any room
    assert nothing_open(rig.hass)


async def test_a_room_gone_from_vt_stops_the_first_save_and_the_second_goes_through(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    """The page ticked a room VT has taken away since: the first save stops (an answer naming a
    room that is not offered); the form shown again no longer has it among the answers, so the
    page's second save, of that very form, is saved."""
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    await remove_room(rig, "bath")
    first = await save(
        client,
        language="en",
        sections=edit(form, **{FROST_ROOMS: [living, bath]}),
        offered=shown(form),
    )
    assert "stop" in first, first
    assert limits_stored(rig) == {}
    back = first["stop"]["form"]
    assert bath not in back["values"].get(FROST_ROOMS, [])
    second = await save(
        client,
        language="en",
        sections=edit(back),
        offered=shown(back),
    )
    assert second == {"saved": True}
    await rig.hass.async_block_till_done()
    assert bath not in limits_stored(rig).get(FROST_KEPT, [])
    assert nothing_open(rig.hass)


async def test_an_exception_vt_does_not_hand_over_now_is_kept_by_the_pages_save(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, bath, client = await open_house(
        rig, monkeypatch, hass_ws_client, **{FROST_KEPT: ["climate.not_handed_over_now"]}
    )
    form = await page_form(client)
    assert set(offered_by(form, FROST_ROOMS)) == {living, bath}
    result = await save(
        client,
        language="en",
        sections=edit(form, **{FROST_ROOMS: [living]}),
        offered=shown(form),
    )
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert set(limits_stored(rig)[FROST_KEPT]) == {bath, "climate.not_handed_over_now"}


async def test_the_small_list_and_the_refusal_come_through_the_page(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    result = await save(
        client,
        language="en",
        sections=edit(form, **{SMALL_ROOMS: [living, bath]}),
        offered=shown(form),
    )
    stop = result["stop"]
    assert (stop["kind"], stop["item"]) == ("errors", STEP)
    assert list(stop["form"]["errors"]) == [SMALL_ROOMS]
    assert stop["form"]["error_texts"][SMALL_ROOMS]
    assert limits_stored(rig) == {}
    result = await save(
        client,
        language="en",
        sections=edit(form, **{SMALL_ROOMS: [bath]}),
        offered=shown(form),
    )
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert limits_stored(rig) == {SMALL_ROOMS: [bath]}


@pytest.mark.parametrize("answer", ["climate.fake_bath", 7, {"a": 1}, [None], [["x"]], "", True])
async def test_an_answer_that_is_no_list_of_rooms_is_refused_and_nothing_is_saved(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any, answer: Any
) -> None:
    _living, _bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    assert rig.entry is not None
    form = await page_form(client)
    before = copy.deepcopy(dict(rig.entry.options))
    for name in (SMALL_ROOMS, FROST_ROOMS):
        reply = await client.ask(
            "settings/save",
            language="en",
            sections=edit(form, **{name: answer}),
            offered=shown(form),
        )
        if reply["success"]:
            assert reply["result"]["saved"] is False, name
        assert dict(rig.entry.options) == before
    assert nothing_open(rig.hass)


async def test_an_answer_that_names_a_room_not_offered_is_refused_and_nothing_is_saved(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    living, _bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    assert rig.entry is not None
    form = await page_form(client)
    before = copy.deepcopy(dict(rig.entry.options))
    for name in (SMALL_ROOMS, FROST_ROOMS):
        result = await save(
            client,
            language="en",
            sections=edit(form, **{name: [living, "climate.other_maker"]}),
            offered=shown(form),
        )
        assert result["saved"] is False, name
        assert dict(rig.entry.options) == before
    assert nothing_open(rig.hass)


@pytest.mark.parametrize(
    "offered",
    [
        "climate.fake_bath",
        7,
        [STEP],
        {STEP: "x"},
        {STEP: ["x"]},
        {STEP: {STEP: "climate.fake_bath"}},
        {STEP: {STEP: {FROST_ROOMS: "climate.fake_bath"}}},
        {STEP: {STEP: {FROST_ROOMS: [None]}}},
        {STEP: {STEP: {FROST_ROOMS: [7]}}},
        {STEP: {STEP: {FROST_ROOMS: {"a": 1}}}},
    ],
    ids=repr,
)
async def test_an_offered_of_another_shape_is_refused_and_nothing_is_saved(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any, offered: Any
) -> None:
    living, _bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    assert rig.entry is not None
    form = await page_form(client)
    before = copy.deepcopy(dict(rig.entry.options))
    reply = await client.ask(
        "settings/save",
        language="en",
        sections=edit(form, **{FROST_ROOMS: [living]}),
        offered=offered,
    )
    assert reply["success"] is False
    assert reply["error"]["code"] == "invalid_format"
    assert dict(rig.entry.options) == before
    assert nothing_open(rig.hass)


async def test_an_offered_that_names_a_field_or_step_nobody_has_does_no_harm(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    """The page's claim changes no list it does not name: no crash, and the save goes on."""
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    claimed = {
        STEP: {STEP: {"no_such_field": ["a"], FROST_ROOMS: [living, bath]}},
        "no_such_item": {"no_such_step": {"field": ["b"]}},
    }
    result = await save(
        client, language="en", sections=edit(form, **{FROST_ROOMS: [living]}), offered=claimed
    )
    assert result == {"saved": True}
    await rig.hass.async_block_till_done()
    assert limits_stored(rig) == {FROST_KEPT: [bath]}
    assert nothing_open(rig.hass)


async def test_a_page_that_claims_a_room_the_form_never_offered_writes_no_exception_for_it(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    """Mixed up: the page says it offered a room that does not exist, and leaves it unticked."""
    living, bath, client = await open_house(rig, monkeypatch, hass_ws_client)
    form = await page_form(client)
    claimed = {STEP: {STEP: {FROST_ROOMS: [living, bath, "climate.ghost"]}}}
    result = await save(
        client,
        language="en",
        sections=edit(form, **{FROST_ROOMS: [living, bath]}),
        offered=claimed,
    )
    assert "saved" in result
    await rig.hass.async_block_till_done()
    assert "climate.ghost" not in limits_stored(rig).get(FROST_KEPT, [])
