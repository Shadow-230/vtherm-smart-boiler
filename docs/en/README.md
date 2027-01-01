[Polska wersja](../pl/README.md)

# Documentation

This folder holds all the documentation of Smart Boiler for Versatile Thermostat. Each folder
has one topic. English is the main language; every current document also has a Polish copy at
the same place under `docs/pl/`.

## Where to find what

| Folder | What is in it | For whom |
|---|---|---|
| [`user-guide/`](user-guide/user-guide.md) | how to install, set up and use the plugin | users |
| [`technical/`](technical/technical.md) | how the plugin is built: its parts, one control step, tests | developers |
| [`specification/`](specification/scope.md) | what the plugin does and why: the scope, the boiler connections, the codes used in the code | developers, reviewers |
| [`development/`](development/plan.md) | the development plan, the board of what is done, in work and to do; the plans of each release and the reviews | developers |
| [`testing/`](testing/test-environment.md) | the test Home Assistant and the test reports | testers |
| `../images/` | pictures shared by every language | — |

## The documents

| Document | Status | Polish |
|---|---|---|
| [User guide](user-guide/user-guide.md) | current | [yes](../pl/user-guide/user-guide.md) |
| [Technical documentation](technical/technical.md) | current | [yes](../pl/technical/technical.md) |
| [Scope](specification/scope.md) | current | [yes](../pl/specification/scope.md) |
| [Boiler connections and the device template](specification/device-connections.md) | current | [yes](../pl/specification/device-connections.md) |
| [Annotated device template](specification/device-template.yaml) (YAML) | current | [yes](../pl/specification/device-template.yaml) |
| [Reference codes](specification/references.md) | current | [yes](../pl/specification/references.md) |
| [Literature](specification/literature.md) | current | [yes](../pl/specification/literature.md) |
| [Development plan: the board of what is done, in work and to do](development/plan.md) | current | [yes](../pl/development/plan.md) |
| [Test environment](testing/test-environment.md) | current | [yes](../pl/testing/test-environment.md) |
| [Test reports: how they are made](testing/reports/README.md) | current | [yes](../pl/testing/reports/README.md) |
| [Test report in progress](testing/reports/unreleased.md) | current | no |
| [Test report of 0.3.3](testing/reports/0.3.3.md) | history | no |
| [Test report of 0.3.2](testing/reports/0.3.2.md) | history | no |
| [Test report of 0.3.1](testing/reports/0.3.1.md) | history | no |
| [Test report of 0.3.0](testing/reports/0.3.0.md) | history | no |
| [Test report of 0.2.8](testing/reports/0.2.8.md) | history | no |
| [Test report of 0.2.7](testing/reports/0.2.7.md) | history | [yes](../pl/testing/reports/0.2.7.md) |
| [Test report of 0.2.6](testing/reports/0.2.6.md) | history | [yes](../pl/testing/reports/0.2.6.md) |
| [Test report of 0.2.5](testing/reports/0.2.5.md) | history | [yes](../pl/testing/reports/0.2.5.md) |
| [Test report of 0.2.4](testing/reports/0.2.4.md) | history | [yes](../pl/testing/reports/0.2.4.md) |
| [Test report of 0.2.3](testing/reports/0.2.3.md) | history | [a short page](../pl/testing/reports/0.2.3.md) |
| [Release plans](development/plans/) | history | no |
| [Code reviews](development/reviews/) | history | no |
| [Code reviews: the index](development/reviews/README.md) | history | no |
| [Development plan: history to 0.2.7](development/history-to-0.2.7.md) | history | no |
| [Test report of 2026-10-11](testing/reports/2026-10-11-test-report.md) | history | no |
| [Test report of 2026-10-14](testing/reports/2026-10-14-test-report.md) | history | no |
| [Test report of 2026-11-22](testing/reports/2026-11-22-test-report.md) | history | no |
| [Test report of 2026-11-22, I11](testing/reports/2026-11-22-i11-test-report.md) | history | no |
| [Test report of 2026-11-24](testing/reports/2026-11-24-test-report.md) | history | no |
| [Test report of 2026-11-29](testing/reports/2026-11-29-test-report.md) | history | no |
| [Test report of 2026-11-30](testing/reports/2026-11-30-test-report.md) | history | no |
| [Test report of 2026-12-03](testing/reports/2026-12-03-test-report.md) | history | no |
| [Test report of 2026-12-05](testing/reports/2026-12-05-test-report.md) | history | no |
| [Test report of 2026-12-07](testing/reports/2026-12-07-test-report.md) | history | no |
| [Test report of 2026-12-09](testing/reports/2026-12-09-test-report.md) | history | no |
| [Test report of 2026-12-12](testing/reports/2026-12-12-test-report.md) | history | no |
| [Test report of 2026-12-13](testing/reports/2026-12-13-test-report.md) | history | no |
| [Test report of 2026-12-13, code ak](testing/reports/2026-12-13-ak-test-report.md) | history | no |
| [Test report of 2026-12-13, code al](testing/reports/2026-12-13-al-test-report.md) | history | no |
| [Test report of 2026-12-16](testing/reports/2026-12-16-test-report.md) | history | no |
| [Test report of 2026-12-16, code an](testing/reports/2026-12-16-an-test-report.md) | history | no |
| [Test report of 2026-12-18 and 19, code ao](testing/reports/2026-12-18-ao-test-report.md) | history | no |
| [Test report of 2026-12-19, code ap](testing/reports/2026-12-19-ap-test-report.md) | history | no |
| [Test report of 2026-12-24 to 26, version 0.3.0](testing/reports/2026-12-24-test-report.md) | history | no |
| [Test report of 2026-12-22, version 0.2.8](testing/reports/2026-12-22-test-report.md) | history | no |

**Current** documents change together with the code, in both languages in the same pull
request. **History** is the record of how the plugin was built. It stays in English only and is
not rewritten. The one exception: a step of a release plan is still marked ✅ when it is done.

The other files at the top of the repository: `README.md` (start here), `CHANGELOG.md` (what each
release changes), `CONTRIBUTING.md` (how to contribute) and `LICENSE`.
