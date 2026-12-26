"""Buttons that reset what the plugin learned or measured, nothing saved, reloaded or handed
back: the "Reset comfort correction" button (answer J of 2026-09-27) — a value the running
session learns, set to 0 — and the two building-model resets (P-90, Y3), which forget the
measured heat loss or heating threshold so that it is fitted again from later days only — and,
W34, the two that undo them. An administrator or an automation presses all four, as "Heat hot
water now" is pressed (one rule, ``pressed_by``). The building model feeds the monitor only
(review question 11): its buttons exist with or without control. I22.2: "Heat hot water now",
which makes a hot-water request — the user's automation acts on it; nothing is written to the
boiler.
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized, UnknownUser
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import SmartBoilerConfigEntry, SmartBoilerCoordinator
from .core.parameters import ParameterKey
from .entity import ControlEntity, SmartBoilerEntity, feature_configured

PARALLEL_UPDATES = 1  # one press at a time

# P-90: each reset button and the measured value it forgets.
RESET_BUTTONS = (
    ("reset_loss_coefficient", ParameterKey.LOSS_COEFFICIENT),
    ("reset_heating_threshold", ParameterKey.HEATING_THRESHOLD),
)
# W34: each restore button and the value whose reset it undoes.
RESTORE_BUTTONS = (
    ("restore_loss_coefficient", ParameterKey.LOSS_COEFFICIENT),
    ("restore_heating_threshold", ParameterKey.HEATING_THRESHOLD),
)


async def pressed_by(entity: ButtonEntity) -> str | None:
    """W34-D2: who pressed — the Home Assistant user's ID of an administrator, or ``None`` for an
    automation (it carries no user). Any other person is refused, as "Heat hot water now" and its
    action refuse them: a user since deleted (``UnknownUser``) or one who is not an
    administrator (``Unauthorized``)."""
    context = entity._context  # the context Home Assistant gave this press
    user_id = None if context is None else context.user_id
    if not user_id:
        return None
    user = await entity.hass.auth.async_get_user(user_id)
    if user is None:
        raise UnknownUser(context=context)
    if not user.is_admin:
        raise Unauthorized(context=context)
    return user_id


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmartBoilerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = [
        ResetMeasuredButton(coordinator, key, parameter) for key, parameter in RESET_BUTTONS
    ]
    entities += [
        RestoreMeasuredButton(coordinator, key, parameter) for key, parameter in RESTORE_BUTTONS
    ]
    if coordinator.control is not None and feature_configured(
        coordinator, "reset_comfort_correction"
    ):
        # Only where there is a correction to reset: control that sets the water, with zones
        # and the correction on (the missing-data rule, Y4).
        entities.append(ResetCorrectionButton(coordinator))
    request = coordinator.hot_water_request
    if request is not None and request.available:
        # I22.2: only where the boiler type heats hot water.
        entities.append(HeatHotWaterNowButton(coordinator))
    coordinator.expect_entities("button", entities)
    async_add_entities(entities)


class ResetCorrectionButton(ControlEntity, ButtonEntity):
    """Sets the comfort correction to 0 in the running session (principle 13 (7)): the rise
    may start again under its rules. With control not holding the boiler the correction is
    already 0, and a press changes nothing. Unavailable while the control unit is not running,
    whatever the monitor does (P-02)."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "reset_comfort_correction")

    async def async_press(self) -> None:
        await self.control.async_reset_correction()


class ResetMeasuredButton(SmartBoilerEntity, ButtonEntity):
    """Forgets one measured building value — the heat loss or the heating threshold — which is
    then fitted again from the days that start after the press only (P-90). An entered value
    stays, and wins as before; no option changes, so nothing is reloaded or handed back. W34-D2:
    an administrator's press, or an automation's — one press costs weeks of days, so any other
    person is refused; it can be undone (``RestoreMeasuredButton``) and goes into the journal
    with who pressed."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, coordinator: SmartBoilerCoordinator, key: str, parameter: ParameterKey
    ) -> None:
        super().__init__(coordinator, key)
        self._parameter = parameter

    async def async_press(self) -> None:
        user_id = await pressed_by(self)
        await self.coordinator.async_reset_measured(self._parameter, user_id)


class RestoreMeasuredButton(SmartBoilerEntity, ButtonEntity):
    """W34: undoes the reset of one measured building value — the earlier days count again, and
    the next analysis, started at once, fits them with the days since. Unavailable while there
    is nothing to undo (no reset in force, over a year old, no earlier day kept under the
    settings in force); a press that comes anyway is refused in the user's language. Who may
    press is the reset's rule."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, coordinator: SmartBoilerCoordinator, key: str, parameter: ParameterKey
    ) -> None:
        super().__init__(coordinator, key)
        self._parameter = parameter

    @property
    def available(self) -> bool:
        data = self.coordinator.data
        return super().available and data is not None and self._parameter in data.resets

    async def async_press(self) -> None:
        user_id = await pressed_by(self)
        await self.coordinator.async_restore_measured(self._parameter, user_id)


# -- I22.2 (agent A): the hot-water request ---------------------------------------------------


class HeatHotWaterNowButton(SmartBoilerEntity, ButtonEntity):
    """I22.2: "Heat hot water now" makes a hot-water request, as the Boiler page's tile and the
    action do: an administrator's, or an automation's — any other person is refused, as the
    action refuses them. A press that is refused says why in the user's language. Nothing is
    written to the boiler: the user's automation acts on the request."""

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "heat_hot_water_now")

    @property
    def available(self) -> bool:
        return True  # the plugin's own request: it says itself why a press is refused

    async def async_press(self) -> None:
        await pressed_by(self)
        runner = self.coordinator.hot_water_request
        refused = "not_running" if runner is None else await runner.async_request()
        if refused is not None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=f"hot_water_request_{refused}"
            )


# -- end of I22.2 ---------------------------------------------------------------------------------
