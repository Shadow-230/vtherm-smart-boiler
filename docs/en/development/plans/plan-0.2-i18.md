# Plan 0.2, step I18 — Time ranges on the Burner tab and the Overview

Status: history — kept as it was written, in English only; only the ✅ of a finished step is still
added. Where it stands: [the board](../plan.md). The current documents:
[the documentation map](../../README.md).

**Release (the owner, 2026-12-06).** 0.2.3-beta.5 is `qas` 69ece67: the device templates T3–T11, I18's time ranges, the sidebar setting and the page's fixes, with J4 on that very code (in progress at the release, no plugin finding). I19, on `dev` after it, is not in it.

## The owner's decisions (2026-12-05)

The owner asked whether the Burner tab should offer ranges such as the last 24 h, yesterday, today
or a range of one's own. Answered with what the data allows, then decided:

1. **All of it:** buttons **Last 24 h** (the default, as today), **Today**, **Yesterday**,
   **7 days**, and a **range of one's own**, from–to, within the last 8 days; over several days,
   bars day by day.
2. **The same buttons** on the Overview's last-24-h chart and its burner modulation card, not on
   the Burner tab alone.
3. **When:** Claude's choice — built beside the device templates, one pull request at a time.

## What the data allows

- The plugin keeps its own copy of the history for 8 days (`HISTORY_DAYS`). Within it, the burns
  can be classified for any window with the same rules as the monitor's last day
  (`core/monitor.py` `summarize`): heating, hot water, unknown, each start seen or not.
- Older days exist only as day summaries (`core/daily.py` `DaySummary`: starts, complete and short
  burns, burn time …), not as single burns. So a range of one's own stops at 8 days back.
- The Overview's chart and modulation card read Home Assistant's recorder
  (`history/history_during_period`, 10 days by default) for their window: the same 8 days hold.
- Days are Home Assistant's local days, as the day summaries and the Analyses tab count them.

## Steps

| Step | What | Proof |
|---|---|---|
| **I18.1** ✅ | The burns for a window: the page's `burns` command takes an optional `start` and `end` (Unix seconds) within the plugin's history, worked out off the event loop with the monitor's own rules, and answers the burns and the Burner tab's metrics for that window — the same metrics its tiles show from the sensors for the last 24 h. Without `start` and `end` it answers as today. A window outside the history, or reversed, is refused with its own code | the same burns as the monitor's analysis for the last 24 h; a day's burns equal its day summary's counts; refusals |
| **I18.2** ✅ | One range for the page: the presets and a range of one's own (day by day, within the last 8 days, never past now), held by the page and shared by the Overview and the Burner tab; local days in Home Assistant's time zone, as the page already counts days; kept while the page is open | pure tests of the windows: each preset at a day's edge, across a change of daylight saving time, a range of one's own clamped to 8 days |
| **I18.3** ✅ | The Overview: the chart and the modulation card follow the range — the recorder read for that window; live updates only while the range ends now; the scrubber and play over the range; the modulation's highest and mean while burning over the range. Cards on a dashboard of one's own keep the last 24 h | the page's tests; screenshots of 24 h, yesterday and 7 days |
| **I18.4** ✅ | The Burner tab: for one day or less, the burns and the tiles for the range; over several days, bars day by day — starts, short burns, mean burn length — from the day summaries and, for today, the burns so far; a day picked opens its burns | the page's tests; screenshots on sample data |
| **I18.5** ✅ | The user guide (EN, PL), the changelog under `[Unreleased]`, the screenshots | — |

One pull request to `dev`, after the device templates' pull request open at the time. Its
"J4 impact" is named from the runner's code: no scenario reads the page today.
