#!/bin/sh
# Linux Docker host. Always allocates its own disk and uses synthetic accounts.
set -eu
cd "$(dirname "$0")/.."
vm=${1:-aurora-volume-vm:test}
pack=${2:-aurora-vm-pack:test}
uuid=$(cat /proc/sys/kernel/random/uuid)
test_id=aurora-vm-test-$uuid
volume=$test_id-data
fixture=$test_id:fixture
logs=$(mktemp -d)
cleanup() {
    for phase in api prepare check erased; do docker rm -f "$test_id-$phase" >/dev/null 2>&1 || true; done
    docker volume rm "$volume" >/dev/null 2>&1 || true
    docker image rm "$fixture" >/dev/null 2>&1 || true
    rm -f "$logs"/api "$logs"/prepare "$logs"/check "$logs"/erased "$logs"/denied
    rmdir "$logs"
}
trap cleanup EXIT
export AURORA_BROWSER_DISK_UUID=$uuid
AURORA_CLOUD_BROWSER_KEY=$(cat /proc/sys/kernel/random/uuid)
export AURORA_CLOUD_BROWSER_KEY
docker volume create "$volume" >/dev/null
on_disk() {
    docker run --rm --network none -v "$volume:/data" -e AURORA_BROWSER_DISK_UUID "$@"
}
denied() {
    expected=$1; shift
    if "$@" >"$logs/denied" 2>&1; then echo "Expected rejection: $expected" >&2; exit 1; fi
    grep -Fq "$expected" "$logs/denied" || { cat "$logs/denied"; exit 1; }
}
denied 'Mount the persistent' docker run --rm --network none -e AURORA_BROWSER_DISK_UUID "$vm" init
denied 'Expected browser disk' on_disk "$vm" run
on_disk --entrypoint sh "$vm" -c 'printf fixture > /data/keep'
denied 'empty browser volume' on_disk "$vm" init
on_disk --entrypoint sh "$vm" -c 'test "$(cat /data/keep)" = fixture && rm /data/keep && touch "/data/.aurora-browser-$AURORA_BROWSER_DISK_UUID.initializing"'
on_disk "$vm" init
on_disk "$vm" init
denied 'different identity' docker run --rm --network none -v "$volume:/data" \
    -e AURORA_BROWSER_DISK_UUID="$(cat /proc/sys/kernel/random/uuid)" "$vm" run
echo 'PASS mount, explicit initialization and disk identity'

docker build --network=none --build-arg "PACK=$pack" --build-arg "VM=$vm" -t "$fixture" -f - . <<'EOF'
ARG PACK
ARG VM
FROM ${PACK} AS fixture
COPY tests/cloud-browser-live.mjs tests/volume-vm-fixture.mjs /guest/app/tests/
RUN sed -i 's|/app/server.mjs|/app/tests/volume-vm-fixture.mjs|' /guest/sbin/aurora-guest-init \
 && mksquashfs /guest /fixture.squashfs -noappend -processors 2 -comp lz4 -no-progress >/dev/null
FROM ${VM}
COPY --from=fixture /fixture.squashfs /opt/aurora-vm/root.squashfs
EOF
start() {
    name=$test_id-$1
    docker run -d --name "$name" --network none -v "$volume:/data" \
        -e AURORA_BROWSER_DISK_UUID -e AURORA_CLOUD_BROWSER_KEY "$2" >/dev/null
}
stop() {
    docker stop -t 45 "$name" >/dev/null
    test "$(docker inspect -f '{{.State.ExitCode}}' "$name")" = 0
    docker rm "$name" >/dev/null
}
start api "$vm"
for attempt in $(seq 1 100); do
    if docker exec "$name" curl -fsS -m 1 http://127.0.0.1:8080/healthz >"$logs/api" 2>/dev/null; then break; fi
    sleep 1
done
grep -q '"healthy":true' "$logs/api"
body='{"kind":"status","namespace":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","profile":"bot-test","actor":"owner","actorId":"fixture-owner"}'
request() { docker exec "$name" curl -sS -m 5 -w '\n%{http_code}' -d "$body" "$@" http://127.0.0.1:8080/v1/command; }
test "$(request | tail -1)" = 401
at=$(date +%s)
digest=$(printf '%s' "$body" | sha256sum | cut -d' ' -f1)
sig=$(printf '%s\n%s' "$at" "$digest" | openssl dgst -sha256 -hmac "$AURORA_CLOUD_BROWSER_KEY" | awk '{print $NF}')
request -H "X-Aurora-Timestamp: $at" -H "X-Aurora-Signature: $sig" > "$logs/api"
test "$(tail -1 "$logs/api")" = 200
grep -q '"control":"paused"' "$logs/api"
denied 'already has a writer' on_disk "$vm" init
stop
echo 'PASS production API, worker authentication, exclusive writer and graceful shutdown'

for phase in prepare check erased; do
    start "$phase" "$fixture"
    for attempt in $(seq 1 180); do
        docker logs "$name" >"$logs/$phase" 2>&1
        grep -q "^fixture-pass $phase" "$logs/$phase" && break
        [ "$(docker inspect -f '{{.State.Running}}' "$name")" = true ] || break
        sleep 1
    done
    grep -q "^fixture-pass $phase" "$logs/$phase" || { cat "$logs/$phase"; exit 1; }
    grep -E '^(PASS:|fixture-boot|fixture-machine)' "$logs/$phase"
    if [ "$phase" = prepare ]; then
        docker kill "$name" >/dev/null
        docker rm "$name" >/dev/null
    else
        stop
    fi
done
cat "$logs/prepare" "$logs/check" "$logs/erased" | awk '/^fixture-boot/ {print $3}' | sort -u | wc -l | grep -qw 3
for phase in prepare check erased; do grep -q "^fixture-machine $(echo "$uuid" | tr -d '-')" "$logs/$phase"; done
echo 'PASS three distinct kernels, stable machine identity, saved login, nonce and durable erasure'
