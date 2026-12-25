#!/usr/bin/env bash
# Deploy the plugin and the simulator as GitHub's qas holds them, with the vendored VT and
# SmartPI, to the test Home Assistant in the dedicated test LXC, then (re)start it
# (docs/en/development/plans/plan-0.2.md, J1; plan-w39-deploy-from-github.md, W39).
#
# Usage: scripts/deploy_test.sh [--dry-run] [--instance 1-8] [--config NAME] [--own-vt]
#                               [--ha VERSION] [--owner-declined NAME=TAG]
#                               [--owner-branch NAME [--commit HASH]]
#
# The test Home Assistant gets its code from GitHub, never from a local copy (the owner,
# 2026-12-20). So no file of this checkout's plugin, simulator or devenv/ is sent: each deploy
# takes a fresh copy of the newest qas from GitHub into .tmp/, sends that commit's files, and
# removes the copy when it ends. This script itself must be that commit's too, byte for byte: a
# checkout whose script differs stands on that commit first.
#
# --owner-branch NAME takes another branch of the same repository on GitHub instead of qas, only on
# the owner's word for that branch (the owner, 2026-12-25): a change is then tested before it is
# merged. --commit HASH, with it, takes an earlier commit of that branch instead of its newest one,
# by its full hash — a branch that moved on during a test can be deployed again as it was; a commit
# that is not in the branch's history on GitHub is refused. Without them qas's newest is sent, and
# a change that is not merged into qas cannot reach the test Home Assistant. Wherever "qas" stands
# below, the branch named stands for it.
#
# VT and SmartPI are the one exception: they are not this project's code and come from vendor/,
# as before. Before each deploy two things are checked (the owner's condition, 2026-12-20):
#   - they are the releases the tests use: each vendor/custom_components/ link must point to the
#     folder the tests' pin names (.github/actions/test-env/action.yml, as qas has it) — the
#     folder, not each file in it;
#   - the newest release of each, as GitHub gives it now. Where one is newer than the tests' pin,
#     the deploy stops and names both: the owner decides — the pins are updated first, or this
#     deploy goes on with --owner-declined NAME=TAG (NAME: versatile_thermostat or
#     vtherm_smartpi; TAG: that newest release). The word holds for that one release: a later
#     one stops the deploy again.
#
# Everything is packed here into one tar stream — links followed, so the host receives files,
# never links into vendor/ — and unpacked there over SSH. --dry-run does all of the above
# (it needs the network for GitHub), prints the record and lists the stream; it reads no key,
# no devenv/local.env, and connects to no host but GitHub.
#
# Up to eight test instances can run side by side in the same LXC, so long scenarios run in
# parallel. --instance N picks one: 1, the default, is TEST_HA_DIR, container ha-test, port
# 8123; N = 2 to 8 is TEST_HA_DIR_N, container ha-test-N, port 8122 + N. Each has its own
# directory, marker, configuration and Home Assistant; the stream is the same.
#
# --config NAME sends qas's devenv/config/NAME.yaml as the instance's configuration.yaml instead
# of devenv/config/configuration.yaml — for example starts.yaml, J4's starts criterion.
#
# Versions change only on the user's word (the user, 2026-11-17). --ha VERSION sets the Home
# Assistant image's tag; without it the instance keeps the one it runs (its .env, else the image
# its compose.yaml names; neither: the deploy stops). --own-vt sends neither VT nor SmartPI and
# leaves compose.vendored.yaml out, so the instance runs those installed in its own
# config/custom_components; without them there, the deploy stops before anything changes. With
# --own-vt neither of the two checks above is made, and the record says "own".
#
# Every deploy leaves a record of what it put there: where the files came from (SOURCE=github,
# BRANCH), the commit and its tree, the VT and SmartPI releases sent and the newest ones seen. It is
# printed and kept beside the instance as deployed.txt; --dry-run prints it and keeps nothing.
# J4's runner reads it and runs only where it names a commit from GitHub (devenv/j4/lib.py).
#
# It ends with 2 for a wrong argument, 1 where something is missing here (before any network),
# 6 where GitHub's copy or one of the checks stops it — the host is then not contacted and
# nothing is replaced —, and 3 to 5 where the host itself refuses.
#
# It connects only to GitHub and to TEST_HA_HOST from devenv/local.env, with the key and known
# hosts kept in devenv/ssh/ (both git-ignored), so nothing in the home directory changes. It
# never touches any other Home Assistant.
set -euo pipefail

REPOSITORY='https://github.com/Shadow-230/vtherm-smart-boiler'
BRANCH='qas'
GIT_PROTOCOLS='https'
UPSTREAM_GIT='https://github.com'
UPSTREAM_API='https://api.github.com'
readonly REPOSITORY GIT_PROTOCOLS UPSTREAM_GIT UPSTREAM_API

# Two variables of the caller would change what is packed or where this script looks: tar puts
# TAR_OPTIONS before its own options (a list of further files, a renaming), and cd follows
# CDPATH.
unset TAR_OPTIONS CDPATH

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
readonly ROOT SELF
ENV_FILE="$ROOT/devenv/local.env"
SSH_DIR="$ROOT/devenv/ssh"

# The forms every value read from outside must have before it is used. The check is made in the
# C locale: elsewhere a range such as a-f may take capitals too.
HASH='^[0-9a-f]{40}$'
VERSION='^[0-9][0-9A-Za-z.+-]*$'
TAG='^v?[0-9][0-9A-Za-z.+-]*$'
# A branch's name in plain characters, each part beginning with a letter or a digit: no option, no
# "..", no "//", nothing the shell or git reads as more than a name.
BRANCH_NAME='^[0-9A-Za-z][0-9A-Za-z_-]*([./][0-9A-Za-z][0-9A-Za-z_-]*)*$'
matches() {
    local LC_ALL=C
    [[ "$1" =~ $2 ]]
}

DRY_RUN=false
INSTANCE=1
CONFIG=configuration
OWN_VT=false
HA_VERSION_ASKED=
DECLINED_VT=
DECLINED_SMARTPI=
OWNER_BRANCH=
COMMIT_ASKED=
usage() {
    echo "usage: scripts/deploy_test.sh [--dry-run] [--instance 1-8] [--config NAME] [--own-vt]" \
        "[--ha VERSION] [--owner-declined NAME=TAG] [--owner-branch NAME [--commit HASH]]" >&2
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
        --owner-declined)
            # The owner's word for one release of one component, at most once for each.
            case "${2:-}" in
                *=*) ;;
                *) usage ;;
            esac
            if ! matches "${2#*=}" "$TAG"; then
                usage
            fi
            case "${2%%=*}" in
                versatile_thermostat)
                    if [ -n "$DECLINED_VT" ]; then
                        usage
                    fi
                    DECLINED_VT="${2#*=}"
                    ;;
                vtherm_smartpi)
                    if [ -n "$DECLINED_SMARTPI" ]; then
                        usage
                    fi
                    DECLINED_SMARTPI="${2#*=}"
                    ;;
                *) usage ;;
            esac
            shift
            ;;
        --owner-branch)
            # The owner's word for one branch, once.
            if [ -n "$OWNER_BRANCH" ] || ! matches "${2:-}" "$BRANCH_NAME"; then
                usage
            fi
            OWNER_BRANCH="$2"
            shift
            ;;
        --commit)
            if [ -n "$COMMIT_ASKED" ] || ! matches "${2:-}" "$HASH"; then
                usage
            fi
            COMMIT_ASKED="$2"
            shift
            ;;
        *) usage ;;
    esac
    shift
done
if [ -n "$COMMIT_ASKED" ] && [ -z "$OWNER_BRANCH" ]; then
    usage
fi
if [ -n "$OWNER_BRANCH" ]; then
    BRANCH="$OWNER_BRANCH"
fi
readonly BRANCH COMMIT_ASKED
if [ "$OWN_VT" = true ] && [ -n "$DECLINED_VT$DECLINED_SMARTPI" ]; then
    usage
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
    if ! command -v python3 > /dev/null 2>&1; then
        echo "python3 is missing: it reads GitHub's answer on the newest VT and SmartPI." >&2
        exit 1
    fi
fi

# A real deploy checks where it goes before it asks GitHub for anything. The dry run reads
# nothing private (P-107): devenv/local.env is not even sourced.
if [ "$DRY_RUN" = false ]; then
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
    for other in TEST_HA_DIR TEST_HA_DIR_2 TEST_HA_DIR_3 TEST_HA_DIR_4 TEST_HA_DIR_5 \
        TEST_HA_DIR_6 TEST_HA_DIR_7 TEST_HA_DIR_8; do
        if [ "$other" != "$DIR_VAR" ] && [ -n "${!other:-}" ] \
            && [ "${!other%/}" = "${CHOSEN%/}" ]; then
            echo "$DIR_VAR must not be $other: each instance has its own directory." >&2
            exit 1
        fi
    done
    TEST_HA_DIR="$CHOSEN"
    # The deploy replaces directories under TEST_HA_DIR: never a top-level directory or a
    # relative one, and nothing that only looks deeper — no "." or ".." component, no "//", no
    # trailing slash (PB-87: "/opt/.." is "/"), and only plain path characters.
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

    # No ssh configuration but these options: ~/.ssh/config and /etc/ssh/ssh_config could
    # change where and how it connects (a Host alias, ProxyJump, another identity, a shared
    # connection).
    SSH=(ssh -F /dev/null -i "$KEY" -o IdentitiesOnly=yes -o BatchMode=yes
         -o ControlMaster=no -o ControlPath=none
         -o "UserKnownHostsFile=$SSH_DIR/known_hosts" -o GlobalKnownHostsFile=/dev/null
         -o StrictHostKeyChecking=accept-new "$TEST_HA_SSH_USER@$TEST_HA_HOST")
fi

# --- From here to the stream: GitHub's qas and the checks (W39). A stop is one line and exit 6;
# --- the host is not contacted and nothing there is replaced.
refuse() {
    echo "Refused: $* Nothing was sent to the test host." >&2
    exit 6
}
# A text of unknown origin for a message: one line of plain characters, not too long.
plain() {
    printf '%s' "$1" | LC_ALL=C tr -c '[:print:]' '?' | cut -c 1-200
}

# Git and curl run with nothing of the caller's: no environment but these variables, no
# settings file of the user or the machine, no stored login, no askpass, no proxy, no
# redirect. Asked for a login (a repository that is gone or private), git fails instead of
# handing a token over; a renamed repository is refused, not followed. Objects are never
# replaced. PATH alone is the caller's, as for every other tool here.
GIT_GH=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C GIT_CONFIG_GLOBAL=/dev/null
    GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL="$GIT_PROTOCOLS"
    GIT_NO_REPLACE_OBJECTS=1
    git -c credential.helper= -c core.askPass= -c http.followRedirects=false)
READ_LATEST=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C
    curl -q --silent --proto =https --max-time 60 -w '%{http_code}')
git_gh() {
    "${GIT_GH[@]}" "$@"
}

# The copy's folder goes whenever the script ends — also on a refusal, a failed host step or a
# signal. A call that waits for the network runs as a child that is waited for, so that a
# signal stops it at once instead of after its answer.
TMP="$ROOT/.tmp"
WORK=
CHILD=
cleanup() {
    local try
    if [ -n "$CHILD" ]; then
        kill "$CHILD" 2> /dev/null || true
        wait "$CHILD" 2> /dev/null || true
        # What that child had started itself ends a moment after it.
        sleep 0.2 2> /dev/null || true
    fi
    if [ -n "$WORK" ]; then
        for try in 1 2 3 4 5; do
            rm -rf "$WORK" 2> /dev/null || true
            if [ ! -e "$WORK" ]; then
                break
            fi
            sleep 0.2 2> /dev/null || true
        done
    fi
}
waited() {
    local status=0
    "$@" &
    CHILD=$!
    wait "$CHILD" || status=$?
    CHILD=
    return "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

if [ -L "$TMP" ] || { [ -e "$TMP" ] && [ ! -d "$TMP" ]; }; then
    refuse ".tmp in this checkout is a link or a file, not a folder: the copy of $BRANCH has" \
        "no place."
fi
if [ ! -e "$TMP" ]; then
    # Another deploy started at the same moment may make it first: only the outcome counts.
    mkdir "$TMP" 2> /dev/null || true
fi
if [ -L "$TMP" ] || [ ! -d "$TMP" ]; then
    refuse ".tmp cannot be made in this checkout: the copy of $BRANCH has no place."
fi
if [ ! -w "$TMP" ] || [ ! -x "$TMP" ]; then
    refuse ".tmp in this checkout cannot be written to: the copy of $BRANCH has no place."
fi
LEFT=()
for entry in "$TMP"/deploy.*; do
    if [ -e "$entry" ] || [ -L "$entry" ]; then
        LEFT+=(".tmp/${entry##*/}")
    fi
done
if [ "${#LEFT[@]}" -gt 0 ]; then
    echo "Left alone: $(plain "${LEFT[*]}") (another deploy's folder, or one that was killed)." >&2
fi
if ! WORK="$(mktemp -d "$TMP/deploy.XXXXXX" 2> /dev/null)"; then
    WORK=
    refuse ".tmp in this checkout takes no new folder: the copy of $BRANCH has no place."
fi
CLONE="$WORK/repo.git"
SOURCE="$WORK/tree"

# Git's own words name the cause of a failure: its first "fatal:" line, else its last line. They
# are made plain before anything reads them: bytes that are no text would make grep say nothing.
git_said() {
    local said
    LC_ALL=C tr -c '[:print:]\n' '?' < "$WORK/clone.err" > "$WORK/clone.said" 2> /dev/null || true
    said="$(grep -m 1 '^fatal:' "$WORK/clone.said" 2> /dev/null)" \
        || said="$(tail -n 1 "$WORK/clone.said" 2> /dev/null)" || said=
    plain "$said"
}

# The newest qas, and nothing else of the repository: one commit, one branch, no tags.
status=0
waited "${GIT_GH[@]}" clone --bare --depth 1 --single-branch --branch "$BRANCH" --no-tags \
    "$REPOSITORY" "$CLONE" > /dev/null 2> "$WORK/clone.err" || status=$?
if [ "$status" -ne 0 ]; then
    said="$(git_said)"
    refuse "$BRANCH could not be copied from $REPOSITORY" \
        "(git clone: exit $status${said:+, \"$said\"})."
fi

# Only a full hash of 40 digits, this repository's form, is an answer; only such checked values
# are used further and ever reach the host's command.
COMMIT="$(git_gh --git-dir="$CLONE" rev-parse --verify --quiet "refs/heads/$BRANCH^{commit}" \
    2> /dev/null)" || COMMIT=
if ! matches "$COMMIT" "$HASH"; then
    refuse "the commit of $BRANCH, as the copy from $REPOSITORY gives it, is not a full hash" \
        "of 40 digits."
fi
# An earlier commit of the branch (--commit): the branch's whole history is read, and the commit
# must be in it. GitHub hands out any commit it holds by its hash, one of a stranger's fork too,
# so the commit itself is never asked for.
if [ -n "$COMMIT_ASKED" ] && [ "$COMMIT_ASKED" != "$COMMIT" ]; then
    waited "${GIT_GH[@]}" --git-dir="$CLONE" fetch --depth 2147483647 --no-tags "$REPOSITORY" \
        "+refs/heads/$BRANCH:refs/heads/$BRANCH" > /dev/null 2> "$WORK/clone.err" || status=$?
    if [ "$status" -ne 0 ]; then
        said="$(git_said)"
        refuse "the history of $BRANCH could not be read from $REPOSITORY" \
            "(git fetch: exit $status${said:+, \"$said\"})."
    fi
    if ! git_gh --git-dir="$CLONE" merge-base --is-ancestor "$COMMIT_ASKED" \
        "refs/heads/$BRANCH" 2> /dev/null; then
        refuse "commit $COMMIT_ASKED is not in the history of $BRANCH on GitHub."
    fi
    COMMIT="$COMMIT_ASKED"
fi
TREE="$(git_gh --git-dir="$CLONE" rev-parse --verify --quiet "$COMMIT^{tree}" 2> /dev/null)" \
    || TREE=
if ! matches "$TREE" "$HASH"; then
    refuse "the tree of $BRANCH's $COMMIT is not a full hash of 40 digits."
fi

# What is sent of the commit: the directory on the host mirrors the stream — compose.yaml,
# config/configuration.yaml (the rest of config/ belongs to the running instance) and the
# integrations, which compose mounts read-only — among them the test-only stub "opentherm_gw"
# on the simulator, which overrides Home Assistant's own OpenTherm Gateway integration there,
# and only there (P-37). All of it must be in the commit, each file a plain one: a link there
# would make tar send whatever local file it points to.
DEPLOYED_FILES=(devenv/compose.yaml devenv/compose.vendored.yaml "devenv/config/$CONFIG.yaml")
DEPLOYED_FOLDERS=(custom_components/vtherm_smart_boiler sim/custom_components/boiler_sim
    sim/custom_components/opentherm_gw sim/custom_components/j4_faults)
DEPLOYED_PATHS=("${DEPLOYED_FILES[@]}" "${DEPLOYED_FOLDERS[@]}")
for path in "${DEPLOYED_PATHS[@]}"; do
    if ! git_gh --git-dir="$CLONE" cat-file -e "$COMMIT:$path" 2> /dev/null; then
        refuse "$path is not in $BRANCH's commit $COMMIT."
    fi
done
for path in "${DEPLOYED_FILES[@]}"; do
    kind="$(git_gh --git-dir="$CLONE" cat-file -t "$COMMIT:$path" 2> /dev/null)" || kind=
    if [ "$kind" != blob ]; then
        refuse "$path is not a plain file in $BRANCH's commit $COMMIT."
    fi
done
for path in "${DEPLOYED_FOLDERS[@]}"; do
    kind="$(git_gh --git-dir="$CLONE" cat-file -t "$COMMIT:$path" 2> /dev/null)" || kind=
    if [ "$kind" != tree ]; then
        refuse "$path is not a folder in $BRANCH's commit $COMMIT."
    fi
done
if ! git_gh --git-dir="$CLONE" ls-tree -r "$COMMIT" -- "${DEPLOYED_PATHS[@]}" \
    > "$WORK/files" 2> /dev/null; then
    refuse "the files of $BRANCH's commit $COMMIT could not be listed."
fi
while IFS= read -r line || [ -n "$line" ]; do
    case "${line%% *}" in
        100644 | 100755) ;;
        *)
            refuse "$(plain "${line#*$'\t'}") is not a plain file in $BRANCH's commit $COMMIT" \
                "(mode $(plain "${line%% *}"))."
            ;;
    esac
done < "$WORK/files"

# This script is part of what must not be a local copy.
if ! git_gh --git-dir="$CLONE" cat-file blob "$COMMIT:scripts/deploy_test.sh" \
    > "$WORK/deploy_test.sh" 2> /dev/null; then
    refuse "scripts/deploy_test.sh is not in $BRANCH's commit $COMMIT."
fi
if ! cmp -s "$WORK/deploy_test.sh" "$SELF"; then
    refuse "this checkout's scripts/deploy_test.sh differs from the one in $BRANCH's commit" \
        "$COMMIT: bring the script up to $BRANCH first."
fi

# VT and SmartPI (the owner's condition, 2026-12-20; not with --own-vt, which sends neither).
ACTION=.github/actions/test-env/action.yml
RECORD_VT=own
RECORD_SMARTPI=own
RECORD_VT_NEWEST=own
RECORD_SMARTPI_NEWEST=own
RELEASES=()
FETCH_LINES=()
PIN_OWNER=
PIN_COMMIT=
PIN_VERSION=
NEWEST_TAG=
NEWEST_COMMIT=
# The tests' pin of one component, from the commit's own test environment: exactly one "fetch"
# line may name it, and that line must be whole — owner/name, the release's full commit, the
# folder name-version — as scripts/ci_select.py reads it for CI.
read_pin() {
    local name="$1" line found= count=0 first second third fourth rest form
    for line in "${FETCH_LINES[@]}"; do
        read -r first second third fourth rest <<< "$line" || true
        if [ "$second" = "$name" ] || [[ "$second" == */"$name" ]] \
            || [ "$fourth" = "$name" ] || [[ "$fourth" == "$name"-* ]]; then
            count=$((count + 1))
            found="$line"
        fi
    done
    if [ "$count" -eq 0 ]; then
        refuse "$name has no pin in $ACTION of $BRANCH's commit $COMMIT: the tests' release" \
            "is not known."
    fi
    if [ "$count" -gt 1 ]; then
        refuse "$name has more than one pin in $ACTION of $BRANCH's commit $COMMIT: the" \
            "tests' release is not known."
    fi
    form="^[[:space:]]*fetch[[:space:]]+([A-Za-z0-9_.-]+)/$name[[:space:]]+([0-9a-f]{40})"
    form+="[[:space:]]+$name-([0-9][0-9A-Za-z.+-]*)[[:space:]]*\$"
    if ! matches "$found" "$form" || [ "${BASH_REMATCH[1]}" = . ] \
        || [ "${BASH_REMATCH[1]}" = .. ]; then
        refuse "the pin of $name in $ACTION of $BRANCH's commit $COMMIT is not in the form" \
            "\"fetch <owner>/$name <the release's full commit> $name-<version>\"."
    fi
    PIN_OWNER="${BASH_REMATCH[1]}"
    PIN_COMMIT="${BASH_REMATCH[2]}"
    PIN_VERSION="${BASH_REMATCH[3]}"
}
# The newest regular release of one component as GitHub names it now — the source and the
# meaning CI's early warning uses — and the commit its tag stands on. Read without a login.
PARSE_LATEST='
import json, re, sys
answer = json.loads(sys.stdin.buffer.read().decode("utf-8"))
if type(answer) is not dict:
    sys.exit(1)
if answer.get("draft") is not False or answer.get("prerelease") is not False:
    sys.exit(1)
tag = answer.get("tag_name")
if type(tag) is not str or re.fullmatch(r"v?[0-9][0-9A-Za-z.+-]*", tag) is None:
    sys.exit(1)
print(tag)
'
read_newest() {
    local name="$1" owner="$2" address code=0 status tag hash ref
    local plain_commit= peeled_commit= clash=false
    address="$UPSTREAM_API/repos/$owner/$name/releases/latest"
    waited "${READ_LATEST[@]}" -o "$WORK/latest.$name.json" "$address" \
        > "$WORK/latest.$name.status" 2> /dev/null || code=$?
    if [ "$code" -ne 0 ]; then
        refuse "the newest release of $name could not be read from $address (curl exit $code)."
    fi
    status="$(cat "$WORK/latest.$name.status" 2> /dev/null)" || status=
    if ! matches "$status" '^[0-9]{3}$'; then
        status='?'
    fi
    if [ "$status" = 403 ] || [ "$status" = 429 ]; then
        refuse "the newest release of $name could not be read from $address (HTTP $status):" \
            "probably GitHub's hourly limit for reads without a login: wait."
    fi
    if [ "$status" != 200 ]; then
        refuse "the newest release of $name could not be read from $address (HTTP $status)."
    fi
    tag="$({ python3 -I -c "$PARSE_LATEST" < "$WORK/latest.$name.json"; } 2> /dev/null)" || tag=
    if ! matches "$tag" "$TAG"; then
        refuse "the newest release of $name could not be read from $address (HTTP 200, but" \
            "the answer names no regular release)."
    fi
    # Git matches a pattern against the end of a ref's name: only the two exact names count,
    # and an annotated tag's own commit (the ^{} line) goes before the tag object's.
    waited "${GIT_GH[@]}" --git-dir="$CLONE" ls-remote "$UPSTREAM_GIT/$owner/$name" \
        "refs/tags/$tag" "refs/tags/$tag^{}" > "$WORK/tag.$name" 2> /dev/null || code=$?
    if [ "$code" -eq 0 ]; then
        while IFS=$'\t' read -r hash ref || [ -n "$hash" ]; do
            if ! matches "$hash" "$HASH"; then
                continue
            fi
            case "$ref" in
                "refs/tags/$tag")
                    if [ -n "$plain_commit" ] && [ "$plain_commit" != "$hash" ]; then
                        clash=true
                    fi
                    plain_commit="$hash"
                    ;;
                "refs/tags/$tag^{}")
                    if [ -n "$peeled_commit" ] && [ "$peeled_commit" != "$hash" ]; then
                        clash=true
                    fi
                    peeled_commit="$hash"
                    ;;
            esac
        done < "$WORK/tag.$name"
    fi
    NEWEST_TAG="$tag"
    NEWEST_COMMIT="${peeled_commit:-$plain_commit}"
    if [ "$code" -ne 0 ] || [ "$clash" = true ] || [ -z "$NEWEST_COMMIT" ]; then
        refuse "release $tag of $name has no single commit at $UPSTREAM_GIT/$owner/$name:" \
            "the newest release cannot be compared with the tests' pin."
    fi
}
# One component's first check: its pin, and the vendor/ link against it. No release is asked of
# GitHub before both components have passed it.
check_pin() {
    local name="$1" target wanted is
    read_pin "$name"
    wanted="../$name-$PIN_VERSION/custom_components/$name"
    target="$(readlink "$ROOT/vendor/custom_components/$name" 2> /dev/null)" || target=
    if [ "$target" != "$wanted" ]; then
        is="no link"
        if [ -n "$target" ]; then
            is="a link to \"$(plain "$target")\""
        fi
        refuse "vendor/custom_components/$name is not the tests' release: it is $is, and the" \
            "tests use $name $PIN_VERSION ($wanted). vendor/ moves only on the owner's word."
    fi
}
# One component's second check: the newest release against its pin, and the owner's word where
# they differ. Its line for the report goes into RELEASES.
check_newest() {
    local name="$1" declined="$5" older=false first
    PIN_OWNER="$2"
    PIN_COMMIT="$3"
    PIN_VERSION="$4"
    read_newest "$name" "$PIN_OWNER"
    if [ "$NEWEST_COMMIT" = "$PIN_COMMIT" ]; then
        if [ -n "$declined" ]; then
            refuse "--owner-declined $name=$declined: nothing to decline, the newest release" \
                "of $name ($NEWEST_TAG) is the one the tests and this bench use."
        fi
        RELEASES+=("$name: $PIN_VERSION, the tests' pin (commit $PIN_COMMIT), is the newest release.")
        return 0
    fi
    if [ -n "$declined" ]; then
        if [ "$declined" != "$NEWEST_TAG" ]; then
            refuse "--owner-declined $name=$declined is not the newest release of $name: that" \
                "is $NEWEST_TAG, and the owner's word is needed for it."
        fi
        RELEASES+=("$name: $PIN_VERSION, the tests' pin (commit $PIN_COMMIT); the newest release is $NEWEST_TAG, left out on the owner's word (--owner-declined).")
        return 0
    fi
    if [ "${NEWEST_TAG#v}" = "$PIN_VERSION" ]; then
        refuse "$name: a newer release is out under the same name: $NEWEST_TAG now stands on" \
            "commit $NEWEST_COMMIT, the tests and this bench use $PIN_VERSION at $PIN_COMMIT;" \
            "the owner decides: update the pins first, or deploy with --owner-declined" \
            "$name=$NEWEST_TAG on the owner's word."
    fi
    first="$(printf '%s\n%s\n' "${NEWEST_TAG#v}" "$PIN_VERSION" | LC_ALL=C sort -V | head -n 1)" \
        || first=
    if [ "$first" = "${NEWEST_TAG#v}" ]; then
        older=true
    fi
    if [ "$older" = true ]; then
        refuse "$name: the tests' pin $PIN_VERSION is ahead of the newest release, $NEWEST_TAG" \
            "(a release withdrawn?); the owner decides: put the pins right first, or deploy" \
            "with --owner-declined $name=$NEWEST_TAG on the owner's word."
    fi
    refuse "$name: a newer release is out: $NEWEST_TAG (the tests and this bench use" \
        "$PIN_VERSION); the owner decides: update the pins first, or deploy with" \
        "--owner-declined $name=$NEWEST_TAG on the owner's word."
}
if [ "$OWN_VT" = false ]; then
    if ! git_gh --git-dir="$CLONE" cat-file blob "$COMMIT:$ACTION" > "$WORK/action.yml" \
        2> /dev/null; then
        refuse "$ACTION is not in $BRANCH's commit $COMMIT: the tests' VT and SmartPI are" \
            "not known."
    fi
    # A line that ends in "\" goes on in the next one.
    joined=
    while IFS= read -r line || [ -n "$line" ]; do
        joined+="$line"
        if [[ "$joined" == *\\ ]]; then
            joined="${joined%\\} "
            continue
        fi
        if matches "$joined" '^[[:space:]]*fetch[[:space:]]'; then
            FETCH_LINES+=("$joined")
        fi
        joined=
    done < "$WORK/action.yml"
    check_pin versatile_thermostat
    VT_OWNER="$PIN_OWNER"
    VT_PIN="$PIN_COMMIT"
    RECORD_VT="$PIN_VERSION"
    check_pin vtherm_smartpi
    SMARTPI_OWNER="$PIN_OWNER"
    SMARTPI_PIN="$PIN_COMMIT"
    RECORD_SMARTPI="$PIN_VERSION"
    check_newest versatile_thermostat "$VT_OWNER" "$VT_PIN" "$RECORD_VT" "$DECLINED_VT"
    RECORD_VT_NEWEST="$NEWEST_TAG"
    check_newest vtherm_smartpi "$SMARTPI_OWNER" "$SMARTPI_PIN" "$RECORD_SMARTPI" \
        "$DECLINED_SMARTPI"
    RECORD_SMARTPI_NEWEST="$NEWEST_TAG"
fi

# The commit's files, unpacked beside the copy: the stream is packed from there, never from
# this checkout. With --own-vt, VT and SmartPI are neither sent nor mounted: the instance's
# own run.
if ! mkdir "$SOURCE" 2> /dev/null; then
    refuse "the files of $BRANCH's commit $COMMIT have no place in .tmp to be unpacked."
fi
if ! git_gh --git-dir="$CLONE" archive --format=tar "$COMMIT" -- "${DEPLOYED_PATHS[@]}" \
    2> /dev/null | tar -x -f - -C "$SOURCE" 2> /dev/null; then
    refuse "the files of $BRANCH's commit $COMMIT could not be unpacked."
fi
if [ -n "$(find "$SOURCE" ! -type f ! -type d -print 2> /dev/null | head -n 1)" ]; then
    refuse "the files of $BRANCH's commit $COMMIT hold something that is not a plain file."
fi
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
        -C "$SOURCE/devenv" compose.yaml compose.vendored.yaml "config/$CONFIG.yaml" \
        -C "$SOURCE" custom_components/vtherm_smart_boiler \
        "${VENDORED[@]}" \
        -C "$SOURCE/sim" custom_components/boiler_sim custom_components/opentherm_gw \
        custom_components/j4_faults
}

# The record. Each value is checked against its form once more, here, just before it is
# printed and built into the host's command.
if ! matches "$COMMIT" "$HASH" || ! matches "$TREE" "$HASH" \
    || ! matches "$BRANCH" "$BRANCH_NAME" \
    || ! matches "$RECORD_VT" "$VERSION|^own\$" || ! matches "$RECORD_SMARTPI" "$VERSION|^own\$" \
    || ! matches "$RECORD_VT_NEWEST" "$TAG|^own\$" \
    || ! matches "$RECORD_SMARTPI_NEWEST" "$TAG|^own\$"; then
    refuse "a value of the record is not in its form."
fi
# The stream is packed into the folder before anything is printed or the host is asked: a file
# tar cannot read (a link inside vendor/ that leads nowhere) stops the deploy here, not after
# the host has unpacked a stream that lacks it and written its record.
STREAM="$WORK/stream.tar"
if ! pack > "$STREAM" 2> "$WORK/pack.err"; then
    said="$(LC_ALL=C tr -c '[:print:]\n' '?' < "$WORK/pack.err" 2> /dev/null | head -n 1)" || said=
    said="$(plain "$said")"
    refuse "the files could not be packed${said:+ (\"$said\")}."
fi
say_source() {
    echo "Source: $BRANCH on GitHub ($REPOSITORY), commit $COMMIT."
    if [ -n "$OWNER_BRANCH" ]; then
        echo "Not qas's newest: $BRANCH on the owner's word (--owner-branch)."
    fi
    if [ "$OWN_VT" = true ]; then
        echo "VT and SmartPI: the instance's own (--own-vt)."
    else
        printf '%s\n' "${RELEASES[@]}"
    fi
    echo "Home Assistant: ${HA_VERSION_ASKED:-the version the instance runs}."
}
say_record() {
    echo "Record: SOURCE=github BRANCH=$BRANCH COMMIT=$COMMIT TREE=$TREE VT=$RECORD_VT SMARTPI=$RECORD_SMARTPI" \
        "VT_NEWEST=$RECORD_VT_NEWEST SMARTPI_NEWEST=$RECORD_SMARTPI_NEWEST"
}

if [ "$DRY_RUN" = true ]; then
    if [ "$INSTANCE" = 1 ]; then
        echo "Would deploy to the test HA named in devenv/local.env:"
    else
        echo "Would deploy to test instance $INSTANCE named in devenv/local.env (port $PORT):"
    fi
    say_source
    say_record
    if ! tar -t -v -f "$STREAM"; then
        refuse "the packed stream could not be listed (tar says why, above)."
    fi
    exit 0
fi
say_source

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
if ! matches "$RECORD_AT" '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$'; then
    RECORD_AT=unknown
fi
"${SSH[@]}" "set -eu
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
printf 'DEPLOYED_AT=%s\nSOURCE=github\nBRANCH=%s\nCOMMIT=%s\nTREE=%s\nVT=%s\nSMARTPI=%s\nVT_NEWEST=%s\nSMARTPI_NEWEST=%s\n' '$RECORD_AT' '$BRANCH' '$COMMIT' '$TREE' '$RECORD_VT' '$RECORD_SMARTPI' '$RECORD_VT_NEWEST' '$RECORD_SMARTPI_NEWEST' > deployed.txt
docker compose up -d
docker compose restart homeassistant" < "$STREAM"
echo "Deployed to $TEST_HA_HOST (container $CONTAINER, port $PORT); Home Assistant is restarting."
say_record
