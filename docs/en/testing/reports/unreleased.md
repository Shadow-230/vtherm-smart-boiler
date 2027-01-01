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
