[Polska wersja](../../pl/testing/test-environment.md)

# Test Home Assistant

Status: current.

Home Assistant in Docker, in a dedicated Proxmox LXC, running the plugin, Versatile Thermostat,
SmartPI and the test-only boiler simulator (`sim/custom_components/boiler_sim`). The test
instances' versions change only on the user's word (the user, 2026-11-17): Home Assistant with
`--ha VERSION` at a deploy, VT and SmartPI either as vendored or the instance's own
(`--own-vt`, §3); each test report records the versions its run found. The plugin needs Home
Assistant 2026.11.0 or later (2026.10.4 up to 0.2.4). The acceptance scenarios run here
(`docs/en/development/plans/plan-0.2.md`, J4) before anything reaches a real boiler.

Claude connects to this instance only after you say to start, only at the address in
`devenv/local.env`, and to no other Home Assistant.

## 1. The LXC (you — J2)

A new LXC for the tests alone; Claude's SSH reaches this container and nothing else; the firewall
sits on the Proxmox host, outside the container, where nothing inside it — Docker, the deploy
user, Claude — can change it (the user's decision, 2026-10-08).

- A new, unprivileged Debian 13 container with `nesting=1` and `keyctl=1`, used for nothing else:
  2 cores, 2 GB of memory (4 GB is more comfortable), 32 GB of disk.
- Network: a static IPv4 address (the container's firewall below has DHCP off), no IPv6
  address (IPv6 "Static" with the field left empty), and a public DNS server in the container's
  DNS settings (for example `1.1.1.1`), so it needs nothing on the home network. Where the home
  network lets no DNS out to the internet, allow the router's instead with
  `OUT ACCEPT -dest <router-ip> -p udp -dport 53` and the same with `-p tcp`, above the
  `OUT DROP` rules.
- Docker Engine with the compose plugin, from Docker's Debian repository.
- A deploy user that logs in with an SSH key and is in the `docker` group.
- The firewall, on the Proxmox host, filtering this container alone:
  1. Look first at what is already there, in the host's shell (the node → Shell):
     `ls /etc/pve/firewall/`. A guest's file there with `enable: 1` starts filtering that guest
     once the datacenter firewall is on; a guest with no file keeps its traffic as it is.
     `cluster.fw` and the node's `host.fw` should hold no rules you do not know.
  2. The container → Network → `net0` → Firewall ticked.
  3. The container's rules: write the file below as `/etc/pve/firewall/<CT ID>.fw` in the host's
     shell, or enter the same in the container → Firewall. Check there that every rule shows
     "On", and that its Options read Firewall: Yes, DHCP: No (Proxmox may show Yes by default),
     Input policy DROP, Output policy ACCEPT.
  4. Datacenter → Firewall → Options: first Input Policy ACCEPT, so the host and the other guests
     stay reachable as before (Proxmox's default drops everything to the host but its web
     interface and SSH from the local network); then Firewall: Yes. Setting Firewall back to No,
     or `pve-firewall stop` in the host's shell, undoes it at once.

  ```
  [OPTIONS]
  enable: 1
  dhcp: 0
  policy_in: DROP
  policy_out: ACCEPT

  [RULES]
  IN ACCEPT -p tcp -dport 22
  IN ACCEPT -p tcp -dport 8123
  OUT DROP -dest 10.0.0.0/8
  OUT DROP -dest 172.16.0.0/12
  OUT DROP -dest 192.168.0.0/16
  OUT DROP -dest 100.64.0.0/10
  OUT DROP -dest 169.254.0.0/16
  OUT DROP -dest fc00::/7
  OUT DROP -dest 2000::/3
  ```

  In: SSH and Home Assistant's page only; the replies to them pass. Out: the internet (the image,
  Docker's repository, PyPI, DNS), but no new connection to anything on the home network,
  whatever its address — the production Home Assistant, its broker and the gateway, and every
  other device (relays, ESPHome, the boiler's Wi-Fi module); with IPv6 off, no IPv6 at all.
  Home Assistant's container leaves the LXC through `net0` too, so the rules cover it; traffic
  between containers inside the LXC (a test broker, for example) never leaves it.
- The check (T-25), with the firewall on: every TCP attempt to each service port of the
  production Home Assistant, its broker and the gateway, and to one more device at home (the
  router's web page, for example), must time out — from a container and from the LXC itself. A
  refusal is a failure: it means the packet reached the target. Over IPv6 (where the home network
  has it), "no route" passes too: IPv6 is off. From a container of the image Home Assistant runs
  (it pulls the image), for each address and port:

  ```
  docker run --rm --entrypoint python3 ghcr.io/home-assistant/home-assistant:stable -c "
  import errno, socket, sys
  host = sys.argv[1]
  try:
      socket.create_connection((host, int(sys.argv[2])), 5); print('REACHABLE')
  except TimeoutError:
      print('blocked')
  except OSError as e:
      if e.errno == errno.ENETUNREACH and ':' in host:
          print('blocked (no IPv6 route)')
      else:
          print('REACHABLE or rejected:', e)" '<ip>' <port>
  ```

  From the LXC itself, as the deploy user — exit status 124 is "blocked", and for an IPv6 address
  "Network is unreachable" is too:

  ```
  timeout 6 bash -c 'exec 3<>/dev/tcp/<ip>/<port>'; echo $?
  ```

  Only "blocked" passes. First run both once against an address and port they must reach (e.g. a
  public web server on 443): they must print REACHABLE and 0, which shows the check itself works.
  Run the whole check again after a reboot of the LXC. You run it at J2; Claude repeats it over
  SSH only after you have said to start J4, then also as `docker exec ha-test python3 -c "…"` in
  the running Home Assistant.
- Internet access for pulling the image and VT's Python requirements (`vtherm_api` from PyPI).
  Home Assistant installs `vtherm_api` at its first start, and that is not necessarily the
  version the tests pin (`pyproject.toml`); J4's report records the version installed (CI's job
  with the latest `vtherm_api` runs the same combination).

## 2. Access for Claude (you — J2)

Claude gets SSH to this container only, as the deploy user: no account, key or token for the
Proxmox host, so the firewall there is out of its reach.

1. Generate a key pair for this project only, inside the project (git-ignored):
   `ssh-keygen -t ed25519 -N "" -f devenv/ssh/id_ed25519`. Add `devenv/ssh/id_ed25519.pub` to
   the deploy user's `~/.ssh/authorized_keys` on the LXC.
2. Copy `devenv/local.env.example` to `devenv/local.env` and fill in the host, the SSH user, the
   directory on the LXC and the URL.
   That directory is not created by the deploy: create it on the LXC yourself, and in it the
   empty marker file `.vtherm-smart-boiler-test-ha` (`touch .vtherm-smart-boiler-test-ha`), which
   tells the deploy that this host is the test LXC — without it nothing is copied and Home
   Assistant is not restarted (PB-87).
3. After the first start and onboarding (section 3): create a long-lived access token (profile →
   Security → Long-lived access tokens) and put it in `TEST_HA_TOKEN`.

## 3. Deploy

- The test Home Assistant gets its code from GitHub, never from a local copy (the owner,
  2026-12-20). Each deploy takes a fresh copy of the newest `qas` from GitHub into `.tmp/`
  (a folder `deploy.XXXXXX`), sends that commit's files and removes the copy when the script ends
  by itself, after a refusal, and on `INT`, `TERM` or `HUP`. Where the process is killed outright
  (`kill -9`), the copy stays: it is the `deploy.*` folder the next deploy names and leaves
  alone. No file of the checkout's plugin, simulator or `devenv/` is sent: a change not
  merged into `qas` cannot reach a test instance, and an uncommitted change in the checkout is
  neither sent nor counted. `--config NAME` takes `qas`'s `devenv/config/NAME.yaml`; a file that
  exists only locally is refused. The script itself must be `qas`'s, byte for byte: a checkout
  whose script differs from `qas`'s in any byte (ahead, behind or edited) is refused. Bring the
  script up to `qas` first.
- Another branch is sent only on the owner's word for that branch (the owner, 2026-12-25), so a
  change can be tested before it is merged: `--owner-branch NAME` takes the branch `NAME` of the
  same repository on GitHub instead of `qas`. With it, `--commit HASH` (the full hash of 40
  digits) takes an earlier commit of that branch instead of its newest, so a branch that moved
  on during a test can be deployed again as it was. The script itself must then be that
  commit's, byte for byte, as it must be `qas`'s otherwise. Without these arguments the newest
  `qas` is sent, and nothing not merged into `qas` can reach the test host. Wrong arguments end
  with exit code 2: a name that is not a plain branch name, `--owner-branch` given twice,
  `--commit` without `--owner-branch`, or a hash that is not a full one. A branch GitHub does
  not hold, or a commit that is not in the branch's history on GitHub, is refused (`Refused:`,
  exit code 6). Wherever this section says `qas`, the branch named stands for it.
- VT and SmartPI are the one exception: they are not this project's code and still come from
  `vendor/`. Before each deploy two checks are made (the owner's condition, 2026-12-20):
  1. Each link in `vendor/custom_components/` must point to the folder the tests' pin names (the
     `fetch` lines of `.github/actions/test-env/action.yml`, as `qas` has them) — the folder, not
     each file in it.
  2. The newest regular release of each is read from GitHub (no login; two reads per deploy or
     dry run, and GitHub allows 60 an hour without a login). If it is the tests' pin, the deploy
     goes on. If a newer release is out, the deploy stops and names both. The owner then
     decides: the pins are updated first (a pull request), or that one deploy goes on with
     `--owner-declined NAME=TAG` (`NAME` is `versatile_thermostat` or `vtherm_smartpi`; `TAG` is
     that newest release). The word holds for that release only: a later one stops the deploy
     again. A pin that is ahead of the newest release (a release withdrawn) stops the deploy the
     same way. So does a newest release that has the pin's version but stands on another commit
     (a tag moved): the owner decides, as for a newer release.

  A `vendor/` link that is not the tests' pin stops the deploy: run
  `scripts/env.sh python scripts/vendor_pins.py --apply`. It sets VT, SmartPI and `vtherm_api` to
  the releases `qas` on GitHub pins, never to others: a new release needs the owner's word and a
  pull request first (the owner, 2026-12-26). Without `--apply` it only says what differs. It
  changes nothing while tests run in the project.

  `--own-vt` makes neither check and sends neither VT nor SmartPI (see below); the record then
  says `own`.
- `--owner-declined` is itself refused in these cases. Given with `--own-vt`, given twice for one
  component, for an unknown component or not as `NAME=TAG`, it is a wrong argument: exit code 2,
  before anything else happens. Naming a tag that is not the newest release is refused, and the
  line names the newest. Given where the newest release is the tests' pin, it is refused
  ("nothing to decline").
- `scripts/deploy_test.sh --dry-run` does all of this, so it needs the network for GitHub. It
  still reads no key and no `devenv/local.env`, and connects to no host but GitHub. It prints
  the record and lists what would be sent, and keeps nothing.
- A stop in this part is one line on standard error that begins `Refused:` and ends `Nothing was
  sent to the test host.`, with exit code 6. The test host is not contacted and nothing there
  is replaced. A wrong argument ends with 2, something missing here (before any network) with
  1, and the host's own refusals with 3 to 5. Missing here means: a `vendor/` link, `python3`
  (unless `--own-vt` is given) and, for a real deploy, `devenv/local.env` or the key. A folder
  `deploy.*` that another deploy, or a killed one, left in `.tmp/` is left alone and named in one
  line (`Left alone: …`). The files are packed into the temporary folder before the host is
  contacted. A file `tar` cannot read (a link inside `vendor/` that leads nowhere, an unreadable
  file) is a `Refused:` line with "the files could not be packed" and tar's own words, exit code
  6, and the host is not contacted.
- What the deploy prints (standard output), in this order: a dry run first prints `Would deploy
  to …`; then `Source: <branch> on GitHub (<address>), commit
  <commit>.` (`qas`, or the branch given with `--owner-branch`), and with that argument the line
  `Sent on the owner's word (--owner-branch).`; one line for each of VT and SmartPI, saying it is the tests' pin and the newest
  release, or that a newer release is out and left out on the owner's word
  (`--owner-declined`); with `--own-vt` the one line `VT and SmartPI: the instance's own
  (--own-vt).`; the Home Assistant line; for a real deploy, after the host's steps, `Deployed to
  <host> (container …, port …); Home Assistant is restarting.`; and then the record in one line:
  `Record: SOURCE=github BRANCH=<branch> COMMIT=<commit> TREE=<tree> VT=<version> SMARTPI=<version>
  VT_NEWEST=<tag> SMARTPI_NEWEST=<tag>`. A dry run prints the record after the Home Assistant
  line, and the list of the files it would send after the record.
- A real deploy keeps the record in `deployed.txt` in the instance's directory on the test
  machine (`TEST_HA_DIR`, or `TEST_HA_DIR_N`), nine lines: `DEPLOYED_AT=` (UTC time, or
  `unknown` where the machine's clock gave no answer), `SOURCE=github`, `BRANCH=` (`qas`, or the
  branch sent on the owner's word), `COMMIT=`, `TREE=`,
  `VT=`, `SMARTPI=`, `VT_NEWEST=`, `SMARTPI_NEWEST=` (the last four are `own` with `--own-vt`).
  Every instance has its own. There is no `CHANGES` line and no `unknown` commit: where the
  commit cannot be read, the deploy is refused. The earlier record is removed as the first file
  is replaced, and the new one is written once all files are in place. A deploy that stops
  before anything changes leaves the earlier record as it was; one that breaks off in between
  leaves no record, never one that names files no longer there.
- A report and the pull request from `qas` into `main` name the tested commit from this record,
  and say whether its tree is the tree going to `main`.
- J4 checks the record when it starts. A test session deploys (the newest `qas`, or the branch the owner named), stands on the
  commit the deploy printed (fetch `qas`, or that branch, from `origin`, then check out that
  commit; the runner compares the commit, not the branch name) and runs the
  scenarios. Before anything connects to Home Assistant the runner makes these checks, in this
  order. At the first one that fails it ends with one line, `J4 refused: …`, and exit code 1.
  1. None of `PYTHONPATH`, `NODE_OPTIONS` and `PYTHONPYCACHEPREFIX` is set (an empty value counts
     as set): they would put other code, or cached code from another folder, in place of the
     runner's files.
  2. `devenv/j4/lib.py` is not a link (the runner's files must lie in the checkout they are
     compared in). These first two checks come before `devenv/local.env` is read.
  3. The instance's directory is set in `devenv/local.env`.
  4. `TEST_HA_SSH_USER` is there and is a plain user name. The runner reads `devenv/local.env`
     as plain `KEY=value` lines: no quotes, no `export`, no comment after a value. The deploy
     script reads it as a shell file, so a quoted value works for the deploy and is refused by
     the runner.
  5. The instance's `deployed.txt`, read over SSH once, says `SOURCE=github` once and names one
     `COMMIT` of 40 hex digits (a record of an earlier script has no `SOURCE`: the instance is
     deployed again first).
  6. The session's checkout holds that commit.
  7. Every runner file — all of `devenv/j4/` and `frontend/e2e/browser.mjs`, `checks.mjs` and
     `server.mjs` — is that commit's file, byte for byte, with no other file in `devenv/j4/`
     (`__pycache__/` folders aside). A message about a differing file names the commit and the
     file, and says to deploy again or stand on that commit. A checkout with `core.autocrlf`
     changes every file and is a possible cause.

  The read waits 30 s at most; `J4_RECORD_TIMEOUT_S` (a whole number from 1 to 9999; anything
  else is ignored and 30 s is used) changes that. Each result names the deployed commit (its
  first 8 digits) as the code tested.
- That check sees the runner's files of that moment, and some are read later. Python imports
  some runner modules later in a run: each is compared as it is loaded, and is taken from its
  file only where the bytes are still the deployed commit's, never from a cached `.pyc`. If a
  file changed, the scenario fails with "the runner's files changed since this run began: …" (an
  `ImportError`). The dashboard scenario (DB1) also starts Node later, which reads the browser
  script and its three modules only then. So the runner's files are compared again just before
  Node starts, with no read of the host; if one changed, DB1 fails with the same words. The
  rule: do not move the session's checkout to another commit, and do not edit runner files,
  while a run goes on. If it happened, stand on the deployed commit again (or deploy again) and
  repeat the scenario.
- After the script changed, every instance is deployed again before J4 runs there: an instance
  with a record of an earlier script is refused.
- `scripts/deploy_test.sh` sends the plugin, the simulator (which carries its physics) with its
  test-only stub gateway and fault injector `j4_faults`, `compose.yaml`, `compose.vendored.yaml`,
  the configuration `--config NAME` names (`devenv/config/NAME.yaml`; by default
  `devenv/config/configuration.yaml`) and, unless `--own-vt` is given, the vendored VT and
  SmartPI as files — links into `vendor/` followed — in one tar stream over SSH. It sends only
  the files of `qas` (or of the branch the owner named) as GitHub holds them, so a local edit
  reaches no instance. The machine that runs
  the script needs `git`, `curl`, `tar` and `ssh`, and `python3` unless `--own-vt` is given (it
  reads GitHub's answer; where `python3` is missing, the deploy ends with 1 before any network).
  On the test host the stream itself needs only `tar`. Each integration replaces its old copy
  whole. Then the script starts or restarts the container.
- Versions change only on the user's word. `--ha VERSION` sets the Home Assistant image's tag;
  without it the instance keeps the one it runs (its `.env`, else the image its `compose.yaml`
  named; with neither the deploy stops). `--own-vt` sends neither VT nor SmartPI and leaves
  `devenv/compose.vendored.yaml` out of `COMPOSE_FILE`, so the instance runs those installed in
  its own `config/custom_components`; without them there, the deploy stops before anything
  changes. Without `--own-vt`, the vendored ones are mounted read-only over them, as before.
- First start: open the URL, create the owner account, set the location and metric units.

The configurations have no `default_config`, so nothing scans the local network. Only the chosen
configuration is copied into `config/`, as `configuration.yaml`; the instance's own files there
are left alone.

The simulator can fit other heating circuits, by its settings or while it runs. `circuits` (or the
service `boiler_sim.set_circuits`) lists circuits fed straight by a pump of their own, behind a
fixed thermostatic valve, or mixed by the boiler or by a mixer module; without a list the
configured ones come back. `second_circuit` makes the entities of the circuit the boiler mixes
itself, and `boiler_sim.set_second_circuit` sets its faults. `lowest_water` (or
`boiler_sim.set_lowest_water`) sets the lowest water the boiler works to, whoever asks. The
services' fields are described in `sim/custom_components/boiler_sim/services.yaml`. They are for
tests only and are not kept through a restart.

## 4. The test installation

Set up in the user interface — or through the API by the J4 session you start (tests on the test
instances are started by you), with `HA_INSTANCE=N scripts/env.sh python devenv/j4/setup_instance.py
ROLE` (gateway, starts, relay, entity or standalone): it makes what is missing of items 1 to 5
(the relay role gets no simulated gateway, item 4), restarts the instance once, and sets VT's
device threshold at 1. Once Home Assistant is back, it saves the base's curve as the Boiler page
does (item 5), on every role but the relay's. On the stand-alone and entity roles it also gives
the plugin a second circuit behind a mixing valve (see "The mixing circuit" below). With the
argument `mqtt` in place of a role it only adds Home Assistant's MQTT entry on the bench's broker
(the `mqtt` service of `compose.yaml`, started only with its profile; on the entity instance,
where N11 runs), and no restart follows:

1. **VT central configuration**: with the central mode select, and VT's central boiler on, its
   threshold of devices at 1 (VT's thresholds are 0 by default, and 0 turns a threshold off, so VT
   would never switch the helper), the power threshold and the activation delay at 0, its safety
   delay at 1440 min, which the zones follow (item 2), and its two commands on the helper
   `input_boolean.j4_vt_central_boiler`, which every configuration in `devenv/config/` holds:
   `input_boolean.j4_vt_central_boiler/input_boolean.turn_on` and `…/input_boolean.turn_off`.
   VT decides whether the boiler heats; the plugin follows the helper (I12.8). Never point these
   commands at the simulated boiler.
2. **One VT thermostat per simulated zone** (`zone_living`, `zone_bedroom`, `zone_bath`):
   type "over switch"; underlying switch `switch.boiler_sim_<zone>_valve`; room temperature
   `sensor.boiler_sim_<zone>_temperature`; outdoor temperature `sensor.boiler_sim_outdoor`. Use
   SmartPI in the bedroom on the gateway role only (a zone algorithm that learns; SmartPI's own
   entry is made before the zones); on every other role, TPI in every zone. Each zone is counted
   by VT's central boiler.
   The safety delay is the central configuration's (item 1), 1440 min: VT takes a sensor whose
   state has not been written for its delay (60 min by default) for dead and switches the zone to
   its safety mode, and the simulator's steady rooms, or a steady outdoor temperature, keep one
   value longer than that. In the bath,
   window detection by a sensor, `binary_sensor.boiler_sim_zone_bath_window`, with its own window
   settings at VT's defaults (30 s, 30 s, the zone turned off) — the central configuration has none,
   and with them VT counts the window as not set up: W2 opens that window (`devenv/j4/rooms.py`), and
   is not run without it.
3. **Smart Boiler for Versatile Thermostat**:
   - Signals, answered at the advanced level: `binary_sensor.boiler_sim_flame`,
     `sensor.boiler_sim_flow`, `sensor.boiler_sim_return`, `sensor.boiler_sim_modulation`,
     `binary_sensor.boiler_sim_dhw_active`, `sensor.boiler_sim_pressure` and
     `sensor.boiler_sim_outdoor`, with `binary_sensor.boiler_sim_ch_active` and
     `binary_sensor.boiler_sim_pump_running`, and the three fault signals
     `binary_sensor.boiler_sim_low_pressure_fault`, `binary_sensor.boiler_sim_boiler_lockout`
     and `binary_sensor.boiler_sim_fault_indication`. The relay role reads only the flame, the
     flow, the return, the outdoor temperature and the weather, and takes no boiler state from the
     relay. The gateway roles (gateway, starts, stand-alone) add the gateway's read-backs (item
     5); the entity role adds the control setpoint `sensor.boiler_sim_ch_setpoint`.
   - Weather: `weather.boiler_sim_weather`.
   - Hot water: the hot-water priority ticked, on every role.
   - Boiler: the form asks the connection (by role: the OpenTherm gateway, a relay, or another
     entity), the heat source ("gas"), the boiler's type ("combi"; on the stand-alone role a
     single-function boiler with a tank) and its technology ("condensing"). The control mode is
     full control, on the relay role on/off. One unmixed circuit, which takes every room: the
     three VT zones, each with "Used by central boiler" ticked in VT (I12.11).
4. **The simulated gateway** (every role but the relay's): Settings → Devices & services → Add
   integration → "OpenTherm Gateway
   (simulator stub, test only)" → Submit. Its entry has the gateway ID `sim`. It is a test-only
   stand-in on the simulator for Home Assistant's own OpenTherm Gateway integration, which it
   overrides in this instance only (`scripts/deploy_test.sh` deploys it nowhere else).
5. **Control** (the options' menu, I8) on the gateway roles. The gateway and starts roles have a
   gateway with a thermostat; the stand-alone role has a gateway alone, with no terminals asked.
   The entity and relay roles are described after this item. **Boiler interface** — gateway
   connection "Gateway with a thermostat", thermostat terminals "OpenTherm thermostat" (the
   gateway ID `sim` is asked only where there are several gateways); **Heating** — the read-backs
   `sensor.otgw_sim_boiler_control_setpoint` (heating setpoint the boiler received) and
   `binary_sensor.otgw_sim_boiler_master_ch_enabled` (heating on/off); **Control device** — the
   write path "OpenTherm Gateway", only for an entry made before the connection question;
   **Heating curve** — slope 0.97, shift 1.3 and lowest water 20 °C (the form asks the lowest
   water; slope and shift are saved on the Boiler page once Home Assistant is back, the same on
   the starts role; the starts role's own curve — slope 1.07, shift 1.7, lowest water 25 °C — comes
   only when `base.py starts` is run afterwards, see "The starts criterion on four instances" in
   section 5); **Link with Versatile Thermostat** — the helper
   `input_boolean.j4_vt_central_boiler`. The runner puts this base back after each scenario
   that changes it (`devenv/j4/options.py`, saved item by item through the menu by
   `devenv/j4/walk.py`; `tests/integration/test_j4_walk.py` walks the same base through the
   real options flow), also when the scenario stops half-way, and enables again any VT zone entry
   a scenario disabled. Before each scenario it checks the instance's base and role — the
   gateway topology the scenario needs, a starts instance's stored curve — reading again after
   10 s before it refuses, as Home Assistant writes a save to disk a few seconds late; a refused
   scenario, or one whose precondition does not hold (Q5 with SmartPI still learning from
   scratch), reads NOT RUN with its reason. B6 restarts the instance's own directory
   (`TEST_HA_DIR_N`). Every configuration names its role in `input_text.j4_role` (gateway,
   relay, entity, standalone, starts): a scenario runs only on an instance of its role, and
   `base.py` walks only its own role's base. Control is switched through "Control mode",
   "Control on", strictly: while the entry is not running yet the save is tried again for 30 s,
   and a refusal fails the scenario unless it expects one (G2, G3, R8, N3, N4, K5). B1, B2, B3
   and B6 also read the plugin's journal (`vtherm_smart_boiler/journal`): the hand-back before
   "stopped" and the boiler taken again after "started" — after a kill, no hand-back. B1, B3,
   B5 and B6 also check the history's copy (I14.23): the start read the copy, then the recorder
   only since its end (the plugin's diagnostics, `history_start`, and its log line), and the
   Smart Boiler page's days and burns after the start are those before the stop, a burn's ends
   within a second — the copy keeps whole seconds (F28) — (`devenv/j4/history_copy.py`). E4 and Q1 check the comfort correction's limit written exactly
   (L12); while the correction is not offered (I22), they read NOT RUN, as Q5 and Q6 do.
   - At the advanced level, the signal "Wired thermostat setpoint"
     `sensor.otgw_sim_thermostat_room_setpoint` (the wall thermostat's own setting, 21 °C 06:00–22:00
     and 17 °C otherwise, UTC), where the simulator shows it: the gateway configuration has a
     wall thermostat, the others have none.
   - The entity role has no gateway. Its control device is `number.boiler_sim_flow_setpoint` and
     `switch.boiler_sim_ch_enable`, both written as held, handed back with the value 0 (the
     boiler's own control); it asks no read-backs, takes the control setpoint from
     `sensor.boiler_sim_ch_setpoint`, and its heating curve is as above. The relay role has the
     relay path: `switch.boiler_sim_relay` as a separate relay contact that reports its state,
     off at power-on and at rest, with no off timer and no room controller of its own, and no
     heating curve.

No monitoring period holds control back (the user's decision, 2026-10-08): control may be switched
on as soon as the installation is set up; the boiler diagnosis comes after 7 days of data.

Other write paths: each role has its own configuration in `devenv/config/`. The gateway role uses
`configuration.yaml`, the deploy's default (there is no `gateway.yaml`); the others are sent with
`--config relay`, `--config entity`, `--config standalone` or `--config starts`. The entity path
has `write_type: held` and `ch_write_type: held` in the `boiler_sim:` block of `entity.yaml`, with
`number.boiler_sim_flow_setpoint` and `switch.boiler_sim_ch_enable`; the switch hand-back uses
`switch.boiler_sim_external_control`. `device` in the same block makes that device follow one of
the plugin's own device files instead (T9): `ems_esp` lapses at the file's time and takes its 0 as
heating off; `esphome_opentherm` holds what it was given until it restarts, then starts from
`initial_setpoint` (unknown without it). The relay (an on/off boiler) is `relay.yaml`: it has the
relay block and no wall thermostat; the control mode is "On/off (relay)" and the relay path uses
`switch.boiler_sim_relay`, declared as the block gives it, with "This relay or thermostat entity
is not a setting stored in the boiler's memory" ticked. The firmware MQTT path needs a broker (the
bench has one: the `mqtt` service of `devenv/compose.yaml`, started only with its profile) and
`mqtt_topic` in the configuration — only if the stub route fails. The deploy sends only `qas`'s
files as GitHub holds them, so a local edit of a configuration reaches no instance: a change goes
through a pull request into `qas` (section 3), and is deployed from there.

The hot-water tank: the stand-alone configuration (`standalone.yaml`) also has one, for the
plugin's hot-water request. The boiler heats it by its own setpoint, 50 °C, and its own switch-on
difference, 5 K: it starts when the tank is more than 5 K below the setpoint and stops at the
setpoint, and the heating pauses meanwhile. A changed setpoint counts at once. The tank rests at
48 °C and loses no heat by itself, so it changes only with draws and charges. The setpoint you
write is `number.boiler_sim_dhw_setpoint` (40–65 °C): the simulator keeps what is written there
through a restart and a crash, as a gateway keeps the setpoint it was sent. The gateway stub shows
the tank's temperature (`sensor.otgw_sim_boiler_dhw_temp`, OpenTherm ID 26), the setpoint the
boiler confirms (`sensor.otgw_sim_boiler_dhw_setpoint`, ID 56) and hot water switched on
(`binary_sensor.otgw_sim_boiler_master_dhw_enabled`); the simulator shows the boiler's switch-on
difference as EMS-ESP does, as −5 K (`sensor.boiler_sim_dhw_hysteresis`). The stub of every
gateway configuration also shows the boiler's ignition counts: failed burner starts
(`sensor.otgw_sim_boiler_unsuccessful_burner_starts`, ID 113) and flame losses
(`sensor.otgw_sim_boiler_flame_signal_too_low`, ID 114). They start at 0, are kept through a
restart, and read 0 after a gateway reset until the gateway reads them again. For the stand-alone
role, `setup_instance.py` makes the boiler a single-function one with a tank and picks all these
entities. The same configuration has the bench's own answer to the request, shaped as the user guide's
example (I25): while `input_boolean.j4_answer_request` is on, `j4_hot_water_request_raise` sets the
tank's setpoint to the normal value in `input_number.j4_hot_water_normal` (50 °C) plus 6 °C, never
above the entity's maximum, when the request turns on; `j4_hot_water_request_put_back` writes the
normal value back on the plugin's event `vtherm_smart_boiler_hot_water_request_ended`, at Home
Assistant's start, and when the setpoint has stood above the normal one for 10 minutes with no
request on — never a value read before, so a crash cannot make it creep. A third automation,
`j4_hot_water_request_ended`, writes each event's outcome into `input_text.j4_hot_water_request_ended`,
which the runner reads, also across a restart. The request's entity ID depends on the entry's name,
so the runner writes it into `input_text.j4_hot_water_request` and the raise's trigger reads it from
there. Before a crash, the runner saves Home Assistant's restore states, so the gate comes back as it
was. It skips an entry that is already there, so an instance set up before needs to be
cleared and set up again.

The simulated house, `average` in every configuration, follows a change with a time constant of
22 h: a room at 20 °C cools about 0.65 K in an hour at +3 °C with the heating off (L16; 40 h
before 2026-11-22). In `configuration.yaml` the bedroom, the SmartPI zone, is light and has a
radiator 2.5 times its design load (`zones: radiators_light_bedroom`). There SmartPI's learning
from scratch ends in about 11 h in the simulator's model. A bedroom at the house's pace stays at
about 20.0 °C, the top of SmartPI's learning band, and never ends a phase (L15). Q5 reads NOT RUN
while that learning goes on.

The mixing circuit (I28): the stand-alone configuration (`standalone.yaml`) and the entity
configuration (`entity.yaml`) heat the living room with an underfloor loop behind a mixing valve
(`zones: shared_loop`, `mixing:`). The bedroom and the bath keep their radiators, fed straight from
the boiler. The valve mixes the boiler's water with the floor's return, and its water flows only
while the boiler's pump runs. Its full stroke takes 120 s. The mixed water after the valve is
`sensor.boiler_sim_mixed_water`; the floor's return and the valve's position are shown too
(`sensor.boiler_sim_mixing_return`, `sensor.boiler_sim_mixing_valve_position`). The two roles drive
the valve in the two ways the plugin offers:

- stand-alone: drive A, a controller that takes a target, `number.boiler_sim_mixing_target`
  (20–55 °C, starting at 30 °C); the controller moves the valve itself;
- entity: drive B, a valve that takes a position, `number.boiler_sim_mixing_valve` (0–100 %,
  starting closed); the plugin moves it with its own loop.

On these two roles `setup_instance.py` adds the circuit "Floor" through the options' "Add circuit", once the
plugin's entry exists and VT has handed it the rooms (tried every 5 s, up to 3 min): the living
room, marked underfloor; "mixing valve run by the plugin"; highest water 45 °C; the mixed water's
sensor above; its own curve (the slope its underfloor room gives, 0.5, stored at the save; no
shift — the page's, I28.9); the drive and its entity; the floor's own
safety limiter confirmed. The first circuit keeps the bedroom and the bath. The simulator keeps the
valve's command and the controller's target through a restart. An instance set up before needs to
be cleared, deployed with this configuration and set up again.

## 5. What runs at J4

The runner is `devenv/j4/`, and its results make the version's test report
(`docs/en/testing/reports/README.md`). That page lists every script of the runner and says where
a run's results are written (`research/<date>-j4-results.md`, git-ignored).

The acceptance scenarios of `docs/en/development/plans/plan-0.2.md` (J4) run first in-process
(`tests/integration/test_acceptance.py`), then here through the API. Scenarios drive the simulator's
services — `boiler_sim.set_outdoor`, `fail_signal` (a boiler signal; `gateway`: the gateway out of
reach, its commands dropped — the lost link; `relay`: the relay's state unknown;
`thermostat_setpoint`; a fault signal), `force_setpoint` (another controller), `ignore_writes`,
`refuse_id1` (confirmed, then dropped), `clip_setpoint`, `drop_override` (a single fall-back),
`start_dhw`, `set_topology`, `set_zone_mode` (a zone VT switched off closes its valve),
`set_room_temperature` (one room set at once, as to 4 °C for frost), `fail_room_sensor` (a room's
thermometer unavailable), `freeze_room_sensor` (a room's thermometer stuck on its value, still
available — T3 brings VT's safety mode about with it), `set_window` (a room's window sensor `binary_sensor.boiler_sim_<zone>_window`
open or closed; the room loses heat five times as fast while it is open), `reset_gateway` and
`restart_device` (a lost command with a trace), `set_device` (the writable setpoint's device as
one of the plugin's device files describes it, in place, with its `initial_setpoint` after a
restart; without a file, the configuration's own again), `relay_restart` (seen, or with `reported: false`
unseen), `relay_wifi_loss`, `relay_switch` (an automation or its button), `set_wall_setpoint`
(the wall thermostat's setting by hand until its program's next switch, or with `hold` through
them; without a temperature, back on its program), `set_fault`; with the tank, `draw_hot_water` (a tap runs, and the tank cools), `set_tank` (the
tank's temperature, or the boiler's own setpoint or difference, set at once), `hold_dhw_charge` (no
charge, as when the boiler's hot-water timer is outside its program) and `freeze_dhw_setpoint` (the
confirmed setpoint stops following, at once or after a few more writes); with the mixing circuit,
`fail_signal` with `mixed_water` (the mixed water's sensor unavailable; also `mixing_return`,
`mixing_valve`, `mixing_target`, the entity alone), `stick_mixing_valve` (the valve stuck where it
is, commands still arriving) and `ignore_mixing_target` (the controller keeps its own target, with
`read_back` shown on its entity); and on any
configuration `ignition_faults` (failed starts and flame losses raise the counts) and
`reset_ignition_counters` (both counts back to 0, as a service technician resets them) — the
stub's own `opentherm_gw.reset_gateway`, the options (control switched through them: "Control mode", "Control on", I11), and
the test-only fault injector `j4_faults` (declared in every configuration but `starts.yaml`): `monitor` (the
plugin's own monitor fails, or works again), `restart_with_stores` (the entry stopped, its stores
replaced or removed as a crash, a lost file or another version leaves them, and started again;
with `options`, `minor_version` and `leftovers`, the entry as an earlier version stored it and
the entities it left, so Home Assistant runs the plugin's migrations at the start; with
`hot_water_request`, the request's store too, and with `heat_now` the store of the removed
built-in "heat now", as an earlier version left it; with `history_removed`, the history's copy, so
the start reads the recorder in full), `restore_entry` (the entry's own options and minor version back, those leftovers removed),
`stored_entry` (the entry's version, minor version and options, as a response) and
`remove_options` (answers taken from its options, as an entry made before 0.2.2 lacks them). It is
sent to the test Home Assistant only and is never part of the plugin's release. Y1 and Y2 start
the entry as the two earlier betas stored it, made by each tag's own setup script and base walk
(`devenv/j4/upgrade_stores.py`), and put the instance's entry back after
(`devenv/j4/upgrade.py`). Z1 to Z8 run on the stand-alone instance, with its tank
(`devenv/j4/tank.py`). The hot-water request (I22): a request made by the plugin's button and
answered by the bench's automation — the setpoint raised, the charge, the request off at its
start, the setpoint put back, a second press and a press while charging refused, both journaled
(Z1); a request no automation answers — an old call with the entry's ID refused, nothing written,
no charge, the request off after 5 minutes with "no charge" (Z2); a request cut short by a clean
restart (Z3) or a crash (Z4), which comes back off and stays off, the event telling "cut short" and
the setpoint put back to the normal value with exactly two writes — the raise and one put-back
(L51). Z1 and Z2 check the event's outcome too. What the removed built-in "heat
now" still owed: an upgrade from options minor 32 with a "heat now" script among the signals and
the old store owing the setpoint — the field dropped, the setpoint written back once and confirmed
(Z5) —, and the same with the boiler's confirmation frozen at the raise — one write, then the
repair naming the value, nothing more, the repair gone once confirmed (Z6). Each request scenario
starts with the request's store and the old store emptied by `restart_with_stores`; a failure's
diagnosis keeps the plugin's request lines (L29).
Z7 checks the ignition counts: a true 0 reads as 0, more
than 2 rises in a day raise the alarm, the page's card has the same counts, and a reset counts nothing; Z8, run a day after Z7, checks
the week's warning. The runner reads the recorder's history with its end time given: without
one, Home Assistant answers for one day from the start, and Z8's week came back empty (L31).
N9 and N10 (T9 of the device templates' plan) run on the entity instance as modes of it, with
nothing else to set up. Each makes the simulator's device follow one of the plugin's own device
files (`set_device`), sets the entry up for that device through the options' forms — the
connection, the interface, the control device —, and puts the instance's base back at its end,
also when it stops half-way: the connection "Another writable entity" with its answers, the
simulator's own device. N9 follows EMS-ESP's file: the setpoint lapses at the file's time and
"off" is its setpoint 0, with no heating switch and the hand-back by timeout. It checks that
control keeps the setpoint alive, writes "off" as 0 and repeats it while VT asks for no heat, and
hands back by letting the setpoint lapse within the file's time. N10 follows ESPHome's file: the
setpoint and the switch are held until the device restarts, then the setpoint starts from
15 °C. It checks that control writes them again once the device is back, with no alarm, stops
heating by the switch and never by 0, and hands back by value. Each has its in-process test
(`tests/integration/test_j4_paths.py`). The runner's clean state puts the simulator's own device
back before and after every scenario, and the base check reads the entry's connection too: on the
entity instance it must be "Another writable entity".
N11 (L48, #369's MQTT reports) runs on the entity instance too, with an MQTT broker beside it:
the compose file's `mqtt` service, Eclipse Mosquitto 2.0.20, started only with its profile and
reachable inside that instance's own network only; `setup_instance.py mqtt` adds Home Assistant's
MQTT entry and a sensor reading the return temperature from `ems-esp/boiler_data`
(`devenv/README.md` gives the steps). It sends valid reports for 5 min, then empty, cut-off and
field-less messages until the return reads stale among the signal problems, then a valid one: only
a message that holds the value counts as a report. It puts the mapping and the base back at its
end. Its in-process test runs it against Home Assistant's MQTT test double
(`tests/integration/test_j4_mqtt.py`; the scenario: `devenv/j4/ems_esp_mqtt.py`).
A settings save that keeps control has four scenarios: S3 and S4 on the stand-alone instance, B7
on the gateway instance with the OpenTherm thermostat, and N12 on the entity instance. S3 and B7
make the rooms call and switch control on; S3 waits up to 300 s until the boiler heats under
control, B7 waits 60 s and checks the override is held. Each then saves a curve slope 0.02
steeper (S3 through the options walk, B7 through the plugin's options) — a change outside the
write path — and watches the gateway's override every second for 90 s. Checked: the override held
at every poll; no setpoint 0 (the hand-back's last command) since the save; the journal since the
save holds `kept_at_save` and `took_over` and no `handed_back`; Control is on and still heating
(the control state reads "heating"; an unknown state fails), not just not handed back. Logged:
the time from the save to each setpoint command (the final keep-alive, then the new run's first
write), and the simulator's CH flag as a note only, as it also drops for hot water or control's
own "off". The simulator lapses the setpoint at 60 s and stops a stand-alone boiler without it,
so a missed carry shows in the override. The slope is put back at the end.

On the stand-alone instance the valve's drive of the "Floor" circuit (behind a mixing valve)
holds while control holds the boiler, and the plugin refuses by design to carry control through
a save while a valve is held. So S3 takes that circuit off for its run, through the plugin's
options as a user removes it, and puts it back after, as the instance's set-up adds it, control
switched off first, then stores the floor's curve (slope 0.5, shift 0.0) through the Boiler page
and fails where that save fails. S4 shows the refusal that S3 avoids: the same save with the
Floor circuit in place. Like S3, it makes the rooms call, switches control on and waits up to
300 s until the boiler heats under control. Then it waits up to 300 s until the Floor circuit's
drive shows "regulating" in Control state (its target written, the valve held), and fails
without saving where it never does. After the save it waits 30 s, not S3's 90-s watch of the
override, and checks that setpoint 0 was sent within that time and that the journal since the
save holds `handed_back` and no `kept_at_save`. It also reads the plugin's log and wants the
line "The settings save hands the boiler back" to give the held valve (`mixing_holding`) as the
reason. A failed S3 or S4 keeps that log line in its diagnosis. S4 is not run where the instance
has no floor circuit behind a mixing valve; the slope is put back at its end. N12 checks the same
refusal on the entity path: a held entity with a value hand-back still hands back at the same
save — the value 0.0 is sent to the entity within 30 s, and the journal holds `handed_back` and no
`kept_at_save`. The bench has no EMS-ESP instance under control (N11 only reads), so no scenario
brings its carry about.
After the full J4 on `qas` 9924a54 (I17.5), each with its in-process test
(`tests/integration/test_j4_drops.py`, `test_j4_paths.py`, `test_j4_units.py`): D1 and D2 set
the wall thermostat 1.5 K above the living room it measures, held through its program's
switches, and put it back on its program after — with every write dropped or ignored the
boiler heats on the thermostat's own call, which its night's 17 °C does not make (L34); C5
counts the setpoint sent again from the last read that still found the gateway's read-back
unknown, as the plugin sends it in the very second the gateway is back (L35); U1 and U2 forget
the control memory once the outdoor temperature is set, so the curve's outdoor mean — kept
across reloads, over 12 h for an underfloor circuit — starts there, and check it at the end
(L32); R7 waits for the relay on for good and checks VT calling and the relay on just before
the reload (L33); E6's short-cycling boiler has a 2-K band each side, so it starts about 11
times in E6's hour in the simulator's model, where 6 are asked (L36,
`tests/sim/test_control_loop.py`); T1 first, right after the switch to US customary units and before any save reloads the entry, reads the plugin's entity registry and checks each of its own temperature sensors in the unit Home Assistant shows it in (the user's own unit, else the pinned one, else °F) against its °C reading, noting which sensors are pinned, which kept their unit and which were judged by their unit only; where any sensor shows the same unit before and after the switch, nothing shows it was written again, so T1 waits out the plugin's whole write interval from the switch (about 5.5 minutes) before judging, and otherwise judges each as soon as it shows its new unit (once the entry has reloaded after a switch, Home Assistant keeps the sensors' old unit through every later switch until one with `update_units`); it checks "Control mode"'s cut-off texts in °F, and saves the cut-off threshold at 70 °F, checking that the journal keeps it as 21.11 °C with the band shown unchanged kept, then 68 °F back to 20 °C; T1 tolerates no alarm and, back in °C, starts the entry
again with its history's copy removed — the full read an options save makes — and watches
10 minutes with control on for any outdoor suspicion, the curve using the sensor (F29). Q6 (`devenv/j4/corrections.py`) is not run while the comfort correction is not offered
(I22), as E4, Q1 and Q5; otherwise it sets up its own house for the comfort
correction's trim below the curve: the curve at 46.2 °C at +3 °C (slope 1.3) with the correction
on, every room put at 17.6 °C — about where VT's TPI holds it under its setpoint, so its valve
opens long enough from the first cycle —, then each room's setpoint set to 18 °C a third of VT's
cycle after the one before (100 s with VT's 5 min). VT starts a thermostat's cycle anew when its
setpoint changes, so the valves open in turn and one is always open: VT's central boiler stays on
and the burner burns without a break. Set at once, the three valves shut together for most of
each cycle, the burner starts once a cycle, and the trim, which waits while the boiler starts more
often than before it, barely moves (L30). Q6 waits for every room under 70 % open — the plugin
counts a room short only fully open — and notes each room's duty and temperature;
`tests/test_j4_q6.py` shows the house in the simulator with the plugin's own control. Instance 1's
`configuration.yaml` also holds `input_boolean.j4_circuit_asks`, the switch through which E7's
circuit run by other automation asks for heat; E7 adds that circuit through "Add circuit" and
removes it at its end. Its `input_boolean.j4_set_control` drives the automation "J4 set
control", which calls `vtherm_smart_boiler.set_control`: I2 switches control through it, and
checks the same action called with the runner's token — a person's — is refused; I1 ticks
"Control on" together with another change, the hot-water priority in "Hot water" (I11). Its
`input_boolean.j4_living_heater` is a second device in the living room: T4 makes a VT thermostat
for it and a VT parent over it and the room's valve thermostat through VT's own flow, and removes
both at its end; T5 leaves the bath outside the boiler through the plugin's repair, and undoes it
(I14.8, `devenv/j4/rooms.py`). Both read the rooms by their real entity IDs from the Smart Boiler page's
installation command, and the circuit's mark from its own form — the diagnostics redact entity
IDs (L28) — and compare the diagnostics' counts with them. P2 reads what the Smart Boiler page
reads: the installation with the condensing return for the boiler's heat source, the curve with
a draft that saves nothing, the days, the burns, the hot-water charges and request, and the boiler
diagnosis's method, cause of "provisional", days read back and spans
(`devenv/j4/page_checks.py`); P3 saves the setting "Smart Boiler page in the sidebar" alone, off and
on again, with control on, and reads the result from Home Assistant's list of panels
(`devenv/j4/sidebar.py`). Their results come from entity states and the simulator's command counters (attributes of
`sensor.boiler_sim_persistent_writes`: commands per path, `ch_writes`, `relay_commands`,
`dhw_enable_writes`, and with the tank `dhw_setpoint_writes` and `dhw_setpoint_log`, the writes
to its setpoint, through restarts too; its state counts only writes of type persistent). The starts criterion
(decision 8 of `docs/en/development/plans/plan-0.2.3.md`; `docs/en/specification/scope.md`, fixed values) reads the monitor's starts per hour
over 24 h at +8 °C and at −5 °C, each with a ±3 K daily outdoor swing, against the boiler's own
regulation's, with the rooms as warm as under it (comfort parity): at most 1.10 times its starts,
or at most 6 starts an hour with a median burn of at least 10 min (decided at K4, 2026-11-17).
In-process the test carrying the swing stays a strict xfail with VT's default 5-min TPI cycle and
passes with a 15-min one, the cycle the plugin advises. Z3
measured the criterion holding only with the comfort correction off
(`research/2026-10-02-z3-starts-ratio.md`). The addresses contacted are the instances'
`TEST_HA_URL` and `TEST_HA_URL_N`, and the test machine over SSH. What is read: the deploy's
record, as the runner starts; the instance's stored entries, in the base check before every
scenario; the instance's log, for the diagnosis of every failed scenario, for the plugin's start
lines (B1, B5) and for why a save handed back (S4). What is killed: the instance's container (B6
and Z4). What is changed: a file in the instance's directory (X1). B3 also reads the log.

T6 (W21, `devenv/j4/rooms.py`) sets the bedroom's own safety delay to 10 minutes through VT's form
and puts the room 2 K under its target; a helper keeps the outdoor value moving from the start, so
that its clock is not old as VT reloads the room. Then it loses the outdoor sensor (`fail_signal`
`outdoor`) and freezes the bedroom's thermometer. About half the delay later, the alarm "VT gets
nothing new from the outdoor sensor" and its repair issue must be on, with VT's safety mode still
off and no room named. Once VT cuts the bedroom, the alarm names it and stays on for 10 minutes
more. With the signal back and the thermometer free, both go within 5 minutes. Everything is put
back at its end. The bench's clean start does not change: its rooms' delay is 1440 minutes, so the
early warning there needs a sensor gone for 12 hours. A safety rate of 0 and a missed event of VT
cannot be brought about there; the in-process tests cover them.

C8 (W29, `devenv/j4/run.py`) runs on the gateway instance. The simulator has a sensor for the
gateway's own count of its restarts, `sensor.boiler_sim_gateway_restarts`: no unit, as the OTGW
firmware's reboot count, kept through Home Assistant's restart, unavailable while the gateway is
away, and one higher once the gateway is back (not at the reset). C8 picks it as the restart
indicator, and the page's count of the last 24 hours reads none. After one `reset_gateway` the
setpoint is sent again as in C5, the count reads 1, the journal holds the restart once with its
seconds, and there is no hand-back and no alarm. At its end, also where a check failed, it takes the
indicator off, so that C5 runs without one.

X1 (I19.12, `devenv/j4/device_files.py`) runs on instance 1: a negative scenario for the device
files. While control holds the boiler, it puts a broken copy of the gateway's device file in
place and restarts Home Assistant cleanly. A restart, not a reload: the plugin reads its device
files once per run and keeps that read until Home Assistant restarts. X1 checks the repair issue
naming `otgw.yaml`, the connection at monitoring only (the blocker `device_file_not_checked`), the
boiler handed back at the stop and not taken again, and that "Control mode" keeps full control,
waiting for the file — shown beside monitoring only, with its note on the device file — while a
save keeps it and takes nothing. Then it puts the good file back, restarts again, and checks that
the issue is gone and that control, back as it was left with full control, can be switched off
and on again. What it needs on
the test machine: SSH as the deploy uses it, and the instance's `TEST_HA_DIR` in
`devenv/local.env` (without it X1 is not run). What it does there: in that directory, and only
where the deploy's marker file is, it copies
`custom_components/vtherm_smart_boiler/device_templates/otgw.yaml` to
`custom_components/vtherm_smart_boiler/.j4-otgw.yaml.good`, outside the device files' folder, and
writes the file again with one more line, `max_c: 90` under `min_c: 8` — a water limit the format
does not have. At its end, also when it stops half-way, it puts the good copy back and, where the
broken file was read, restarts Home Assistant on it. A good copy an earlier run left goes back
first; a deploy removes it with the plugin's folder. Its tests
(`tests/integration/test_j4_device_files.py`, `tests/test_j4_scenarios.py`) run X1 in-process and
its commands in a local shell, on a copy of the files: X1 passes on the plugin, and fails where
the check lets the broken file through.

DB1 (`devenv/j4/vt_dashboard.py`) checks the plugin in the real VTherm Dashboard. The deploy sends
no dashboard: DB1 needs the VTherm Dashboard with its entry on the instance, and reads NOT RUN
without it. With it, DB1 runs on an instance of any role.
CI's browser tests mount the plugin with a fake Home Assistant. DB1 opens the dashboard the
instance serves, in a headless Chromium signed in with the runner's token, so the dashboard mounts
each part of the plugin as it does for a user: with all its props, `language` included (F33).
First, the dashboard's entry is loaded, and `vtherm_dashboard/get_ui_plugins` lists the plugin
once, installed and ready, with its module's address. Then the commands the dashboard's parts send
answer in the shape the plugin's frontend reads: `alarms`; `zone` for each of VT's thermostats as
the dashboard lists them, each room of the plugin's installation a room there; `settings`; and a
`settings/save` with "General" left unanswered, which the plugin refuses — nothing saved, nothing
reloaded. Then come the views, at 1280 px in English and at 390 px in Polish: the Overview with the
plugin's four widgets (the curve's only where the installation has a curve), the plugin's tab with
its nine pages, each room's thermostat overview with
"This room and the boiler", and Configuration with the plugin's settings. In each view the
dashboard has loaded the plugin, the plugin declares the parts DB1 knows and no other, each part is
mounted with the host's props, drawn and shows no error, nothing reads "could not be shown", and
the browser's console and the page show no error. Last, with control off, DB1 reloads the plugin's
entry and checks that the dashboard lists the plugin again and that the widgets and the room's
widget still mount; with control on it leaves the reload out and says so, as a reload hands the
boiler back. DB1 only looks: the runner neither switches control off before it nor resets the
instance after it (`LOOKS_ONLY` in `run.py`; on 2026-12-10 that switch-off cost a starts
measurement its window). What it needs on the machine that runs J4: Node.js, the page's packages
(`npm ci` in `frontend/`) and Chromium (`scripts/bootstrap_browser.sh`). Without them DB1 is not
run and says what is missing; the same on an instance without the dashboard's entry. The browser
script (`devenv/j4/vt_dashboard.mjs`) gets the instance's address and token in its environment and
refuses every request to another address. Its tests (`tests/integration/test_j4_dashboard.py`,
`tests/test_j4_dashboard.py`) run DB1 in-process, with stand-ins for the dashboard and the browser:
DB1 passes on the plugin, and fails where the plugin is not listed, where a command answers in
another shape and where the console shows an error; without a browser it is not run; with control
on it passes without the reload, control still on, and in a batch nothing switches control.

MV1 to MV8 (I28, `devenv/j4/mixing.py`) run on the two instances with the mixing circuit: the
stand-alone one (drive A) and the entity one (drive B). Each scenario reads the drive from Control
state's `mixing_circuits` and brings its situation about in that drive's way. Without the circuit
it is not run, and says why. Each judges the simulator's entities and the plugin's own attributes:
Control state's water and reasons, the circuit's target, state and safety, the alarms, the journal
and the writes to the drive's entity. Control goes on only once no room outside the scenario's
calls: a room calling at the first step would claim the radiators' water for 15 minutes. It also
waits until VT runs every calling room at full duty through a cycle start — VT's `on_percent` at
least 0.99 and the room's valve on for 70 s in a row, within 20 minutes (L52, J4 on `qas` bdc1a78):
VT applies a room's new duty only at its next cycle, and the cycle running keeps its short on-part,
after which VT's helper goes off and control lets the boiler go. A window the mixed water is held
in is judged only on the looks while control heats, and the boiler must heat at 80 % of them; of
those, only the looks while the burner burns count (L54, J4 on `qas` f2aec5b: in a pause of the
burner's own the boiler's water falls), at least three.

- MV1: every room calls. The boiler's water is the radiators' curve (Control state's target, the
  sensor "Curve water now"), above the floor's target plus 5 K. The mixed water reaches the floor's
  target within 1.5 K and stays within 2 K for 5 minutes. A: the controller's target is the
  circuit's; B: the valve is neither shut nor fully open. No mixing alarm.
- MV2: only the living room calls. The boiler's water is the floor's target plus 5 K, with the
  reason `mixing_only`, below the radiators' curve, and the last setpoint written is that. The
  mixed water reaches its target.
- MV3: the claim. From MV2's state the bedroom calls for a few minutes: the water rises to the
  radiators' curve. Then the bedroom stops calling: for 10 minutes the water stays at the curve,
  never `mixing_only`. It falls back to the floor's need no earlier than 15 minutes (the hold) after the
  bedroom's last call.
  B only (W58), about an hour in all (an estimate): the bedroom calls only once the mixed water has
  stayed within 1 K of its target for a minute and the boiler's flow is under 36 °C, waited for up
  to 45 minutes. Within two minutes of the call reaching control the setpoint written is near the
  curve (2 K below it). In that same step the valve is partly closed, to the position for the new water,
  worked out from the readings just before the step, within 3 percentage points. Nothing moves the
  valve for its two minutes. Then the mixed water comes to its target and stays near it, as in MV1,
  with no mixing alarm. NOT RUN where the call would raise the water by less than 3 K. NOT RUN too
  where, before the call reached control, the boiler's water had already risen past the new
  setpoint − 1 K, or was more than 1 K cooler than the mixed water: the plugin then rightly takes
  the ramp. On A the ramp stays, and nothing of this is checked.
- MV4: the mixed water too hot. Outdoors at −15 °C, every room calls, the boiler's water at about
  55 °C. The trip is timed from the start of the last unbroken stretch above 45 + 2 °C before the
  alarm, not from the first pass (L52). A: the runner writes the controller's highest target and makes it ignore every target
  after (`ignore_mixing_target`). B: the runner writes the valve fully open for 160 s, then sticks
  it (`stick_mixing_valve`). About 60 s after the mixed water passes 45 + 2 °C the valve is
  closed: the drive's state `safety`, `too_hot`, the close written (A: the controller's lowest,
  20 °C; B: 0 %), `alarm_mixed_water_too_hot` on, the journal's `mixing_closed`. About 180 s after
  that close, still hot: `alarm_mixing_valve_not_closing` on and the boiler's water capped at
  45 °C. Then the fault ends; the mixed water must be back at or below 45 °C with both alarms off.
  B only (W60), about 20 to 40 minutes in all (an estimate): before the stuck valve a sound one is
  tried. Only the bedroom and the bath call, so the floor's valve was last written 0 %. The runner
  opens it once by hand. The alarm must come about a minute after the water passes 45 + 2 °C, and
  0 % must be written then. The valve shuts and the water is back at or below 45 °C, with no second
  stage. Then comes the stuck valve, as above. There 0 % counts only from the alarm on, and must be
  written again about every minute until the alarm ends or the watch is over.
  B only (W58), about 7 minutes more: the runner forces the valve open only once the plugin's own
  loop has opened it to 25 %. From the mixed water 3 K over its target until the alarm, what the
  plugin writes may only fall. Writes of 100 % are the runner's and do not count. This does not
  tell the closing in proportion from the loop's own: the water warms so fast that the loop alone
  closes as quickly. The check's text names the rule Control state showed.
  At the end the outdoor temperature goes back to +3 °C and the control memory is forgotten, so
  the curve's outdoor mean starts there again.
- MV5: `fail_signal` `mixed_water`. Within a minute `alarm_mixed_sensor_lost` is on, the drive's
  state `safety`, `sensor_lost`, its command closed (B: the valve shut), the journal's
  `mixing_closed`. On both drives the close counts only where it was written after the loss. The radiators still heat. The sensor back: the alarm off and the drive
  regulating again.
- MV6: the hand-back. A: the runner sets the controller's target to 50 °C, control takes it, and
  control off writes back 45 °C, the circuit's maximum; then the same with the controller's own
  30 °C, written back as 30 °C. B: control opens the valve, and control off writes 0 % and the
  valve shuts. The controller's starting target is put back at the end.
- MV7: the fixed target. The circuit's form is set to a fixed 35 °C. The circuit's target is 35 °C,
  the boiler's water the higher of the radiators' curve and 40 °C, and the mixed water reaches
  35 °C. The form is set back to the curve (slope 0.5, no shift) at the end.
- MV8: the floor's own curve saved as the Smart Boiler page saves it (I28.9), with control off:
  the plugin's `curve/save` with the circuit's slope and shift. A slope of 4.5 or 0.1, a shift of
  +20 or −16 K, is refused and nothing is stored. 1.2 and +3 K are saved: the page shows them and
  the circuit's target rises, never above 45 °C. The curve put back, the target returns.
- MV9 (W58): hot water made while the floor heats, on the entity instance only, about 70 minutes
  (an estimate). Only the living room calls. Once the valve stands 10 percentage points wider than
  the limit for water of 70 °C, which in the simulator takes some 13 minutes, the runner starts
  35 minutes of hot water (`start_dhw`). The simulator shows the boiler's water at 70 °C a minute
  later. Within a minute of that the valve must close to the limit for that water, in one write, to
  1 percentage point. Nothing opens it for 22 minutes. Then it opens again while hot water still
  runs, 5 % a step at most and no wider than 1.5 times the limit. Control state's `rule` for the
  circuit reads `hot_water` or `hot_water_limit` for those 22 minutes, and neither from 3 minutes
  after hot water on. It reads `reopening` then, once the boiler's water is back and while the
  mixed water is still well short; where that never comes about, the runner says so and does not
  judge it. The mixed water comes to its target and stays near it, as in MV1, with no mixing alarm
  and no close for safety. At the end, or where it breaks off, hot water is stopped and control
  goes off. It cannot show hot water left in the pipes meeting the valve: in the simulator hot
  water does not warm the heating's own water.

The runner's base check also reads the mixing circuit: its curve, slope, shift, 45 °C and the
limiter, so an instance MV7 left with a fixed target runs nothing more; `base.py mixing` puts the
circuit back (below). On the stand-alone and entity instances it also refuses an entry without the
Floor circuit behind its mixing valve: its keys are compared only where stored, so an entry left
without it (S3 takes it off and puts it back) would pass unseen; `setup_instance.py` adds it
again. `scenario_roles` gives MV1 to MV8 both roles and MV9 the entity one, and the stand-alone
instance's topology check takes its own topology for them.
Their in-process tests (`tests/integration/test_j4_mixing.py`) make each role's plugin entry through
the plugin's real config flow with the setup script's own steps, on the role's simulator, and run
the scenarios there. Each scenario passes on the plugin on both drives, MV9 on B. Each fails where
the plugin goes wrong: the floor alone given the radiators' curve (MV2), a claim that ends after a
minute, or on B a rise by the ramp or a valve not closed in its step (MV3), a valve
never closed for heat or opened with the water too warm (MV4), a lost sensor taken for its last reading
(MV5), a found target put back above the maximum, or a valve left open (MV6), a valve opened in hot
water, or one that knows no limit then (MV9). On the entity
instance the living room belongs to the floor's circuit, so U1 and U2 mark as underfloor only the
rooms the first circuit feeds there, the bedroom and the bath. The same tests run U1, U2, N1 and
S1 on these two instances and see them pass beside the floor.

The water by the circuits that call (W32) has scenarios of its own. Each fits the circuits it needs
in the simulator (`boiler_sim.set_circuits`), starts the plugin on a changed copy of the instance's
own options (`j4_faults.restart_with_stores`), and puts both back at its end, also where it failed.
They need this commit's simulator, with its configuration; an older one makes them NOT RUN, with
the reason. The minutes are estimates.

`devenv/j4/water.py`, on the gateway instance:

- WC1 (15 min): the update from 0.2.8 with one circuit. Control runs on by itself at the main curve
  and no repair is new.
- WC2 (20 min): the update from 0.2.8 with two circuits. Control stands and writes nothing until
  the repair has an answer for both; a fixed water of 500 °C is refused.
- WC3 (90 min): one circuit at a fixed 30 °C, one on the main curve. The warmer of those that call
  wins, and the setpoint rises at once to 2 °C below it. The hold lasts 15 minutes, and with nobody
  calling the water waits at the curve.
- WC4 (25 min): highest waters of 60 and 45 °C at −15 °C outdoors. The boiler's water never passes
  45 °C.
- WC5 (40 min): a floor room on the radiators' circuit with a water of its own.
- WC6 (25 min): a circuit behind a fixed thermostatic valve. The boiler's water is that circuit's
  need plus the excess. No entity shows the water after the valve, so it is not checked here.
- WC7 (45 min): "Floor curve ramp" filled in with 3 °C a minute, "Setpoint ramp" left at 1. WC3's
  circuits: every room calls, then all but the bedroom stop. The water stays at the curve for the
  hold's 15 minutes. Then the setpoints written fall to the bedroom's 30 °C at about 3 °C a minute,
  neither at 1 nor at once, and never below 30 °C.

`devenv/j4/second.py`, on the entity instance, for the circuit the boiler or its module mixes:

- WD1 (75 min): over ESPHome, both circuits, then the floor alone, then the radiators alone. The
  water is written before the switch, each circuit goes off after its hold, and control off gives
  both back.
- WD2 (30 min): over ESPHome, the circuit keeps an old value. It alone is given back, and control
  switched off and on takes it again.
- WD3 (25 min): the boiler says it has no second circuit, then that it has; then it never runs it.
- WD4 (75 min): EMS-ESP's module, as WD1. With the floor alone the boiler makes the floor's water
  plus 5 °C.
- WD5 (45 min): the module keeps an old value. Its circuit is given back, and the boiler's water
  stays at or below the floor's highest.
- WD6 (30 min): over ESPHome, the circuit's entities out of reach. It is told, the first circuit
  heats on, and the circuit is taken again by itself once they are back.

`devenv/j4/lowest_water.py`:

- WE1 (45 min, the entity instance): a boiler that goes no lower than 45 °C. One probe, then control
  goes on; a move of 1.5 °C is accepted, one of 4.5 °C probed again.
- WE2 (35 min, the entity instance): another controller holds 50 °C. One probe, then control is
  given back.
- WE3 (55 min, the stand-alone instance): the setpoint reads 0 for a moment while heating on/off
  stays. Three times within an hour change nothing, the fourth takes the day's one rewrite, and the
  next gives control back. A gateway that loses heating on/off too is judged by the older rule, at
  its third loss within an hour (D5).

Their in-process tests are `tests/integration/test_j4_water.py`, `test_j4_second.py` and
`test_j4_lowest_water.py`.

The hold of VT's "off" (I26; `devenv/j4/options.py`, `run.py`, `vt_boiler.py`). The plugin holds
VT's "off" only while the flame burns without hot water. It works the hold's length out from the
installation's own data. Control state shows the hold in force (`vt_off_hold_s`) and where it
comes from (`vt_off_hold_source`: `default`, `learned`, `minimum` or `none`). The runner reads it
before each wait that follows VT's "off": R1, R13, R18, N9, N10, E5, E7, L1, V3, V6, R19, V7, V8, V9,
V10 and V11. Where Control state shows no hold, or no number of 0 or more, the runner takes the
default, 120 s. A hold of 0 s is valid: VT's "off" then applies at once. A fresh instance shows
120 s until the plugin has enough samples.

- E5, V6 and R19 wait for the burner to burn before VT's "off" or "Stopped": a hold only lets a
  burn that is running go on.
- E5 wants heating off after "Stopped" within 45 s, or within the hold in force less 5 s where
  that is shorter. Where the hold leaves less than 15 s, E5 cannot tell "Stopped" from the hold
  and says so. E5 fails a run where the flame went out before the gateway's CH enable: then any
  hold would have ended too, and the run proves nothing.
- V6 and R19 wait for VT's fresh delays (VT 12.1 and later cancel their wait where the rooms stop
  calling and announce a new one when they call again): VT's "on" is awaited up to 720 s after
  VT's threshold is put back. A fresh delay announced 30 s or more after the end of the one
  before is not judged: the plugin's hold may have ended by its own rule. That
  happens only while nothing has failed; otherwise it is a note and the scenario fails.
- V6 and R19 say at how many looks the reason `activation_delay_held` was shown, and from when to
  when after VT's "off"; where it was shown at none, they say the reasons seen instead.
- V6 and R19 accept a flame that goes out during the hold: heating must then stop within 30 s.
  The burner must have gone out by itself, its flow at least 4 K over the setpoint it works to
  (the simulator stops the burner on its own only when it is too hot). Otherwise heating ended
  while heat still flowed, and the scenario fails. It also fails where the burner never burned
  on after VT's "off". With a hold of 0 s, they want heating off at VT's "off" and nothing held
  through VT's wait.
- L1 also fails on a burner start that only the hold could cause: the flame lit between two
  looks, VT's helper and hot water off and unchanged, and the plugin's heating still on.

VT's own activation delay of 120 s, set in VT's central configuration with the plugin not heating,
is run by V3 (gateway) and R18 (relay instance) through one shared function. The same steps and
checks hold on both. R18 adds two. First, no "on" to the relay comes at or before the last look
that saw VT's helper off; R18 also fails where VT's helper was never seen off. Second, an "on"
comes after that look (looked for up to 30 s after heating shows). R18 judges the "on" commands
from the moment the rooms call, not only from when VT's delay is first shown. R6 is not run and
points to R18.

V8 (gateway) starts hot water while VT's "off" is held (I26.1; J4 on `qas` bdc1a78 found that end
of the hold never shown): the rooms call, the plugin heats with the burner burning, VT's threshold
goes above any count, and 10 s into the hold, still heating, a hot-water run of 3 minutes starts
(`boiler_sim.start_dhw`). Heating must be off within 30 s of the run's start, with an "off" to the
boiler, sooner than the hold in force would have let go. Where the hold in force is shorter than
55 s (a learned 30 s, or none) V8 is not run: its end by hot water cannot be told from its own.
At its look 10 s into the hold, Control state's reasons must also hold `vt_off_held` and not
`demand` (W46).

V9 (gateway) puts the burner out by itself while VT's "off" is held (I26.1; neither V6 nor R19
ever saw it, their burners burned through the hold): as in V8 up to 10 s into the hold, then the
boiler's setpoint is clipped to 20 °C behind the gateway (`boiler_sim.clip_setpoint`, `at:
boiler`), which still shows control's. The boiler's water is then too hot and its burner stops,
its heating still enabled: the burner's own stop, not hot water, not a fault. The flame must read
off within 30 s, and heating must be off within 30 s of that, with an "off" to the boiler, sooner
than the hold in force would have let go. Where the hold in force is shorter than 85 s V9 is not
run. It lifts the clip, puts VT's threshold back and switches control off. As in V8, at its look
10 s into the hold the reasons must hold `vt_off_held` and not `demand` (W46).

V10 (gateway) checks VT 12.1.0's activation delay: VT cancels a delay once its central boiler no
longer calls, and begins a fresh one when it calls again (VT's pull request #2332). VT's delay is
set to 120 s and its threshold goes above any count while the rooms call, the plugin not heating.
The threshold is put back: VT's delay begins, Control state shows `activation_delay` and VT's
helper is off. 30 s into the delay the threshold goes up again, and 30 s later it is put back. Until
30 s past the first delay's end, VT's helper must stay off and the plugin must not heat; VT's
helper must then come on no sooner than 120 s after the call came back (5 s allowed for the
runner's own calls), and the boiler heat. Up to VT 12.0.0 the first delay ran on, so V10 fails
there. It puts VT's threshold back, sets the delay to 0 and switches control off. Its tests on the
small stand-in instance (`tests/integration/test_j4_hold.py`) pass on VT 12.1's behaviour and
fail on 12.0.0's and on a plugin that heats while VT waits.

V11 (gateway) checks what "Boiler now" and the Overview's status read in three states (W46; J4 on
`qas` 4d5c1657 saw "VT's central boiler asks for heat" stand beside **burning · no room calls**).
The rooms call, the plugin heats on VT's call and the burner burns. V11 reads the hold in force
and is not run where it is under 20 s: a hold on its way to none (it moves at most 30 s a day, so it
can pass, say, 15 s), or none (0 s). The learned minimum is 30 s. Then
every room is satisfied, and V11 looks every 5 s until Control state has been `idle` for 15 s, or
the hold, 420 s (VT's cycle ending its pulses) and 15 s have passed. Each look reads VT's helper,
Control state, its `reasons`, `unknown_zones` and `call_reason`, the Heat call, and **Calling for
heat** with its `calling_zones` and `calling_circuits`: the readings the drawing and the status
use. The three states must show:
- The first look, VT calling: VT's helper on, `heating`, the reason `demand` and not
  `vt_off_held`, the Heat call on, **Calling for heat** above 0.
- At least one look of the hold with heat flowing: VT's helper off, `heating`, the reason
  `vt_off_held` and neither `demand` nor `activation_delay_held`, the Heat call on, **Calling for
  heat** 0, the two lists and `unknown_zones` empty. Any look of the hold with `demand`, or
  without `vt_off_held`, fails.
- The last look, nothing calling: VT's helper off, `idle`, the reason `no_demand` and neither
  `vt_off_held` nor `demand`, the Heat call off with the call's reason `no_demand`, **Calling for
  heat** 0, the lists empty.

A look within 15 s of VT's helper changing, as the runner's own looks saw it, is not judged: the
control step that follows the change may not have run yet. The runner's clock is used, not Home
Assistant's, as the two may differ. A reading missing, `unavailable`, `unknown` or of the wrong
kind fails. V11 is not run (a result of its own, not a pass) where VT's helper was never off, or
where heat stopped flowing before a look could judge the hold (I26.1 ends the hold then). It
switches control off and puts the rooms back as they were.

V7 (gateway) brings about VT's call of a few seconds that ends before the burner lights. VT's
threshold goes above any count while the rooms call, so VT does not call and the plugin is idle.
The simulator's restart lockout is set to 15 minutes (`boiler_sim.set_lockout`). A hot-water run of 30 s, shorter than the boiler's 60-s switch-over,
starts the lockout without a flame. VT's threshold goes back for a call of about 5 s: the plugin
heats and the gateway's CH enable reads on, but the burner cannot light. Then VT's "off", and the
lockout is lifted (0 s). The gateway's CH enable must read off within 20 s (less where the hold in
force is shorter), control must be idle with its CH command off, and no flame may light for the
hold in force and 30 s more. At its end V7 puts back the boiler's own lockout (3 minutes), switches
control off and puts VT's threshold back. The tests in `tests/integration/test_j4_hold.py` run V9,
V8, V7, V6 and E5 on a small stand-in instance. They pass on a plugin that follows I26 and fail on the rule
before it, where the hold kept heating on whatever the flame. They also show in the simulator
itself that the call ends before ignition, and that heating held on after it lights the burner.

Restoring control after a step aside (W32; `devenv/j4/run.py`, `paths.py`, `vt_boiler.py`). Each
can run again on the same day: all but D4, which does not need it, start from a fresh control
memory, and so does R4.

- D4 (gateway): the other controller stops; nothing returns by itself in 70 minutes; the
  repair's button restores control; the controller writes again and control steps aside again.
- D9 (gateway and stand-alone): the other controller holds 62 °C throughout. Control is restored
  by the button, then by off and on; each time it steps aside again within 8 minutes, with the
  repair back and no second rewrite. About 40 minutes.
- D10 (gateway and stand-alone): 62 °C held since before control is first switched on. The plugin
  says that the boiler ignores a command and does not step aside. About 25 minutes.
- R20 (relay): R4's step aside, then the button; the automation again, then the button again and
  the rooms' call. About 40 minutes.
- V12 (gateway): the button refused while VT's "on" command is on another entity, and taken once
  it is put back. About 20 minutes.

The boiler's own pause (W64; `devenv/j4/vt_boiler.py`):

- V13 (gateway): the setting **Count the boiler's own pauses** is turned on before the burn, as
  changing it reloads the plugin, which forgets what the pump's signal showed. The simulator's
  restart wait is set to 30 minutes with the pump standing in it (`boiler_sim.set_lockout`, its
  optional field `pump_stands`; the profile's option `pump_stands_in_wait` is off by default and no
  profile turns it on): after the burner's stop the pump runs on for 5 minutes and then stands. VT's
  threshold goes above any count: the burner goes out, the pump is seen running on, and
  `boiler_pauses` turns `counted`. Once the pump stands, the threshold goes back inside the wait:
  "Gives no heat" goes from `vt_not_calling` to `boiler_pause` with no "off" between. A short
  hot-water draw starts the wait anew: `hot_water`, off while the pump runs on, `boiler_pause` again
  about a minute after it stops, off once the burner lights. Heating stays commanded throughout,
  and the writes are the same. The same again with the setting off: never `boiler_pause`. It
  is not run (a result of its own, not a pass) where the pump never stood or no run-on was seen.
  Everything is put back at the end.

### The limit of open valves (W61, part one)

The limit of open valves, the lock, the sensor "Heating held" and Smart Boiler as Versatile
Thermostat's decider are tested in process, in the same three layers as the rest, and not yet on
the test Home Assistant. The bench lacks two things the scenarios need, and one thing cannot be
stood in for.

**The tests in process.**

- In `tests/core/`, with no Home Assistant: the guard and its texts (`test_valve_guard.py`,
  `test_valve_guard_shown.py`), the lock's alarm and the two warnings (`test_valve_watch.py`), the
  controller at each row of the order "who wins" on both paths (`test_controller_valve_guard.py`,
  `…_rooms.py`, `…_safe.py`, `test_loop_valve_guard.py`, and `test_boiler_call.py`,
  `test_controller_cutoff.py` and others brought along), and what the history, the starts, the
  breaks, the days and the building values make of a hold (`test_history_held.py`,
  `test_starts_hold.py`, `test_analyses_held.py`, `…_days.py`, `…_fixes.py`,
  `test_journal_valves.py`). Their shared set-up is `tests/core/valve_guard_support.py`.
- In `tests/integration/`, in Home Assistant's test process: the rooms' openings read from VT's
  data (`test_room_openings.py`); what control writes and shows with the limit on — the sensor, the
  alarm, the repairs and their button, the event, a restart, VT's reload, a settings save, both
  boiler paths (`test_valve_guard.py` and the `test_valve_guard_*.py` files: told, settings, stored
  values, history and its copy, journal, assistants' tools, diagnostics); the forms and the circuit's
  own way (`test_valve_guard_settings.py`, `test_own_way_form.py`); and the decider
  (`test_boiler_decider.py`, `test_vt_asks_decider.py`, `test_vendor_asks_decider.py`). The houses
  are built by `tests/integration/guard_support.py` and `valve_guard_house.py`.
- The least pause after heating (W4) has its own tests in the same two places, from the plan's
  list: a second before and after its end; after a stop by VT, by the limit and by a fault; a
  stored moment missing, not a number, in the future and a year old; its last moments with VT's
  delay 0, 120, 600 seconds and not known; no kind of run heating in a pause, with VT's side
  answering, refusing, raising, never asking and beside Zone Boiler Demand; a tank ticked and not;
  hot water untouched; and a day with everything off, which writes exactly what it wrote before.
  Their shared set-up is the limit's, with VT's delay of the stand-in below.
- The low-flow alarm and the choice "alarm only" or "hold heating and alarm": the alarm's times — 3
  minutes of burning, 5 from the flame going out, 8 at most — and what keeps it from coming
  (`tests/core/test_alarms.py`, `tests/integration/test_low_flow_water_path.py`); the hold after 3
  minutes with everything shut (`tests/core/test_valve_guard.py`); the choice in the form with its
  notes (`test_valve_guard_settings.py`).
- The rooms too small to heat alone (W66): the cap, the marks near freezing, and what is written and
  told while such a room waits, in process only. VT 13.0.2 asks no decider, so no scenario of the test
  Home Assistant can bring it about; VG1 is to get a second part with its room marked.
- Beside them: the settings' numbers and texts (`tests/test_valve_guard_config.py`,
  `test_own_way_config.py`, `test_valve_guard_texts*.py`, and the tests of defaults, of fixed values,
  of translations and of the VT boundary brought along), and the page's own tests
  (`frontend/src/open-valves*.test.ts`).

**The stand-in for VT's side of the decider.** VT 13.0.2, the pinned one, asks no decider, and
`vtherm_api` 0.15.0 only carries the registration. So the decider's tests play VT on the package's
own `VThermAPI`: `Core` (`test_boiler_decider.py`) is a central boiler that asks the decider with
what its own thresholds say, after the request returns or inside the call, can be "not configured"
or not there, and obeys a "no"; `ObeyingVt` (`valve_guard_house.py`) adds VT 14's activation delay,
announced and begun anew after each "no", and its helper turning off at once and on only after the
delay. `test_vt_asks_decider.py` shows that the real VT 13.0.2 refuses the question as "not
supported", so on it the limit is not offered; on the early warning's newest VT it only checks that
the question is answered. The stand-in is built from the plan and the package's contract, not from
VT 14's code.

**What only the real VT 14 will show.** That VT 14 asks the decider when the plan says it does,
waits its delay anew after a "no", obeys it also in "Stopped", and what its Auto-TPI then learns.
VT 14 obeys a `True` even in "Stopped", which is why the plugin never gives one.
The stand-in agrees with the plan; it cannot show that the plan is right. The pins
(`VT_TESTED`, CI, `vendor/`) move to VT 14 only once it is a regular release, has been checked and
the owner says yes.

**The scenarios for the test Home Assistant, not built.** VG1 to VG6 and LT1 (the least pause on
both paths, with VT's threshold moved as in V7 and VT told one delay early) wait for VT 14 and for
two things the bench lacks: a VT that asks a decider (V14.1) and a way to make a relay unreadable
(V14.2). The bench's rooms are all relays that open at once, so J4 would show that the plugin
holds, stops and lets go, not what the limit is good for. Rooms under a VT thermostat that
regulates a valve in percent — a simulated head with an opening and a closing number, whose
values follow what is written and that can be made unavailable or deaf — are not built either
(the plan's W9.6); the scenarios with valves in percent wait for them. What J4 would bring about
and what it would not is written in [the plan](../development/plans/plan-w61-enough-flow.md), "J4".

### The last valves kept open until the pump stops (W9)

Holding a room's valve open for the boiler's pump is tested in process only, not yet on the test
Home Assistant.

- **The rule** (`tests/core/test_valve_hold.py`, no Home Assistant): when a hold may begin, each thing
  that ends it and their order, the pump's run-on, closing and closing again, the stored notes. With
  wrong, missing and mixed-up input, a closing is not put off and a hold ends.
- **VT's own side** (`tests/integration/test_vendor_valve_hook.py`, its set-up `valve_hook_bed.py`):
  VT's own code is run, not a stand-in. A thermostat with direct valve control asks a manager before
  it writes its valve, and the tests pin what it does with the answer. The tests of that question run on the
  pinned VT 13.0.2 too. Those that need what only VT 14 has are skipped there, and were run on
  14.0.0-beta1.
- **The writing of the valve** (`tests/integration/test_valve_writer.py`, its house
  `valve_writer_house.py`, and `tests/test_valve_writer_link.py`): the note stored before a hold begins,
  the closing and its repeats, VT opening while the plugin writes, a valve without radio, a crash, an
  unload, a removal, and short random runs in which no valve is forgotten open and none VT opened is
  shut. `test_valve_writer_vt.py` runs the writer under VT's own thermostat, where VT 14 is there.
- **Control's side** (`tests/core/test_controller_held_valves.py`, `test_held_valves_control.py`,
  `test_held_valves_shown.py`): no burn for held valves alone, a held valve counted for nothing in the
  limit, every command as before with the option off; the sensor, the alarm, its repairs and the
  journal.
- **The setting** (`test_valve_hold_settings.py`, `test_valve_hold_told.py`): where it is offered, its
  notes, a stored value that is wrong, and what the assistants' tools and the diagnostics say.
- **What is shown:** the answers the page reads (`tests/integration/test_zone_held_open.py`), and the
  page's drawing, widgets and journal (`frontend/src/held-valves*.test.ts`).
- **On the test Home Assistant:** no scenario is built. It needs VT 14 and rooms whose valve VT
  regulates in percent, and the bench's rooms are all relays (the plan's W9.6).

### The starts criterion on four instances

The criterion's four runs go side by side on instances 2 to 5, each deployed with
`scripts/deploy_test.sh --instance N --config starts`: `devenv/config/starts.yaml` is the house of
`tests/sim/test_control_loop.py`'s comparison — the large condensing boiler, three radiator zones,
no wall thermostat, so that without the plugin the boiler runs its own regulation (its own curve,
heating whenever a zone valve is open) — with a ±3 K daily swing around the mean in
`input_number.j4_outdoor_mean`. Instance 1 keeps `configuration.yaml` for the other scenarios.

| Instance | Port | Run |
|---|---|---|
| 1 | 8123 | the other scenarios, one after another |
| 2 | 8124 | under control, +8 °C ±3 K |
| 3 | 8125 | the boiler's own regulation (control off), +8 °C ±3 K |
| 4 | 8126 | under control, −5 °C ±3 K |
| 5 | 8127 | the boiler's own regulation (control off), −5 °C ±3 K |

On each: the three VT zones on TPI, heating at 20.5, 19.5 and 22 °C (the simulator's targets);
the plugin's curve giving the boiler's own water at the criterion's outdoor temperatures — the
boiler's curve is straight, 25 °C at +20 °C and 1 K more per degree below, the plugin's bends:
slope 1.07 and shift 1.7 K stay within 0.23 K of it over +8 °C and −5 °C ±3 K, where slope 1
and shift 5 K gave 2.3 K more at +8 °C and 1.4 K more at −5 °C (L37, `tests/test_j4_config.py`) —,
lowest 25 °C, highest 70 °C, every other option at its default — the comfort correction off; the mean
set on `input_number.j4_outdoor_mean`; control switched on on 2 and 4 only. After a day to settle,
the next 24 h are compared: burner starts per hour (`binary_sensor.boiler_sim_flame` off → on),
heating switchings, and each room's mean temperature (comfort parity: at most 0.3 K below the
boiler's own regulation's); the criterion is at most 1.10 times its starts per hour, or at most 6
starts an hour with a median burn of at least 10 min (K4, 2026-11-17). The runs are made with VT's
default 5-min cycle and with a 15-min one; every VT thermostat of an instance gets its cycle
through VT's own options: `HA_INSTANCE=N scripts/env.sh python devenv/j4/vt_cycle.py 15` (or `5`),
which reads each climate's published cycle back.

An instance that served the other scenarios meanwhile (`--config configuration`) goes back with
its deploy, then its options walked to the starts base — control off and its hand-back finished
first: `HA_INSTANCE=N scripts/env.sh python devenv/j4/base.py starts` (`--correction` for a run
comparing the comfort correction, K4: F8 — refused while the correction is not offered, I22); `base.py gateway` walks one to instance 1's base
(`devenv/j4/options.py`). On the stand-alone and the entity instances, `base.py mixing` puts the
floor's circuit back to its base — its form back to its curve, 45 °C and the limiter, then its
slope and shift saved as the page saves them (J4 on `qas` 284af33: a host stopped inside MV7 left
it fixed). The set-up script adds the floor's circuit whenever the entry has none, also when run
again after a failure (L53); a circuit it adds then also gets its slope and shift saved as the
page saves them, as a fresh set-up's are with the main curve (the testing session, 2026-12-12).

## 6. More instances (optional)

Up to eight Home Assistants can run in the same LXC, so long scenarios run side by side — the starts
criterion's four runs of 24 h (under control and under the boiler's own regulation, at +8 °C and at
−5 °C) in one day instead of four, with a fifth instance for the short scenarios meanwhile, or the
gateway path on one and the relay path on another. Instance N = 2 to 8 shares the image, has its own
directory, configuration, marker and container (`ha-test-N`), and listens on port 8122 + N (8124 to
8130). Each costs about 0.2–0.3 GB of memory (measured) and 1 GB of disk, plus its recorder's growth
over a day's run: eight fit in 8 GB, 4 cores and some 24 GB of disk.

1. On the Proxmox host, allow its port into the container: add `IN ACCEPT -p tcp -dport 8124`
   (8125 to 8130) to the container's rules (`/etc/pve/firewall/<CT ID>.fw`, or the container →
   Firewall). Out stays as it is.
2. In the LXC, as root: `mkdir -p /opt/ha-test-2 && touch
   /opt/ha-test-2/.vtherm-smart-boiler-test-ha && chown -R deploy:deploy /opt/ha-test-2`
   (`-3` to `-8` alike).
3. In `devenv/local.env`: `TEST_HA_DIR_N` and `TEST_HA_URL_N` with its port.
4. `scripts/deploy_test.sh --instance N` (first a dry run with `--dry-run --instance N`). After
   the script has changed, every instance is deployed again before J4 runs there (section 3).
   Then either open the URL, create the owner account and put a long-lived access token in
   `TEST_HA_TOKEN_N`; or — simpler, and what the test LXC does — give it the first instance's
   login: stop it (`docker compose stop homeassistant` in its directory), copy the four files
   with `docker cp ha-test:/config/.storage/<file> - | docker cp - ha-test-N:/config/.storage/`
   for `auth`, `auth_provider.homeassistant`, `onboarding` and `core.config`, and start it
   again. It then needs no owner account of its own, `TEST_HA_TOKEN` works there, and
   `TEST_HA_TOKEN_N` stays empty.
5. Set up the test installation there as in section 4. Claude repeats T-25 in it too
   (`docker exec ha-test-N …`).

