# Plan W54 — The burns the minimum flow temperature cannot judge

Status: where this item stands is on [the board](../plan.md).

The owner's decision of 2026-12-26: built before 0.3.0 comes out, as proposed in the thread, with a
group of burns that stay undecided. Nothing here writes to the boiler or changes a setting: the
sensor only advises.

## The problem

W53 judges the "Minimum flow temperature for mild weather" on the burns of a 2 K water band. It
counts a burn only where heat was called throughout and at its end, the water reached its setpoint
and a calling room's valve was at least half open. Two kinds of house leave almost nothing then:

- where VT's central boiler ends its call before the water is warm, which is how VT's thresholds
  work with rooms near their target;
- where every radiator's valve is regulated and seldom half open.

A real history (recorded signals, 8 days, 245 heating burns) gave none that counted: 235 had no
call at their end or not throughout, 244 failed the valve rule. A second one, later, gave 2 of 240.
Twenty burns would take months, and those that are left are the odd ones, so the advice could be
wrong. 167 of the 231 of the first history without hot water had lasted 10 minutes or more.

A burn that has lasted 10 minutes is not short, whatever ended it. Leaving it out is the fault.

## What is built

**W54-1 Three kinds of burn.** A burn is looked at where, as today, it is complete, a heating burn,
with no hot water known during it or at its end, its setpoint at the start known and in a band, and
the water the list's holder's throughout. New: heat was known to be called at its start, or within
60 seconds after it (reports come in any order); else it is left out, as a frost burn that a call
joins later says nothing.

What is asked of a burn is asked over its **judged time**: from its start to its end or to the short
burn's time (10 min), whichever is sooner. What comes after 10 minutes cannot make it short. Over
the judged time:

- the setpoint is known and never more than 2 K from the start's — where it
  moved, the burn is undecided;
- no hot water: where "hot water active" is mapped, it is known throughout; where it is not and
  "heating active" is, heating was active throughout, but for the first 60 seconds (its report may
  come after the flame's). A house set as having no hot water is not asked.

A burn of 10 minutes or more that holds both is **long**, whatever ended it and however open the
valves were. A shorter one is **short** where it holds both and everything W53 asks: called
throughout and at the end, the flow at the end at least the setpoint − 1 K, the valve rule. New for a
short one: the flow at its start (the lower of the value just before and the one at it) is known and
below the setpoint, as a burn that starts in water already that hot tells nothing of the setpoint;
and in the valve rule, a calling room that has ever reported an opening in the history, but none
during the burn, does not pass as a room without a valve signal: where no calling room was known to
be half open at every moment, the burn is not short. Rooms that never report an opening still exclude
nothing.

Every other burn looked at is **undecided**, whatever its length.

**W54-2 The verdict holds whatever the undecided were.** Long burns always count while short ones
must prove themselves, so the plain share would come out too good. So each band has two shares: the
least, short / all, and the most, (short + undecided) / all. "All" is the three kinds together.

- A band is **good** where the most is at most a half; **mostly short** where the least is above a
  half; else **not known**.
- The coldest band with at least 20 burns (all kinds) is judged. Good: `good_enough`. Mostly short,
  with a warmer band of 20 burns that is good: `suggestion`, W53's step of 2 K under its caps.
  Where no step fits under the caps: `not_applicable`, as today. Mostly short, and every warmer band
  with 20 burns mostly short too, or none: `short_everywhere`. Else a new state, `undecided`, with
  no value; the band it names is the one not known: the coldest, or the first warmer one.
- No band with 20 burns: `no_data`, as today.
- `undecided` drops the repair issue, as `no_data` does: its figures no longer hold.
- An older day still helps only a band short of 20 burns of all kinds, so an undecided band does not
  reach further back. Cautious, and simple.

**W54-3 The days kept.** A day keeps `[low, counted, short, undecided]` per band; `counted` is all
three kinds. `water_bands` also carries the number of the counting rule (`"rule": 2`). What
0.3.0-rc.1 stored has no such number, or is another shape: it reads as none, and the days still in
the 8-day history are counted again from it, by the code that is there (`late_bands`). Older days
cannot be counted again and say nothing. The rest of the day is kept. The settings key does not
change. Checked as W53's, and short + undecided ≤ counted.

**W54-4 What is shown.** The sensor's attributes: `counted_burns` (all kinds), `short_share` (the
least, known short), new `undecided_burns`, and `undecided` in each of `bands`. The state's text for
`undecided`. The card: "Cannot tell" in the value's place, and how many of the band's burns could
not be judged and why (mostly: they ended within 10 minutes because VT ended its call, or with throttled
valves; or the water's setpoint moved); the same count beside the other facts wherever it is above zero. The assistants' answer
follows the attributes. `undecided_burns` is not recorded, as the other evidence.

Where the verdict is `good_enough` the sensor still has no number, as today: the card says "No
change needed".

## Tests

- **Counting** (`tests/core/test_water_bands.py`): long with VT's call ended, with throttled valves,
  with the flow below the setpoint, exactly 600 s; no call known at all: left out; short with each
  condition failing or unknown alone: undecided; the flow at the start at, above, below the setpoint
  or unknown; hot water and another circuit's water still left out; the call coming 60 s and 61 s
  after the start; the setpoint raised, lowered and unknown inside the first 10 min (undecided) and
  after them (long); hot water unknown; only "heating active" mapped, off for a part; a room that
  reports openings, but not then, against one that never does.
- **The stored form**: there and back; rc.1's three numbers, rc.1's empty lists with no rule, a
  rule missing, wrong, a bool or a text, short + undecided above counted, negative, not whole: none, the day kept.
- **The verdict** (`tests/core/test_lowest_water.py`): exactly a half on either share; 19 and 20
  burns; coldest undecided; coldest short with the warmer good, undecided (the band named), short; no step
  under the caps; the sum over days.
- **The analysis and Home Assistant's side**: a kept day of rc.1 counted again, one beyond the
  history left without; the attributes; no value and no issue in `undecided`, an issue shown before
  is gone; nothing written.
- **The page**: the words, the count, a missing or wrong `undecided_burns`.
- **The real history** (local, not in the repository): the verdict is told in the pull request.

## Documents

The user guide 12.12, the technical text, the changelog's `[Unreleased]` item on this sensor, the
references' range of work items and the board, in English and in Polish.

## J4

None by itself: the bench cannot bring weeks of burns about. A deploy checks that the sensor and the
card come up with no error, and that days kept by 0.3.0-rc.1 are read.
