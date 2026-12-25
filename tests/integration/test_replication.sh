#!/usr/bin/env bash

set -euo pipefail

TEST_DIR=$(mktemp -d)

cleanup() {
    docker compose start node1 >/dev/null
    rm -rf "$TEST_DIR"
}

trap cleanup EXIT

NODE1=http://127.0.0.1:8001
NODE2=http://127.0.0.1:8002

echo "1. Generating test file"

python3 - "$TEST_DIR/original.bin" <<'PY'
import os
import sys

a = os.urandom(262144)
b = os.urandom(262144)

with open(sys.argv[1], "wb") as file:
    file.write(a + b + a + b"END")
PY

echo "2. Uploading file to node1"

CID=$(curl -fsS --max-time 60 \
    -X PUT \
    -F "file=@$TEST_DIR/original.bin" \
    "$NODE1/files" \
    | python3 -c 'import sys,json; print(json.load(sys.stdin)["cid"])')

echo "CID: $CID"

echo "3. Checking local replica on node2"

curl -fsS \
    "$NODE2/manifests/$CID?local_only=true"

echo

echo "4. Stopping node1"

docker stop "$(docker compose ps -q node1)"

echo "5. Downloading file from node2"

curl -fsS \
    "$NODE2/files/$CID" \
    -o "$TEST_DIR/restored.bin"

echo "6. Comparing files"

cmp "$TEST_DIR/original.bin" "$TEST_DIR/restored.bin"

sha256sum "$TEST_DIR/original.bin" "$TEST_DIR/restored.bin"

echo "SUCCESS: Replication integration test passed"
