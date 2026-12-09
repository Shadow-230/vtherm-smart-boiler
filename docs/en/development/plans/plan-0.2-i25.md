# Plan 0.2, step I25 — A hot-water setpoint put back that cannot creep, and J4's E5

Status: planned 2026-12-09 with the owner's decisions of the same day; built at the owner's word,
before the next beta, on one branch with one pull request to `dev`. History once built: only the
✅ of a finished step is added.

## Where this comes from

J4 on `qas` d501a71 (2026-12-09): 29 scenarios, 24 passed, 4 not run by design (Q1, Q5, Q6, E4),
and 1 failed on the pack (Z4). No plugin finding. The testing session's notes L51 and L50.

**L51.** Z4 crashes Home Assistant during a hot-water request. The plugin's part passed: at the
start the request is off, "cut short by a stop", and journaled. The bench's automation answers
the request only on the request going from on to off, so after a crash it never puts the raised
setpoint back.

The user guide's example has the same gap, and a worse one:
- it stores the **current** setpoint when a request comes;
- after a crash during a request, the next request stores the raised value, raises it again, and
  "puts back" the raised one;
- each such crash moves the tank's setpoint up by the raise, towards a value that scalds.

This is rare, since a crash must fall inside a request's 5 minutes, but its harm is real. It comes
from reading the example; it was not seen in a home.

**L50.** E5 judges "off" by control's state and its CH commands, not by the gateway's CH read-back,
and presses "Stopped" as soon as heating starts (20 ms after it). From the recorder, CH went off
7.2 s after "Stopped": the plugin did what E5 asks, but E5 alone would not show it.

## The owner's decisions (2026-12-09)

All in one pull request, before the next beta (the example comes with it, and users copy it).

## Steps

- **I25.1 The plugin tells every end of a request.** An event, `vtherm_smart_boiler_hot_water_request_ended`,
  with the outcome, when it was asked, when it ended and when the charge began. It fires at every
  end, including the end found at the start after a crash ("cut short by a stop"). An automation
  then needs one trigger, whatever ended the request. Test first; negative tests: a damaged
  store at the start, a request ended twice, the clock set back.
- **I25.2 The user guide's example (EN, PL) cannot creep:**
  - it puts back a **fixed normal setpoint** that the user keeps in a helper, never a stored
    current value;
  - the raise is that normal value plus the step, capped by the entity's own maximum;
  - the put-back runs on the request's end (the event), at Home Assistant's start, and as a safety
    net whenever the setpoint has stood above the normal one for 10 minutes with no request on;
  - it writes only when the value differs, since a gateway keeps the setpoint in memory that wears
    with writes.

  The text says why each trigger is there. `CHANGELOG.md` [Unreleased].
- **I25.3 J4: the bench's automation** (`devenv/config/standalone.yaml`) does the same. Z4 keeps
  its check that the setpoint is put back after the crash: it now tests what the guide
  recommends. The in-process tests follow.
- **I25.4 J4: E5** (`devenv/j4/run.py` or where it lives) reads the gateway's CH enable going off
  within `E5_STOP_S`, and lets heating run some seconds before pressing "Stopped".

## J4

Z4 and E5, once deployed; Z1–Z3 for the event's other ends.
