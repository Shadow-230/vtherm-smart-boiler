# Test report — unreleased (after 0.3.3)

Status: current.

Nothing has been tested since the release 0.3.3 yet. Its report is [`0.3.3.md`](0.3.3.md); 0.3.2's is
[`0.3.2.md`](0.3.2.md); 0.3.1's is [`0.3.1.md`](0.3.1.md); 0.3.0's, with the runs between 0.2.8 and it, is
[`0.3.0.md`](0.3.0.md); 0.2.8's is [`0.2.8.md`](0.2.8.md); 0.2.7's is [`0.2.7.md`](0.2.7.md); 0.2.6's is
[`0.2.6.md`](0.2.6.md); 0.2.5's, with the runs between 0.2.4 and it, is [`0.2.5.md`](0.2.5.md); 0.2.4 holds
0.2.3's code, whose report, with every run before it, is [`0.2.3.md`](0.2.3.md), and 0.2.4's own is
[`0.2.4.md`](0.2.4.md). The next version's runs are written here, as
`docs/en/testing/reports/README.md` says. The next J4 code is `bh`; findings
go on from O18 and L79. L79 is open: no scenario covers a lost mixed water sensor with a valve
that still reports open. Z8 waits: it needs the boiler's counts to have risen on exactly one earlier
day, which the test instance has from about the evening of 2027-01-01 to 2027-01-04. The sub-tab
Energy has not been seen with data there.

## To repeat for the limit of open valves (W61, part one) and the least pause (W4)

The scenarios whose code, or what it watches, the limit touches, taken from the plan's "J4"
(`docs/en/development/plans/plan-w61-enough-flow.md`): OC1 to OC6 (the outdoor cut-off beside a
decider), E3, V3, V6 and V10 (VT's activation delay), V7 to V9 (the hold of VT's "off"), V2, V11, V13
and D8 ("Gives no heat"), E5 and E6 (E6's rule "never off while VT's helper is on" holds only with
these options off), E7 (a circuit run by other automation), MV1 to MV9 (the claims on the water and
the valve's closing), R1, R14, R18 and R19, B3 and the crash scenarios. No scenario looks at the
low-flow alarm: its changes (after 3 minutes of burning, or 5 minutes after the flame went out while
the pump still runs against shut valves) are covered by the tests in process alone.

The least pause after heating (W4) touches the same scenarios, and V7 to V9 and V3, V6, V10 above
all (VT's "off" and delay, its threshold moved as in V7). Its new scenario LT1 (the pause on both
paths, VT told one delay early) is not written either: it waits for the same two things. Nothing of
the pause has been run on the test Home Assistant.

The rooms too small to heat alone (W66) change the same sum. No scenario marks a room, so none can show
it yet; VG1 gets a second part for it: the calling room marked, nothing lit until another one opens,
then heat.

The new scenarios VG1 to VG6 (the limit with relays and a gateway, a restart in a hold, the lock, the
registration through VT's reload, the limit beside a mixing valve the plugin runs, a circuit's own
way) are not written: they wait for VT 14 as a regular release and for two things the bench lacks, a
VT that asks a decider (V14.1) and a way to make a relay unreadable (V14.2). Those with valves in
percent wait for the bench's percent rooms as well. Nothing of the limit has been run on the test
Home Assistant.

## To repeat for the valves held open until the pump stops (W9)

With the option off nothing is to change. The scenarios whose code, or what it watches, the change
touches are the limit's, above: a held valve is no call for heat and no opening in the limit's sum.
Above all R1, R14, R18 and R19, B3 and the crash scenarios (the note of a held valve is read at the
start), E5 and E6 (heat ends where held valves alone are left) and MV1 to MV9 (another valve the
plugin writes).

Its new scenarios are not written: HV1 (the last room's setpoint lowered in a burn, the valve closed a
minute after the pump stops; the setpoint raised in the hold), HV2 (the room off, "Stopped", a window,
VT's reload, a recalibration in a hold), HV3 (Home Assistant restarted and killed in a hold) and HV4
(a valve that does not answer at the closing). They wait for VT 14 as a regular release and for rooms
with valves in percent, which the bench lacks (W9.6). Nothing of it has been run on the test Home
Assistant, nor with real valves.
