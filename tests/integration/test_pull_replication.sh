#!/usr/bin/env bash
set -euo pipefail

TEST_DIR=$(mktemp -d)

cleanup() {
  docker compose up -d --wait node1 >/dev/null || true
  docker compose --profile extra stop node3 db3 >/dev/null || true
  rm -rf "$TEST_DIR"
}

trap cleanup EXIT

NODE2="http://127.0.0.1:8002"
NODE3="http://127.0.0.1:8003"

echo "1. Starting nodes"

docker compose up -d --wait node1 node2
docker compose --profile extra up -d --wait db3 node3

echo "2. Waiting for peer discovery"

DISCOVERED=0

for ATTEMPT in $(seq 1 30); do
  if curl -fsS --max-time 3 "$NODE2/peers" \
    | python3 -c '
import sys, json
assert "http://node3:8000" in json.load(sys.stdin)["peers"]
' 2>/dev/null; then
    DISCOVERED=1
    break
  fi

  sleep 2
done

test "$DISCOVERED" = "1"

echo "3. Generating test file"

python3 -c 'import os,sys; open(sys.argv[1],"wb").write(os.urandom(600000))' \
  "$TEST_DIR/original.bin"

echo "4. Saving file directly to node3"

CID=$(docker compose --profile extra exec -T node3 \
  python -c '
import sys
from ipfs_node.storage import save_file
print(save_file(sys.stdin.buffer.read()))
' < "$TEST_DIR/original.bin")

echo "CID: $CID"

echo "5. Checking that node2 has no local manifest"

STATUS=$(curl -sS --max-time 15 \
  -o /dev/null -w "%{http_code}" \
  "$NODE2/manifests/$CID?local_only=true")

echo "Local manifest status: HTTP $STATUS"

test "$STATUS" = "404"

curl -fsS --max-time 15 \
  "$NODE3/manifests/$CID?local_only=true" \
  -o "$TEST_DIR/manifest.json"

BLOCKS=$(python3 -c \
  'import sys,json; print("\n".join(json.load(sys.stdin)["chunks"]))' \
  < "$TEST_DIR/manifest.json")

echo "6. Checking that node2 has no local blocks"

for BLOCK in $BLOCKS; do
  STATUS=$(curl -sS --max-time 15 \
    -o /dev/null -w "%{http_code}" \
    "$NODE2/blocks/$BLOCK?local_only=true")

  test "$STATUS" = "404"
done

echo "7. Stopping node1"

docker compose stop node1

echo "8. Downloading file from node2"

curl -fsS --max-time 60 \
  "$NODE2/files/$CID" \
  -o "$TEST_DIR/restored.bin"

echo "9. Comparing files"

cmp "$TEST_DIR/original.bin" "$TEST_DIR/restored.bin"

sha256sum "$TEST_DIR/original.bin" "$TEST_DIR/restored.bin"

echo "10. Checking cached manifest and blocks"

curl -fsS --max-time 15 \
  "$NODE2/manifests/$CID?local_only=true" \
  -o /dev/null

for BLOCK in $BLOCKS; do
  curl -fsS --max-time 15 \
    "$NODE2/blocks/$BLOCK?local_only=true" \
    -o /dev/null
done

echo "SUCCESS: Pull replication integration test passed"
