"""The fixed values of ``docs/en/specification/scope.md`` §7's table "Fixed values (S-37)", pinned
where the plugin holds them (TB-17), and the clocks of ``const.py`` (TB-18).

Each row names its SCOPE row. A value changed in the code fails here; the test does not read the
table, so a value changed in the table alone does not: the table is then brought in line by hand.
"""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import (
    config,
    const,
    control,
    control_config,
    feature_manager,
    valve_writer,
    vtherm_link,
)
from custom_components.vtherm_smart_boiler import forecasts as forecasts_module
from custom_components.vtherm_smart_boiler.core import (
    alarms,
    comfort_rules,
    controller,
    critical_zone,
    curve,
    daily,
    diagnosis,
    guards,
    hand_back,
    heat,
    hot_water_request,
    limits,
    long_run,
    lowest_water,
    metrics,
    off_hold,
    readings,
    relay,
    season,
    signal_check,
    stops,
    valve_guard,
    valve_hold,
    zone_watch,
)
from custom_components.vtherm_smart_boiler.core import heat_now_return as old_heat_now
from custom_components.vtherm_smart_boiler.transport import writers

H = 3600.0
DAY = 24 * H

ROWS: list[tuple[str, Any, Any]] = [
    ("control step 10 s", const.CONTROL_TICK_SECONDS, 10),
    ("keep-alive 30 s", control_config.KEEPALIVE_S, 30.0),
    ("lowest OTGW CS 8 C", writers.OTGW_MIN_SETPOINT, 8.0),
    ("confirmation timeout 120 s", guards.CONFIRM_TIMEOUT_S, 120.0),
    ("confirmation tolerance 0.5 K", guards.TOLERANCE_K, 0.5),
    ("a bound written exactly beyond 0.05 K", guards.EXACT_K, 0.05),
    ("write interval at least 5 s", guards.MIN_WRITE_INTERVAL_S, 5.0),
    ("rewrite window 24 h", guards.REWRITE_WINDOW_S, DAY),
    ("hand-back retry 60 s", control.HAND_BACK_RETRY_S, 60.0),
    ("lost link: 5 min stale", controller.OUTAGE_LOST_S, 300.0),
    ("lost link: within 10 min", controller.OUTAGE_WINDOW_S, 600.0),
    ("lost link: back after 60 s", controller.OUTAGE_BACK_S, 60.0),
    ("VT's 'off' held 2 min", controller.VT_OFF_HOLD_S, 120.0),
    ("held through VT's delay: its length and 30 s", controller.VT_DELAY_MARGIN_S, 30.0),
    ("held through VT's delay: at most VT's 600 s", controller.VT_DELAY_MAX_S, 600.0),
    ("outdoor hold 1 h", curve.DEFAULT_HOLD_S, H),
    ("no reading: the last day's mean, 24 h", curve.DAY_MEAN_WINDOW_S, 24 * H),
    ("no reading: the mean needs 6 h recorded", curve.DAY_MEAN_MIN_S, 6 * H),
    ("outdoor time constant 3 h", curve.DEFAULT_TIME_CONSTANT_S, 3 * H),
    ("outdoor time constant 12 h with underfloor", curve.UNDERFLOOR_TIME_CONSTANT_S, 12 * H),
    ("stuck sensor: one value held 12 h", signal_check.STUCK_WINDOW_S, 12 * H),
    ("stuck sensor: the weather moves 3 K", signal_check.STUCK_WEATHER_RANGE_K, 3.0),
    ("stuck sensor: a weather value under 1 min left out", signal_check.STUCK_SAME_MOMENT_S, 60.0),
    ("stuck sensor: deviation 6 K", signal_check.DEFAULT_MAX_DEVIATION_K, 6.0),
    ("stuck sensor: 2 h of overlap", signal_check.MIN_OVERLAP_S, 2 * H),
    ("comfort correction +3 K", controller.CORRECTION_MAX_K, 3.0),
    ("comfort correction 30 min per K", controller.CORRECTION_RISE_S, 1800.0),
    ("comfort correction 3 h at the edge", controller.CORRECTION_LIMIT_S, 3 * H),
    ("comfort correction: 1 K over stops the rise", controller.OVERHEAT_K, 1.0),
    ("comfort correction: satisfied below 70 %", controller.SATISFIED, 0.7),
    ("comfort correction: short by 0.3 K", controller.SHORT_K, 0.3),
    ("comfort correction at most 3 K a day", controller.CORRECTION_DAY_K, 3.0),
    # I13.3: the correction's pace and its trim below the curve.
    ("comfort correction: short for 2 of the room's cycles", comfort_rules.HELD_CYCLES, 2),
    ("comfort correction: short for 60 min at least", comfort_rules.HELD_S, H),
    ("comfort correction: 4 cycles of the slowest room per K", comfort_rules.RISE_CYCLES, 4),
    ("comfort correction: a cycle not known counts 15 min", comfort_rules.DEFAULT_CYCLE_S, 900.0),
    ("comfort correction: the trim at most 3 K", comfort_rules.TRIM_MAX_K, 3.0),
    ("comfort correction: the trim 2 h per K at the fastest", comfort_rules.TRIM_S, 2 * H),
    ("comfort correction: the trim at most 3 K a day", comfort_rules.TRIM_DAY_K, 3.0),
    ("a zone takes heat above 5 % open", readings.ZONE_OPEN, 0.05),
    ("heat available: the flow 2 K above the return", heat.RETURN_MARGIN_K, 2.0),
    ("heat available: 3 K above the room without a return", heat.ROOM_MARGIN_K, 3.0),
    ("heat available: 1 K hysteresis", heat.HYSTERESIS_K, 1.0),
    ("a zone saturated at 95 %", readings.ZONE_SATURATED, 0.95),
    ("plausible room reading -30 to 45 C", limits.PLAUSIBLE_ROOM, (-30.0, 45.0)),
    # I12.10: the alarm "handed back in frost" without frost options (frost protection is VT's).
    ("handed back in frost below 5 C", limits.FROST_ALARM_LIMIT, 5.0),
    ("handed back in frost cleared at 7 C", limits.FROST_ALARM_RELEASE, 7.0),
    # I12.10: the critical zone's window rule (the user's decision of 2026-11-25).
    ("window rule: warming 0.2 K", critical_zone.WARMING_K, 0.2),
    ("window rule: within 30 min", critical_zone.WARMING_S, 1800.0),
    ("window rule: back within 0.3 K", critical_zone.BACK_K, 0.3),
    ("window rule: a reading a minute", critical_zone.READING_S, 60.0),
    # The owner, 2027-01-01: 3 minutes while the burner burns, 5 from the flame going out (or with
    # the flame never known), and 8 of the whole stretch at the latest.
    ("low-flow warning after 3 min while the burner burns", alarms.LOW_FLOW_BURNING_S, 180.0),
    ("low-flow warning after 5 min from the flame out", alarms.LOW_FLOW_HOLD_S, 300.0),
    ("low-flow warning after 8 min at the latest", alarms.LOW_FLOW_LONGEST_S, 480.0),
    ("recognition period at most 10 min", zone_watch.RECOGNITION_S, 600.0),
    ("recognition grace 10 min", zone_watch.GRACE_S, 600.0),
    ("relay out of reach 5 min", relay.RELAY_UNREACHABLE_S, 300.0),
    ("untraced fall-back window 60 min", guards.FALL_BACK_WINDOW_S, H),
    ("a send explains a fall-back within 120 s", guards.EXPLAINED_S, 120.0),
    ("a relay's power-cut state: warning at 3", relay.RESTARTS_ANSWERED, 3),
    ("a relay's power-cut state: within 24 h", relay.RESTART_WINDOW_S, DAY),
    ("VT's activation delay shown up to 60 s past its end", control.VT_DELAY_SLACK_S, 60.0),
    ("off at least 1 K below the lowest", control_config.OFF_BELOW_LOWEST_K, 1.0),
    ("off refused within 0.5 K of a hand-back", control_config.OFF_NEAR_HAND_BACK_K, 0.5),
    ("relay check 5 min", relay.RELAY_CHECK_S, 300.0),
    ("relay timer's lapse within 60 s", relay.TIMER_TOLERANCE_S, 60.0),
    ("relay timer's lapse at most 3x", relay.TIMER_MULTIPLES, 3),
    ("relay not taking commands: 3 checks", relay.RELAY_NOT_TAKEN_CHECKS, 3),
    ("held values resent every 5 min", guards.HELD_REFRESH_S, 300.0),
    ("commands lost at 3", guards.LOSSES_FOR_WARNING, 3),
    ("commands lost within 24 h", guards.LOSS_WINDOW_S, DAY),
    ("trace window 5 min", guards.TRACE_WINDOW_S, 300.0),
    ("a difference judged after 2 steps", guards.STEADY_STEPS, 2),
    ("ignored from the start: the first 3 sends", guards.START_ATTEMPTS, 3),
    ("clipped: sent values 1 K apart", guards.CLIP_SPREAD_K, 1.0),
    ("confirmation missing after 5 min", guards.CONFIRMATION_MISSING_S, 300.0),
    ("an echo not judged within 2 min of a draw", guards.DRAW_QUIET_S, 120.0),
    ("a hand-back taken after 2 retries", hand_back.FOREIGN_CHECKS, 2),
    ("an alarm level counts once held 5 min", alarms.ALARM_HOLD_S, 300.0),
    ("a notification closes after 60 min", alarms.NOTICE_CLOSE_S, 3600.0),
    ("an unknown input held 60 min", alarms.UNKNOWN_HOLD_S, 3600.0),
    ("timeout hand-back released within 0.5 K", hand_back.RELEASE_TOLERANCE_K, 0.5),
    ("hand-back failed 3 min after the timeout", hand_back.TIMEOUT_RELEASE_S, 180.0),
    ("relay proof-of-heat window 30 min", relay.PROOF_WINDOW_S, 1800.0),
    ("the late report's wait 60 s at the start", control.START_GRACE_S, 60.0),
    ("the stop's whole hand-back within 15 s", control.STOP_BUDGET_S, 15.0),
    ("each write at the stop capped at 3 s", control.STOP_WRITE_TIMEOUT_S, 3.0),
    ("the stop's read-back wait 10 s", control.STOP_REPORT_WAIT_S, 10.0),
    ("a held release's alarm after 10 s", hand_back.HELD_UNCONFIRMED_S, 10.0),
    ("3 checks with hot water unknown", hand_back.FOREIGN_CHECKS_DHW_UNKNOWN, 3),
    ("none within 120 s of a draw", hand_back.DHW_QUIET_S, 120.0),
    ("the blocker-stopped-heating issue after 60 s", control.STOPPED_HEATING_S, 60.0),
    ("a joint fall-back within 20 s", guards.JOINT_FALL_BACK_S, 20.0),
    ("circuit-alarm hysteresis 1 K", alarms.CIRCUIT_ALARM_HYSTERESIS_K, 1.0),
    # I14.11: the curve as boiler makers set it, from a fixed 20 °C room reference.
    ("the curve's room reference", curve.CURVE_ROOM_C, 20.0),
    ("the slope held at -15 °C inside", curve.CURVE_REFERENCE_OUTDOOR_C, -15.0),
    ("the slope's bounds", curve.SLOPE_BOUNDS, (0.2, 4.0)),
    ("the shift's bounds", curve.SHIFT_BOUNDS, (-15.0, 15.0)),
    ("a fixed mild bend of 1.2 (the owner's answer 1b)", curve.CURVE_BEND, 1.2),
    ("the 25 C migration floor", control_config.MIGRATED_HARD_MIN, 25.0),
    # The owner's decision of 2026-11-30: the lowest water by the boiler's technology.
    ("the lowest water: 20 C condensing", limits.LOWEST_WATER_CONDENSING, 20.0),
    ("the lowest water: 40 C low-temperature", limits.LOWEST_WATER_LOW_TEMPERATURE, 40.0),
    ("the lowest water: 10-75 C", control_config.CONTROL_BOUNDS["hard_min"], (10.0, 75.0)),
    ("a flow rise of 5 K as proof of heat", relay.PROOF_FLOW_RISE_K, 5.0),
    ("20 remembered contexts", relay.CONTEXTS_KEPT, 20),
    ("50 % known flame", alarms.KNOWN_SHARE, 0.5),
    ("the limit - 2", alarms.COUNT_CLEAR_MARGIN, 2),
    ("2 K", alarms.SETPOINT_REACHED_K, 2.0),
    ("a 10-K slope span", alarms.SLOPE_MIN_SPAN_K, 10.0),
    ("0.05 bar/K", alarms.SLOPE_MAX_BAR_PER_K, 0.05),
    ("40 C", alarms.REFERENCE_FLOW, 40.0),
    ("0.1 bar", alarms.ADD_WATER_HYSTERESIS_BAR, 0.1),
    ("a pressure sample every 10 min", alarms.PRESSURE_SAMPLE_S, 600.0),
    ("after 10 min without a flame", alarms.QUIET_FLAME_S, 600.0),
    ("forecast call timeout 30 s", forecasts_module.FORECAST_CALL_TIMEOUT_S, 30.0),
    ("the control switch's restore waited 60 s", control.RESTORE_WAIT_S, 60.0),
    ("a write's timeout 10 s", writers.WRITE_TIMEOUT_S, 10.0),
    ("a control step counts 60 s at most", controller.MAX_STEP_S, 60.0),
    ("add water accepted within 0.1-2.0 bar", alarms.ADD_WATER_RANGE_BAR, (0.1, 2.0)),
    ("the oldest VT 10.6.5, whose manifest says 10.6.4", vtherm_link.VT_OLDEST, "10.6.4"),
    ("the oldest VT as the user is told", vtherm_link.VT_OLDEST_SHOWN, "10.6.5"),
    ("the reload-VT issue after 15 min", feature_manager.RELOAD_GRACE_S, 900),
    ("after 1 min where Home Assistant already ran", feature_manager.RELOAD_GRACE_RUNNING_S, 60),
    ("a day counts when 90 % of it is known", daily.FIT_COVERAGE, 0.9),
    ("the read-back waiting issue after 5 min", control.READ_BACK_WAIT_S, 300.0),
    # I14.15: the boiler stops once the rooms are warm.
    # I20.1: a stop is a rest longer than one room-control period, 10 min at the least.
    ("a stop: nothing asks for heat over 10 min at least", stops.REST_MIN_S, 10 * 60.0),
    ("rooms keep calling after 6 h without a rest", stops.KEEP_CALLING_S, 6 * H),
    ("a room short by 0.5 K or more", stops.BELOW_K, 0.5),
    ("the shares over the last day", stops.SHARE_S, 24 * H),
    ("a share rests on 1 h known at least", stops.MIN_KNOWN_S, H),
    # I16.1: the long burn put right (the scope's table with I16.5).
    ("readings meet a threshold within 0.005 K", readings.READING_TOLERANCE_K, 0.005),
    ("long burn: an underfloor room judged over 6 h", long_run.UNDERFLOOR_RUN_S, 6 * H),
    ("long burn: a window open over 10 min pauses it", long_run.WINDOW_PAUSE_S, 600.0),
    ("long burn: the window's hold at most 1 h", long_run.WINDOW_HOLD_S, H),
    ("long burn: 6 h for an underfloor room", long_run.UNDERFLOOR_WINDOW_HOLD_S, 6 * H),
    # I14.14: the monitor's judgements, with no field.
    ("frequent starts: the alarm above 12 in an hour", alarms.DEFAULT_FREQUENT_STARTS_PER_HOUR, 12),
    # The owner's decision of 2026-11-30: the monitor on the published evidence.
    ("frequent starts: 2-min burns after the anti-cycling time", alarms.ANTI_CYCLING_BURN_MIN, 2.0),
    ("the anti-cycling time 0-60 min", alarms.ANTI_CYCLING_RANGE_MIN, (0.0, 60.0)),
    ("frequent starts: a warning above 6 an hour", alarms.SUSTAINED_STARTS_PER_HOUR, 6),
    ("frequent starts: the warning over 3 h", alarms.SUSTAINED_S, 3 * H),
    ("unstable ignition: a burn under a minute", alarms.DEFAULT_UNSTABLE_BURN_S, 60.0),
    ("unstable ignition: more than 2 in one call", alarms.UNSTABLE_BURNS_PER_CALL, 2),
    ("unstable ignition: within 15 min, the call unknown", alarms.UNSTABLE_CLUSTER_S, 900.0),
    ("unstable ignition: a count's rise above 2 a day", alarms.COUNTER_RISES_PER_DAY, 2),
    ("unstable ignition: a rise on 2 days", alarms.COUNTER_RISE_DAYS, 2),
    ("unstable ignition: of the last 7", alarms.COUNTER_WEEK_DAYS, 7),
    ("the boiler's tries 1-10", alarms.IGNITION_TRIES_RANGE, (1, 10)),
    ("the flue-gas warning: the datasheet's + 5 K", alarms.FLUE_GAS_DATASHEET_MARGIN_K, 5.0),
    ("fouling: a rise above 5 K at like power", alarms.DEFAULT_FLUE_RISE_K, 5.0),
    ("fouling: 10 K with the power unknown", alarms.FLUE_RISE_UNKNOWN_POWER_K, 10.0),
    ("fouling: bands of 10 points", alarms.MODULATION_BAND, 10.0),
    ("the wall-thermostat warning below 18 C", lowest_water.WALL_THERMOSTAT_LOW, 18.0),
    # The short burn: ASHRAE 103's boiler on-time, 9.7 min (NISTIR 6913); TPI's 10 min (EST 2010).
    ("the short burn: under 10 minutes", metrics.DEFAULT_SHORT_BURN_S, 600.0),
    # The fuel's dew point (Bosch; Arena 2013; BEIS 2022); a fuel not said takes gas's.
    ("the condensing return: 55 C for gas", metrics.DEFAULT_CONDENSING_RETURN, 55.0),
    ("the condensing return: 51 C for LPG", metrics.LPG_CONDENSING_RETURN, 51.0),
    ("the condensing return: 47 C for fuel oil", metrics.OIL_CONDENSING_RETURN, 47.0),
    # The owner's decision of 2026-11-30: the VT cycle warned about, by the fuel (Honeywell DT90).
    ("a VT cycle under 10 min warned for gas", metrics.GAS_CYCLE_ADVICE.shortest_cycle_min, 10.0),
    ("VT's minimal activation 60 s for gas", metrics.GAS_CYCLE_ADVICE.min_on_s, 60.0),
    ("a VT cycle under 20 min warned for oil", metrics.OIL_CYCLE_ADVICE.shortest_cycle_min, 20.0),
    ("VT's minimal activation 240 s for oil", metrics.OIL_CYCLE_ADVICE.min_on_s, 240.0),
    ("the diagnosis: 7 days of data first", config.MONITORING_DAYS, 7.0),
    ("the diagnosis: then the latest 28 days", config.DIAGNOSIS_WINDOW_DAYS, 28),
    # 2026-11-30, the checks on the published evidence (scope.md's rows; literature.md).
    # The TEST trial of heat-loss meters: 7 days ±33 %, 21 days 15-28 %; Annex 71's 3 weeks.
    ("the diagnosis: firm from 21 days with heating", diagnosis.FIRM_HEATING_DAYS, 21),
    # The owner's decision of 2026-11-30: by outdoor band to a reference season (Landry et al.
    # 2016's bins); the average season of Reg. 811/2013, Annex VII, Table 12, until 52 weeks of
    # days are kept, then the house's own year up to 15 C; 60 % seen the plugin's choice.
    ("the diagnosis's outdoor bands: 5 K", season.BAND_K, 5),
    ("the average season: 4,910 hours", sum(season.AVERAGE_SEASON.values()), 4910),
    ("the house's own year from 52 weeks kept", season.FULL_YEAR_S, 364 * DAY),
    ("the house's own year up to 15 C", season.SEASON_TOP, 15),
    ("the diagnosis: firm from 60 % of the season seen", season.FIRM_SEASON_SEEN, 0.6),
    # The plugin's own (searched, nothing found): the 3-of-4 rule.
    ("fine: 3 of 4 checks made", diagnosis.CHECKS_NEEDED_CONDENSING, 3),
    ("fine: 2 of 3 without condensing", diagnosis.CHECKS_NEEDED_NON_CONDENSING, 2),
    # ASHRAE 103: 1.3-1.4 starts an hour over a season, 2 at most (NISTIR 6913; DOE 1997).
    (
        "the diagnosis: few starts up to 1.5 an hour",
        diagnosis.DiagnosisOptions().few_starts_per_hour,
        1.5,
    ),
    (
        "the diagnosis: frequent starts above 3",
        diagnosis.DiagnosisOptions().frequent_starts_per_hour,
        3.0,
    ),
    # EST/GASTEC 2009, Appendix B: 322 %·s per start, the 17 s of cross-light and stabilising.
    ("the start loss: 3.2 s of full input a start", metrics.START_LOSS_S, 3.2),
    ("the start loss: and 17 s of light-up", metrics.START_LIGHT_UP_S, 17.0),
    # About what a controls upgrade gains (CEE 2018: 1.9 %; control classes 1-4 %, BRE 2017).
    ("the start loss: a problem from 1 %", diagnosis.DiagnosisOptions().start_loss_limit, 0.01),
    # The EST/GASTEC trial's Table 3: 1.5 % lost at 3 minutes (Bennett et al. 2019).
    ("burns under 3 minutes shown apart", metrics.VERY_SHORT_BURN_S, 180.0),
    # Below the dew point "for the majority of the year" (BEIS 2022).
    ("little condensing: under half", diagnosis.DiagnosisOptions().low_condensing_share, 0.5),
    # About 6 points under outdoor reset's 96 / 90 / 80 % (Butcher 2004).
    ("good condensing: 90 % for gas", diagnosis.good_condensing_for("gas"), 0.9),
    ("good condensing: 85 % for LPG", diagnosis.good_condensing_for("lpg"), 0.85),
    ("good condensing: 75 % for oil", diagnosis.good_condensing_for("oil"), 0.75),
    ("good condensing: gas's for a fuel not said", diagnosis.good_condensing_for(None), 0.9),
    # A minimum of about 0.3 / 0.15 times the design load over a reference season (Ecodesign,
    # derived); 0.5: a plant size ratio above 3 at a 1:6 turndown (Bennett and Elwell 2020).
    ("the load: often below from 30 %", diagnosis.DiagnosisOptions().below_min_power_share, 0.3),
    (
        "the load: rarely below under 10 %",
        diagnosis.DiagnosisOptions().rarely_below_min_power_share,
        0.1,
    ),
    ("the load: a large boiler from half", diagnosis.DiagnosisOptions().large_min_power, 0.5),
    # I22.1: "heat hot water now" as a request (the owner, 2026-12-08).
    ("hot-water request: off after 5 min without a charge", hot_water_request.LIMIT_S, 300.0),
    # I22.4: what the removed built-in run still owes, by its own values (I14.21).
    ("old heat now: matched within 0.5 K", old_heat_now.TOLERANCE_K, 0.5),
    ("old heat now: confirmed within 2 min", old_heat_now.CONFIRM_WAIT_S, 120.0),
    ("old heat now: 3 tries in all", old_heat_now.RETURN_TRIES, 3),
    ("old heat now: its issue after 5 min away", old_heat_now.ISSUE_AFTER_S, 300.0),
    # DR-D10 (a): constants of scope §7's rows that no row here pinned yet. Row "Recognition
    # period at most 10 min; grace 10 min": every zone unknown after the grace, the repair issue.
    # The row gives the grace only; the issue's own 10 min stand in §11, decision 3.
    ("every zone unknown 10 min: the repair issue", zone_watch.NO_ZONE_ISSUE_S, 600.0),
    # Row "Lost link: 5 min stale within 10 min; back after 60 s fresh, after 10 min following a
    # second loss within an hour (I13.2)".
    ("lost link: a second loss within 1 h", controller.OUTAGE_REPEAT_S, 3600.0),
    (
        "lost link: back after 10 min following a second loss",
        controller.OUTAGE_BACK_REPEAT_S,
        600.0,
    ),
    # Row "The hold's length from the installation's data (I26.2)": the off-hold's own constants
    # (``core.off_hold``; not ``curve.DEFAULT_HOLD_S``, the outdoor hold). ``RETURN_WITHIN_S`` is
    # ``MAX_HOLD_S`` in the code: both are pinned on purpose, so neither moves alone unseen.
    ("off-hold: 120 s by default", off_hold.DEFAULT_HOLD_S, 120.0),
    ("off-hold: at the least 30 s", off_hold.MIN_HOLD_S, 30.0),
    ("off-hold: none where returns are rare and VT has a delay", off_hold.NO_HOLD_S, 0.0),
    ("off-hold: at the most 180 s", off_hold.MAX_HOLD_S, 180.0),
    ("off-hold: a return counted within 180 s", off_hold.RETURN_WITHIN_S, 180.0),
    ("off-hold: fewer than 20 samples tell too little", off_hold.MIN_SAMPLES, 20),
    ("off-hold: returns in at least 1 in 3 of the samples", off_hold.RETURNS_SHARE, 1 / 3),
    ("off-hold: the 80th percentile of the returns", off_hold.PERCENTILE, 0.8),
    ("off-hold: rounded up to 10 s", off_hold.ROUND_S, 10.0),
    ("off-hold: moving at most 30 s a day", off_hold.DAY_STEP_S, 30.0),
    ("off-hold: the samples of the last 7 days", off_hold.WINDOW_S, 7 * DAY),
    # Row "Heating the plugin applied goes on while VT waits its activation delay ...": 600 s, VT's
    # own range. ``controller.VT_DELAY_MAX_S`` is this very constant (imported), pinned above too.
    ("off-hold: VT's activation delay at most 600 s", off_hold.VT_DELAY_MAX_S, 600.0),
    # W61, the guard of open valves (the plan's "The settings"): X, the sum a start needs, from 20
    # to 100 (above 100 a room alone could never start the boiler), Y, the sum heating stops below,
    # from 5 and at least 10 under X, both in steps of 5; T, a relay actuator's opening time, 0 to
    # 10 minutes; W, the wait before the stop, 1 to 15 minutes, 10 where a room has a relay.
    ("valve guard: X at least 20", valve_guard.START_MIN_PCT, 20.0),
    ("valve guard: X at most 100", valve_guard.START_MAX_PCT, 100.0),
    ("valve guard: Y at least 5", valve_guard.STOP_MIN_PCT, 5.0),
    ("valve guard: Y at least 10 below X", valve_guard.GAP_PCT, 10.0),
    ("valve guard: the form's step 5", valve_guard.STEP_PCT, 5.0),
    ("valve guard: T from 0 min", valve_guard.OPENING_MIN_MIN, 0),
    ("valve guard: T to 10 min", valve_guard.OPENING_MAX_MIN, 10),
    ("valve guard: W from 1 min", valve_guard.WAIT_MIN_MIN, 1),
    ("valve guard: W to 15 min", valve_guard.WAIT_MAX_MIN, 15),
    ("valve guard: W 10 min where a room has a relay", valve_guard.WAIT_DEFAULT_RELAY_MIN, 10),
    ("valve guard: of VT's delay at most 300 s counts", valve_guard.VT_OPENING_MAX_S, 300.0),
    ("valve guard: a valve at 5 % or less is shut", valve_guard.SHUT_PCT, 5.0),
    ("valve guard: every reading within 600 s", valve_guard.READ_ALL_S, 600.0),
    ("held valves: a room 1 K above its setpoint is still held", valve_hold.WARM_K, 1.0),
    ("held valves: the highest setpoint of 30 min", valve_hold.SETPOINT_KEPT_S, 1800.0),
    ("held valves: the pump off for 1 min has stopped", valve_hold.PUMP_OFF_S, 60.0),
    ("held valves: 5 min where no pump is known", valve_hold.OVERRUN_UNKNOWN_S, 300.0),
    ("held valves: 20 min after heating at most", valve_hold.AFTER_HEATING_S, 1200.0),
    ("held valves: VT told 2 min more for the closing", valve_hold.CLOSE_S, 120.0),
    ("held valves: closed within 2 points", valve_hold.TOLERANCE_PCT, 2.0),
    ("held valves: read back after 1 min", valve_hold.READ_BACK_S, 60.0),
    ("held valves: closed again", valve_hold.CLOSE_AGAIN_S, (60.0, 120.0, 300.0, 600.0)),
    ("held valves: then every 30 min", valve_hold.CLOSE_EVERY_S, 1800.0),
    ("held valves: the alarm after 10 min", valve_hold.STUCK_S, 600.0),
    ("held valves: the note stored within 2 s", valve_writer.STORE_S, 2.0),
    ("held valves: the closing at a stop within 5 s", valve_writer.STOP_S, 5.0),
    ("held valves: one writing at most 8 s", valve_writer.WRITE_S, 8.0),
    ("held valves: control silent for 60 s knows nothing", valve_writer.SILENT_S, 60.0),
    ("held valves: a valve without a state for 10 min is gone", valve_writer.GONE_S, 600.0),
    ("held valves: one told as left is read again after 2 min", valve_writer.LOOK_AGAIN_S, 120.0),
    # 2027-01-01 (rule 6b): with every device read and shut it holds at 3 minutes, not at W.
    ("valve guard: all shut holds after 3 min", valve_guard.SHUT_HOLD_S, 180.0),
]


@pytest.mark.parametrize(("row", "value", "expected"), ROWS, ids=[row for row, _, _ in ROWS])
def test_every_fixed_value_of_the_scope_table(row: str, value: Any, expected: Any) -> None:
    assert value == expected, row


def test_the_values_of_the_limits_near_freezing_and_of_a_room_too_small_to_heat_alone() -> None:
    """W67: the limits are lifted for a room below 7 °C, until 9 °C, and with no reading the
    room stays as it was for an hour at most; W66: the journal tells the marks' hold after 30
    minutes. The frost alarm keeps its own 5 and 7 °C."""
    from custom_components.vtherm_smart_boiler import journal
    from custom_components.vtherm_smart_boiler.core import alarms
    from custom_components.vtherm_smart_boiler.core import journal as core_journal
    from custom_components.vtherm_smart_boiler.core import near_freezing, small_rooms

    assert (near_freezing.FROST_BELOW, near_freezing.FROST_RELEASE) == (7.0, 9.0)
    assert alarms.UNKNOWN_HOLD_S == 3600.0  # the hour of F1 is the alarms' own
    for gone in ("SMALL_FROST_BELOW", "SMALL_FROST_RELEASE", "FrostWatch"):
        assert not hasattr(small_rooms, gone)
    assert (limits.FROST_ALARM_LIMIT, limits.FROST_ALARM_RELEASE) == (5.0, 7.0)
    # The plan leaves open which of the two journal modules holds it.
    told = [
        found
        for module in (journal, core_journal)
        if (found := getattr(module, "SMALL_ROOMS_TOLD_S", None)) is not None
    ]
    assert told
    assert set(told) == {1800.0}


def test_the_clocks() -> None:
    """TB-18: the monitor's quick path every 30 s, control every 10 s, the analysis every 5 min,
    a forecast snapshot every 30 min, and eight days of history."""
    assert const.TICK_SECONDS == 30
    assert const.CONTROL_TICK_SECONDS == 10
    assert const.SUMMARY_SECONDS == 300
    assert const.FORECAST_SECONDS == 1800
    assert const.HISTORY_DAYS == 8
