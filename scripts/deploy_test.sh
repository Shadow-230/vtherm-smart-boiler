#!/usr/bin/env bash
# Deploy the plugin, vendored VT and SmartPI and the simulator to the test Home Assistant in the
# dedicated test LXC, then (re)start it (docs/en/development/plans/plan-0.2.md, J1).
#
# Usage: scripts/deploy_test.sh [--dry-run] [--instance 1-8] [--config NAME] [--own-vt]
#                               [--ha VERSION]
#
# Everything is packed here into one tar stream — links followed, so the host receives files,
# never links into vendor/ — and unpacked there over SSH: only tar and ssh are needed on either
# side. --dry-run packs the same stream and lists it; it reads no key, no devenv/local.env, and
# connects nowhere.
#
# Up to eight test instances can run side by side in the same LXC, so long scenarios run in
# parallel. --instance N picks one: 1, the default, is TEST_HA_DIR, container ha-test, port
# 8123; N = 2 to 8 is TEST_HA_DIR_N, container ha-test-N, port 8122 + N. Each has its own
# directory, marker, configuration and Home Assistant; the stream is the same.
#
# --config NAME sends devenv/config/NAME.yaml as the instance's configuration.yaml instead of
# devenv/config/configuration.yaml — for example starts.yaml, J4's starts criterion.
#
# Versions change only on the user's word (the user, 2026-11-17). --ha VERSION sets the Home
# Assistant image's tag; without it the instance keeps the one it runs (its .env, else the image
# its compose.yaml names; neither: the deploy stops). --own-vt sends neither VT nor SmartPI and
# leaves compose.vendored.yaml out, so the instance runs those installed in its own
# config/custom_components; without them there, the deploy stops before anything changes.
#
# Every deploy leaves a record of what it put there (docs/en/development/plans/plan-ci-stages.md,
# W37.7): the commit this checkout stands on, that commit's tree, and how many files in the
# deployed paths differ from it — the stream is packed from the working tree, so an uncommitted
# change goes out with it. The record is printed and kept beside the instance as deployed.txt;
# --dry-run prints it and keeps nothing. Where git gives no answer it says "unknown", never a
# commit.
#
# It connects only to TEST_HA_HOST from devenv/local.env, with the key and known hosts kept in
# devenv/ssh/ (both git-ignored), so nothing in the home directory changes. It never touches
# any other Home Assistant.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/devenv/local.env"
SSH_DIR="$ROOT/devenv/ssh"

DRY_RUN=false
INSTANCE=1
CONFIG=configuration
OWN_VT=false
HA_VERSION_ASKED=
usage() {
    echo "usage: scripts/deploy_test.sh [--dry-run] [--instance 1-8] [--config NAME] [--own-vt]" \
        "[--ha VERSION]" >&2
    exit 2
}
while [ "$#" -gt 0 ]; do
    case "$1" in
        --dry-run) DRY_RUN=true ;;
        --instance)
            case "${2:-}" in
                [1-8]) INSTANCE="$2" ;;
                *) usage ;;
            esac
            shift
            ;;
        --config)
            case "${2:-}" in
                "" | *[!a-z0-9_-]*) usage ;;
                *) CONFIG="$2" ;;
            esac
            shift
            ;;
        --own-vt) OWN_VT=true ;;
        --ha)
            case "${2:-}" in
                "" | -* | *[!A-Za-z0-9._-]*) usage ;;
                *) HA_VERSION_ASKED="$2" ;;
            esac
            shift
            ;;
        *) usage ;;
    esac
    shift
done
if [ ! -f "$ROOT/devenv/config/$CONFIG.yaml" ]; then
    echo "devenv/config/$CONFIG.yaml does not exist." >&2
    exit 1
fi
if [ "$INSTANCE" = 1 ]; then
    CONTAINER=ha-test
    DIR_VAR=TEST_HA_DIR
else
    CONTAINER="ha-test-$INSTANCE"
    DIR_VAR="TEST_HA_DIR_$INSTANCE"
fi
PORT=$((8122 + INSTANCE))

if [ "$OWN_VT" = false ]; then
    for needed in "$ROOT/vendor/custom_components/versatile_thermostat" \
                  "$ROOT/vendor/custom_components/vtherm_smartpi"; do
        if [ ! -d "$needed" ]; then
            echo "$needed is missing: vendor/ is not set up (or deploy with --own-vt)." >&2
            exit 1
        fi
    done
fi

# The directory on the host mirrors the stream: compose.yaml, config/configuration.yaml (the
# rest of config/ belongs to the running instance) and the integrations, which compose mounts
# read-only — among them the test-only stub "opentherm_gw" on the simulator, which overrides
# Home Assistant's own OpenTherm Gateway integration there, and only there (P-37). With
# --own-vt, VT and SmartPI are neither sent nor mounted: the instance's own run.
if [ "$OWN_VT" = true ]; then
    COMPONENTS=(vtherm_smart_boiler boiler_sim opentherm_gw j4_faults)
    VENDORED=()
    COMPOSE_FILES=compose.yaml
else
    COMPONENTS=(vtherm_smart_boiler versatile_thermostat vtherm_smartpi boiler_sim opentherm_gw j4_faults)
    VENDORED=(-C "$ROOT/vendor" custom_components/versatile_thermostat custom_components/vtherm_smartpi)
    COMPOSE_FILES=compose.yaml:compose.vendored.yaml
fi
pack() {
    tar -c -f - --dereference --exclude __pycache__ --exclude '*.pyc' \
        --transform "s,^config/$CONFIG\\.yaml\$,config/configuration.yaml," \
        -C "$ROOT/devenv" compose.yaml compose.vendored.yaml "config/$CONFIG.yaml" \
        -C "$ROOT" custom_components/vtherm_smart_boiler \
        "${VENDORED[@]}" \
        -C "$ROOT/sim" custom_components/boiler_sim custom_components/opentherm_gw \
        custom_components/j4_faults
}

# The record (W37.7). Git is asked about this root only: nothing from the calling environment
# says which repository, which objects or which settings (replaced objects are not followed),
# and a repository this folder merely sits in is not this checkout. An answer in any other form
# than a full hash of 40 digits, this repository's form, is no answer: "unknown" is recorded,
# and only these checked values ever reach the host's command. Reading it changes nothing here
# (no index refresh is written).
DEPLOYED_PATHS=(devenv/compose.yaml devenv/compose.vendored.yaml "devenv/config/$CONFIG.yaml"
    custom_components/vtherm_smart_boiler sim/custom_components/boiler_sim
    sim/custom_components/opentherm_gw sim/custom_components/j4_faults)
RECORD_COMMIT=unknown
RECORD_TREE=unknown
RECORD_CHANGES=unknown
RECORD_LIST=
HASH='^[0-9a-f]{40}$'
git_here() {
    env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE -u GIT_COMMON_DIR -u GIT_OBJECT_DIRECTORY \
        -u GIT_ALTERNATE_OBJECT_DIRECTORIES -u GIT_NAMESPACE -u GIT_CEILING_DIRECTORIES \
        -u GIT_CONFIG_PARAMETERS -u GIT_CONFIG_COUNT \
        GIT_OPTIONAL_LOCKS=0 GIT_NO_REPLACE_OBJECTS=1 git -C "$ROOT" "$@" 2>/dev/null
}
read_record() {
    local top commit tree list kept filtered=0
    top="$(git_here rev-parse --show-toplevel)" || return 0
    if [ "$top" != "$(cd "$ROOT" && pwd -P)" ]; then
        return 0
    fi
    commit="$(git_here rev-parse --verify --quiet 'HEAD^{commit}')" || return 0
    if [[ ! "$commit" =~ $HASH ]]; then
        return 0
    fi
    tree="$(git_here rev-parse --verify --quiet "$commit^{tree}")" || return 0
    if [[ ! "$tree" =~ $HASH ]]; then
        return 0
    fi
    RECORD_COMMIT="$commit"
    RECORD_TREE="$tree"
    # Every file there that is not as the commit has it: changed, staged, deleted, untracked, and
    # ignored ones too, as the stream takes them — each file of an ignored folder on its own
    # line — but for what the stream leaves out: what sits under a folder named __pycache__ (the
    # whole name: "not__pycache__" is taken) and what ends in .pyc. A renamed file stands as
    # two, the one gone and the one new, each under its own name; names are quoted by git's own
    # rule, whatever the user's settings say. Where the list cannot be filtered, the count is
    # not known.
    list="$(git_here -c core.quotePath=true status --porcelain --no-renames \
        --untracked-files=all --ignored=traditional -- "${DEPLOYED_PATHS[@]}")" || return 0
    kept="$(printf '%s\n' "$list" | LC_ALL=C grep -v -e '^$' -e '/__pycache__/' \
        -e '/__pycache__"\{0,1\}$' -e '\.pyc"\{0,1\}$')" || filtered=$?
    if [ "$filtered" -gt 1 ]; then
        return 0
    fi
    RECORD_LIST="$kept"
    if [ -z "$RECORD_LIST" ]; then
        RECORD_CHANGES=0
    else
        RECORD_CHANGES="$(printf '%s\n' "$RECORD_LIST" | grep -c '')"
    fi
}
say_record() {
    local changes="$RECORD_CHANGES"
    if [ "$changes" = 0 ]; then
        changes=none
    fi
    echo "Record: commit $RECORD_COMMIT, tree $RECORD_TREE," \
        "uncommitted changes in the deployed paths: $changes."
    if [ -n "$RECORD_LIST" ]; then
        {
            echo "Uncommitted changes in the deployed paths:"
            printf '%s\n' "$RECORD_LIST"
        } >&2
    fi
}
read_record

# The dry run reads nothing private (P-107): devenv/local.env is not even sourced.
if [ "$DRY_RUN" = true ]; then
    if [ "$INSTANCE" = 1 ]; then
        echo "Would deploy to the test HA named in devenv/local.env:"
    else
        echo "Would deploy to test instance $INSTANCE named in devenv/local.env (port $PORT):"
    fi
    if [ "$OWN_VT" = true ]; then
        echo "VT and SmartPI: the instance's own (--own-vt)."
    else
        echo "VT and SmartPI: as vendored."
    fi
    echo "Home Assistant: ${HA_VERSION_ASKED:-the version the instance runs}."
    say_record
    pack | tar -t -v -f -
    exit 0
fi

# Only devenv/local.env says where to go: nothing from the calling environment.
unset TEST_HA_HOST TEST_HA_SSH_USER TEST_HA_DIR TEST_HA_URL TEST_HA_TOKEN TZ
unset TEST_HA_DIR_2 TEST_HA_URL_2 TEST_HA_TOKEN_2 TEST_HA_DIR_3 TEST_HA_URL_3 TEST_HA_TOKEN_3
unset TEST_HA_DIR_4 TEST_HA_URL_4 TEST_HA_TOKEN_4 TEST_HA_DIR_5 TEST_HA_URL_5 TEST_HA_TOKEN_5
unset TEST_HA_DIR_6 TEST_HA_URL_6 TEST_HA_TOKEN_6 TEST_HA_DIR_7 TEST_HA_URL_7 TEST_HA_TOKEN_7
unset TEST_HA_DIR_8 TEST_HA_URL_8 TEST_HA_TOKEN_8
if [ -f "$ENV_FILE" ]; then
    # shellcheck disable=SC1090
    source "$ENV_FILE"
fi

if [ ! -f "$ENV_FILE" ]; then
    echo "devenv/local.env is missing: copy devenv/local.env.example and fill it in." >&2
    exit 1
fi
: "${TEST_HA_HOST:?TEST_HA_HOST is empty in devenv/local.env}"
: "${TEST_HA_SSH_USER:?TEST_HA_SSH_USER is empty in devenv/local.env}"
: "${TEST_HA_DIR:?TEST_HA_DIR is empty in devenv/local.env}"
CHOSEN="${!DIR_VAR:-}"
if [ -z "$CHOSEN" ]; then
    echo "$DIR_VAR is empty in devenv/local.env (test instance $INSTANCE)." >&2
    exit 1
fi
# Each instance has a directory of its own: never another's, which the deploy would overwrite.
for other in TEST_HA_DIR TEST_HA_DIR_2 TEST_HA_DIR_3 TEST_HA_DIR_4 TEST_HA_DIR_5 TEST_HA_DIR_6 \
    TEST_HA_DIR_7 TEST_HA_DIR_8; do
    if [ "$other" != "$DIR_VAR" ] && [ -n "${!other:-}" ] && [ "${!other%/}" = "${CHOSEN%/}" ]; then
        echo "$DIR_VAR must not be $other: each instance has its own directory." >&2
        exit 1
    fi
done
TEST_HA_DIR="$CHOSEN"
# The deploy replaces directories under TEST_HA_DIR: never a top-level directory or a relative
# one, and nothing that only looks deeper — no "." or ".." component, no "//", no trailing slash
# (PB-87: "/opt/.." is "/"), and only plain path characters.
case "$TEST_HA_DIR" in
    /*/*) ;;
    *)
        echo "TEST_HA_DIR must be an absolute path below a top-level directory." >&2
        exit 1
        ;;
esac
case "$TEST_HA_DIR/" in
    *//* | */./* | */../* | *[!A-Za-z0-9._/-]*)
        echo "TEST_HA_DIR must be a plain absolute path: no '.' or '..' component, no '//'," \
            "no trailing slash, only letters, digits, '.', '_', '-' and '/'." >&2
        exit 1
        ;;
esac
case "$TEST_HA_DIR${TZ:-}" in
    *"'"*)
        echo "TEST_HA_DIR and TZ must not contain a quote." >&2
        exit 1
        ;;
esac
KEY="$SSH_DIR/id_ed25519"
if [ ! -f "$KEY" ]; then
    echo "devenv/ssh/id_ed25519 is missing (see docs/en/testing/test-environment.md)." >&2
    exit 1
fi

# No ssh configuration but these options: ~/.ssh/config and /etc/ssh/ssh_config could change
# where and how it connects (a Host alias, ProxyJump, another identity, a shared connection).
SSH=(ssh -F /dev/null -i "$KEY" -o IdentitiesOnly=yes -o BatchMode=yes
     -o ControlMaster=no -o ControlPath=none
     -o "UserKnownHostsFile=$SSH_DIR/known_hosts" -o GlobalKnownHostsFile=/dev/null
     -o StrictHostKeyChecking=accept-new "$TEST_HA_SSH_USER@$TEST_HA_HOST")

# Nothing is replaced and Home Assistant is not restarted unless the host shows it is the test
# LXC: the user creates the marker file in TEST_HA_DIR there at J2 (PB-87; docs/en/testing/test-environment.md). A
# missing directory is not created. Then everything is unpacked into a fresh directory first;
# each integration replaces its old copy whole, so nothing removed here stays behind there.
# The earlier record (deployed.txt) goes as the first file is replaced and the new one is written
# once all are in place: a deploy that breaks off in between leaves none, never one that names
# what is no longer there. Each step of the unpacking stands on its own line, so that a failure
# of any stops the command there (in a chain with "&&" only the last one's would): nothing is
# then replaced from a directory left by an earlier deploy, and the earlier record stays.
MARKER=.vtherm-smart-boiler-test-ha
RECORD_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null)" || RECORD_AT=unknown
if [[ ! "$RECORD_AT" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]]; then
    RECORD_AT=unknown
fi
pack | "${SSH[@]}" "set -eu
cd '$TEST_HA_DIR'
if [ ! -f '$MARKER' ]; then
    echo 'No $MARKER in $TEST_HA_DIR on this host: not the test LXC, nothing changed.' >&2
    exit 3
fi
version='$HA_VERSION_ASKED'
if [ -z \"\$version\" ] && [ -f .env ]; then
    version=\$(sed -n 's/^HA_VERSION=//p' .env | head -n 1)
fi
if [ -z \"\$version\" ] && [ -f compose.yaml ]; then
    version=\$(sed -n 's,^ *image: ghcr.io/home-assistant/home-assistant:\\([A-Za-z0-9._-]*\\).*,\\1,p' compose.yaml | head -n 1)
fi
case \"\$version\" in
    '' | *[!A-Za-z0-9._-]*)
        echo 'The Home Assistant version this instance runs is not known: deploy with --ha VERSION. Nothing changed.' >&2
        exit 4
        ;;
esac
if [ '$OWN_VT' = true ]; then
    for own in versatile_thermostat vtherm_smartpi; do
        if [ ! -f \"config/custom_components/\$own/manifest.json\" ]; then
            echo \"No \$own of its own in this instance (config/custom_components): install it there or deploy without --own-vt. Nothing changed.\" >&2
            exit 5
        fi
    done
fi
rm -rf .incoming
mkdir .incoming
tar -x -f - -C .incoming
rm -f deployed.txt
mkdir -p config custom_components
mv .incoming/compose.yaml compose.yaml
mv .incoming/compose.vendored.yaml compose.vendored.yaml
mv .incoming/config/configuration.yaml config/configuration.yaml
for component in ${COMPONENTS[*]}; do
    rm -rf \"custom_components/\$component\"
    mv \".incoming/custom_components/\$component\" \"custom_components/\$component\"
done
rm -rf .incoming
printf 'HA_CONTAINER=%s\nHA_PORT=%s\nTZ=%s\nHA_VERSION=%s\nCOMPOSE_FILE=%s\n' '$CONTAINER' '$PORT' '${TZ:-UTC}' \"\$version\" '$COMPOSE_FILES' > .env
printf 'DEPLOYED_AT=%s\nCOMMIT=%s\nTREE=%s\nCHANGES=%s\n' '$RECORD_AT' '$RECORD_COMMIT' '$RECORD_TREE' '$RECORD_CHANGES' > deployed.txt
docker compose up -d
docker compose restart homeassistant"
echo "Deployed to $TEST_HA_HOST (container $CONTAINER, port $PORT); Home Assistant is restarting."
if [ "$OWN_VT" = true ]; then
    echo "VT and SmartPI: the instance's own."
fi
say_record
