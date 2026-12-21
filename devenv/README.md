# Test Home Assistant

The test environment — the LXC, access, deploying, the test installation, what runs at J4 — is
documented in [`docs/en/testing/test-environment.md`](../docs/en/testing/test-environment.md).

## The MQTT broker for N11 (L48)

N11 (`devenv/j4/ems_esp_mqtt.py`) shows on a real Home Assistant what the plugin does with
EMS-ESP's boiler data over MQTT (#369, I19.4): a message counts as a report of a value only where
it holds that value. It runs on the entity instance (`--config entity`), with:

- a broker: the `mqtt` service in `compose.yaml` — Eclipse Mosquitto 2.0.20
  (`eclipse-mosquitto:2.0.20` from Docker Hub). It starts only with its profile, so a deploy
  neither pulls nor starts it. It publishes no port: only the instance's own Home Assistant
  reaches it, as `mqtt` on port 1883, in that instance's compose network. Anyone there may
  connect without a password, and it keeps nothing on disk;
- Home Assistant's MQTT entry on that broker, which `setup_instance.py mqtt` makes through MQTT's
  own form (broker `mqtt`, port 1883, no TLS);
- the MQTT sensor `sensor.ems_esp_return_temperature` (unique ID `j4_ems_esp_rettemp`) in
  `config/entity.yaml`: the return temperature from `ems-esp/boiler_data`, field `rettemp`.

The runner never connects to the broker: N11 sends its messages through Home Assistant's
`mqtt.publish` action. Without the MQTT entry or the sensor, N11 reads NOT RUN and says what is
missing.

What the test session does, once, on the entity instance (N is its number):

1. Deploy it: `scripts/deploy_test.sh --instance N --config entity`. The deploy sends the newest
   `qas` as GitHub holds it, never this checkout's files; the session then stands on that commit
   (`git fetch origin qas`), or the runner refuses to start.
2. On the test LXC, in that instance's directory (`TEST_HA_DIR_N`), start the broker:
   `docker compose --profile mqtt up -d mqtt`. The first time it pulls the image. Check
   `docker logs <container>-mqtt` (the container is the instance's name with `-mqtt`, for example
   `ha-test-7-mqtt`): it says `mosquitto version 2.0.20 running`. A later deploy leaves the broker
   running; the same command after one changes nothing.
3. Make Home Assistant's MQTT entry:
   `HA_INSTANCE=N scripts/env.sh python devenv/j4/setup_instance.py mqtt`. It prints
   `MQTT: the broker mqtt:1883`, or `everything was there`. Home Assistant tries the broker before
   it saves, so this fails while the broker is not running.
4. Check that `sensor.ems_esp_return_temperature` exists (it reads unknown until a message comes).
   If it does not, restart Home Assistant once.
5. Run N11: `HA_INSTANCE=N scripts/env.sh python devenv/j4/ems_esp_mqtt.py N11`. It takes about
   20 minutes: valid messages for 5 minutes, then messages without the value — empty, cut off,
   and without the return's field — every 10 s until the return reads stale in the plugin's
   "signal problems" (from 10 minutes on), then a valid one until it is fresh again. It sets the
   entry up as EMS-ESP for the run, and puts the return's sensor and the instance's base back at
   its end.

To take it away: `docker compose --profile mqtt rm -sf mqtt` in that directory, then delete the
MQTT entry in Home Assistant's settings. The other scenarios do not use either.
