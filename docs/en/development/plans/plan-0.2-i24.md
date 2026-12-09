# Plan 0.2, step I24 — Repair issues that last, and an "Ignore" that holds

Status: planned 2026-12-08 with the owner's decisions of the same day; built the same day at the
owner's word, reviewed independently and corrected, on one branch with one pull request to `dev`. History once built: only the ✅ of a finished step
is added.

**Release (the owner, 2026-12-09).** 0.2.3-beta.7 is the plugin's code of `qas` 7834ab2 with only the version changed: I22 (without I22.16, which waits), I23, I24 and I25; its J4 the testing session's codes y, z and aa (#444).

## Where this comes from

I22.17 added the repair issue for rooms that can never start the boiler alone. Like the zone
issues before it, the plugin deletes it at every unload (`coordinator.py`, the loop over
`ZONE_CYCLE_ISSUE` … `OUTDOOR_INDOOR_WEATHER_ISSUE`, and `rooms_cannot_call`). An unload happens
at every settings save, every reload and every stop of Home Assistant.

What that costs, from Home Assistant's own code (`homeassistant/helpers/issue_registry.py`):
- the issue registry keeps an issue's "Ignore" (`dismissed_version`) across restarts, also for an
  issue that is not persistent, as long as the integration creates it again under the same ID;
- a delete removes it with its "Ignore", so the next create shows it again;
- an issue created as persistent (`is_persistent=True`) is shown from Home Assistant's start,
  before the integration loads.

So today an ignored issue comes back after every save, and an issue whose rule needs days of data
(three hours of waiting within a week) is gone after a restart until the rule is met again.

## The owner's decisions (2026-12-08)

1. **One issue per room** for the rooms that cannot start the boiler alone. Three rooms ignored
   stay ignored; a fourth room gets an issue of its own. The issue stays in Smart Boiler: only
   the plugin sees both sides, a room waiting at full demand while the boiler is not called. The
   advice is VT's settings, and the plugin changes nothing in VT.
2. **The same rule for every issue of that kind:** advice from an analysis or from a check of the
   settings lasts through reloads and restarts, and "Ignore" holds. It goes only once its cause
   is judged gone.

## Steps

- **I24.1 ✅ The rule.** An issue that is advice from an analysis or a check of the settings:
  - is created as persistent;
  - is listed in the plugin's own store, with what its text needs, and created again from that
    list at the start, before any analysis runs;
  - is never deleted at an unload, a reload, a settings save or Home Assistant's stop;
  - is deleted only when its cause is judged gone, when the input it rests on is no longer picked
    in the settings, or when the entry is removed.

  An input unavailable for a while (VT reloading, an entity away) changes nothing. Home Assistant
  then keeps "Ignore" by itself. An issue that comes back after its cause was gone is a new one,
  and is shown again.
- **I24.2 ✅ Which issues.** Each of today's issues sorted into one of two kinds, the sorting written
  in the code beside the issue's name and in `technical.md`:
  - **advice:** I24.1 applies (for example the rooms that cannot call, the short VT cycles, the
    suggestion for the lowest water temperature, the boiler at its power limit, flow and return
    swapped, an outdoor sensor indoors, a hot-water split suspected);
  - **the live state of control or of a signal:** these keep their present behaviour, each with
    its reason (for example no zone known, a blocker, a hand-back owed, a signal stuck now).

  Where one issue names several rooms or circuits and "Ignore" should hold for each, it becomes
  one issue per room or circuit. A room's issue goes when that room no longer has the cause, is
  unticked in VT, or is removed.
- **I24.3 ✅ Rooms that cannot call, per room** (decision 1). The issue ID carries the room. The text
  names the room, its wait over the week, VT's thresholds and the room's power and devices.
  Raised after 3 h at full demand within a week (I22.17, provisional); gone once the room can call.
  An issue from the old shape, one for all rooms, is deleted once at the update.
- **I24.4 ✅ Negative tests**, at the boundaries the change touches:
  - a store that is missing, malformed or from a newer version: nothing raised from it, no crash,
    and the analyses decide again;
  - a room renamed, removed or handed over late;
  - two rooms of the same name;
  - VT's thresholds unavailable during a reload: nothing deleted;
  - thresholds unpicked in the settings: deleted;
  - the entry removed: every issue deleted;
  - an issue ignored, then a reload, a save and a restart: still ignored;
  - its cause gone then back: shown again.
- **I24.5 ✅ The documentation (EN, PL).** The user guide's §7 (alarms and repair issues: which last
  and how "Ignore" holds) and §4.3; `technical.md`; `CHANGELOG.md` [Unreleased].

## After the independent review (2026-12-08)

The review found no defect in what control or safety depends on, and five places where "Ignore" or
the lasting did not hold as decided; all are fixed with a test first:
- one issue per thermostat left out of VT's count, per ESPHome sensor without repeats and per
  circuit without rooms, so a new one is never hidden behind an old "Ignore";
- the suggestion for the lowest water keeps one ID whoever sets the water, so a hand-back or
  control switched off and on keeps its "Ignore";
- an unknown flame leaves the power-limit issue as it is;
- a thermostat whose registry entry is disabled counts as gone;
- an issue its rule judges gone is deleted even where this run did not raise it (an "Ignore" left
  by 0.2.3-beta.6 included).

## For later (the owner, 2026-12-08)

- **The power-limit issue's "Ignore" across burns.** It is advice, but it ends with its burn, so
  "Ignore" holds within one burn only. To hold longer it needs a rule for when the boiler's power
  is judged enough, for example a week of cold days without such a burn. Not now: it is for houses
  whose boiler is sized close to their need.

## J4

A pull request's "J4 impact" names only the scenarios whose runner code brings an issue about,
before and after a reload or a restart. Where none can, it says so and names the tests that cover
the change instead.
