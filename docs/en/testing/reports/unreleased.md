# Test report — unreleased (after 0.3.1)

Status: current.

0.3.1's report is [`0.3.1.md`](0.3.1.md); 0.3.0's,
with the runs between 0.2.8 and it, is [`0.3.0.md`](0.3.0.md); 0.2.8's is [`0.2.8.md`](0.2.8.md);
0.2.7's is [`0.2.7.md`](0.2.7.md); 0.2.6's is [`0.2.6.md`](0.2.6.md); 0.2.5's, with the runs between
0.2.4 and it, is [`0.2.5.md`](0.2.5.md); 0.2.4 holds 0.2.3's code, whose report, with every run before
it, is [`0.2.3.md`](0.2.3.md), and 0.2.4's own is [`0.2.4.md`](0.2.4.md). The next version's runs
are written here, as `docs/en/testing/reports/README.md` says. The next J4 code is `bh`; findings
go on from O18 and L79. L79 is open: no scenario covers a lost mixed water sensor with a valve
that still reports open.

## `qas` 01e1947f, on 2026-12-29

What it adds to 0.3.1 (#630): the warning that the outdoor sensor has gone silent (W21); the counts of
restarts, failed ignitions and flame losses (W29); the Analyses tab in three sub-tabs (W63); and the
tools for Home Assistant's assistants. None of it commands the boiler.

| | |
|---|---|
| Automated tests | the full set passed on #630, whose tree is this commit's |
| Versions on the test Home Assistant | Versatile Thermostat (VT) 13.0.2, SmartPI 1.2.0, `vtherm_api` 0.15.0 |
| Result | every scenario that was run passed; no fault of the plugin found; Z8 waits (below) |

With a simulated boiler. The figures are the testing session's.

| Check | Where | Result |
|---|---|---|
| T6, a silent outdoor sensor | the gateway instance | the warning came after 5.1 min, before VT cut the room off; after the cut it named the bedroom; it cleared 10 s after the sensor was back |
| C8, a restart of the boiler's interface | the gateway instance | passed twice; the Diagnostics card showed one restart, with its hour |
| T3, C5, P2, B1, B5 | the gateway instance | passed |
| Z7, the boiler's counts | the stand-alone instance | passed; the Diagnostics card then showed 4 failed ignitions in 24 h and 9 in 7 days, 1 and 2 flame losses |
| R9, R10, for the first time with 0.3.1's low-flow warning | the relay instance | passed |
| DB1, the plugin in the VTherm Dashboard | an instance with the dashboard | passed |
| The three sub-tabs of Analyses, by hand, on the plugin's page and in the VTherm Dashboard, at a computer's and a phone's width | the same instances | drawn, with no error in the browser; Energy says what is missing and where to switch it on |
| The assistants' tools, by hand | the same instances | the nine tools answered; the one for the analyses too; in T6 the alarms' tool named the silent sensor under `outdoor`, and later the room cut off as well |

The logs held only the warnings that the tests themselves brought about.

Not checked there:

- **Z8.** It needs the boiler's counts to have risen on exactly one earlier day, and that instance has two.
  By the testing session it can run from about the evening of 2027-01-01 to 2027-01-04.
- **The sub-tab Energy with data.** No instance has the estimate of the gas used switched on.
- The dashboard's new menu (#632), merged after this commit; DB1 was repeated for it on d8a14176 (below).

## `qas` d8a14176, on 2026-12-29

What it adds to 01e1947f: the HACS badge and both ways to install in the README (#631); the menu of the
plugin's pages in the VTherm Dashboard, under headings by subject (#632); and the calmer mixing valve
(W58, #633): held back while hot water heats, and closed in proportion where the mixed water is far too
warm. Only the last touches control, and only a valve run by its position.

| | |
|---|---|
| Automated tests | the full set passed on #633, whose tree is this commit's |
| Versions on the test Home Assistant | VT 13.0.2, SmartPI 1.2.0 |
| Result | every scenario that was run passed; no fault of the plugin found |

With a simulated boiler. The figures are the testing session's.

| Check | Where | Result |
|---|---|---|
| MV9, hot water while the floor heats | the entity instance | passed; the valve closed in one move from 40.4 % to 29.7 %, nothing opened it for 22 minutes, then it opened by 5 % a step at most |
| MV1 to MV7 | the entity instance | passed; a first run of MV7 was cut short by the time limit of the test commands, the second, whole, passed |
| MV4 | the stand-alone instance | passed |
| DB1, with the new menu | an instance with the dashboard | passed |

Not checked there:

- Z8 and the sub-tab Energy with data, as on 01e1947f.
- Hot water left in the pipes meeting the valve: the simulated boiler's hot water does not warm the
  heating's own.
