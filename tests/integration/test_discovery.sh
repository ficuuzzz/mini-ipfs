#!/usr/bin/env bash
set -euo pipefail

TEST_DIR=$(mktemp -d)

cleanup() {
  docker compose --profile extra stop node3 db3 >/dev/null || true
  rm -rf "$TEST_DIR"
}

trap cleanup EXIT

NODE1="http://127.0.0.1:8001"
NODE2="http://127.0.0.1:8002"
NODE3="http://127.0.0.1:8003"

echo "1. Preparing two-node cluster"

docker compose --profile extra stop node3 db3
docker compose up -d --force-recreate --wait node1 node2

NODE1_ID=$(docker compose ps -q node1)
NODE2_ID=$(docker compose ps -q node2)

echo "2. Checking initial peer lists"

for NODE in "$NODE1" "$NODE2"; do
  curl -fsS "$NODE/peers" | python3 -c '
import sys, json
peers = json.load(sys.stdin)["peers"]
assert "http://node3:8000" not in peers
'
done

echo "3. Starting node3"

docker compose --profile extra up -d --wait db3 node3

echo "4. Waiting for peer discovery"

DISCOVERED=0

for ATTEMPT in $(seq 1 30); do
  if curl -fsS --max-time 3 "$NODE1/peers" \
    | python3 -c '
import sys, json
assert set(json.load(sys.stdin)["peers"]) == {
    "http://node2:8000", "http://node3:8000"
}
' 2>/dev/null \
  && curl -fsS --max-time 3 "$NODE2/peers" \
    | python3 -c '
import sys, json
assert set(json.load(sys.stdin)["peers"]) == {
    "http://node1:8000", "http://node3:8000"
}
' 2>/dev/null \
  && curl -fsS --max-time 3 "$NODE3/peers" \
    | python3 -c '
import sys, json
assert set(json.load(sys.stdin)["peers"]) == {
    "http://node1:8000", "http://node2:8000"
}
' 2>/dev/null; then
    DISCOVERED=1
    break
  fi

  sleep 2
done

test "$DISCOVERED" = "1"

echo "5. Checking container identities"

test "$NODE1_ID" = "$(docker compose ps -q node1)"
test "$NODE2_ID" = "$(docker compose ps -q node2)"

echo "6. Printing discovered peers"

for NODE in "$NODE1" "$NODE2" "$NODE3"; do
  echo "$NODE"
  curl -fsS "$NODE/peers"
  echo
done

echo "7. Generating and uploading file to node2"

python3 -c 'import os,sys; open(sys.argv[1],"wb").write(os.urandom(600000))' \
  "$TEST_DIR/original.bin"

CID=$(curl -fsS --max-time 60 -X PUT \
  -F "file=@$TEST_DIR/original.bin" \
  "$NODE2/files" \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["cid"])')

echo "CID: $CID"

echo "8. Checking local replica on node3"

curl -fsS --max-time 15 \
  "$NODE3/manifests/$CID?local_only=true" \
  -o "$TEST_DIR/manifest.json"

BLOCKS=$(python3 -c \
  'import sys,json; print("\n".join(json.load(sys.stdin)["chunks"]))' \
  < "$TEST_DIR/manifest.json")

for BLOCK in $BLOCKS; do
  curl -fsS --max-time 15 \
    "$NODE3/blocks/$BLOCK?local_only=true" \
    -o /dev/null
done

echo "9. Downloading and comparing files"

curl -fsS --max-time 60 \
  "$NODE3/files/$CID" \
  -o "$TEST_DIR/restored.bin"

cmp "$TEST_DIR/original.bin" "$TEST_DIR/restored.bin"

sha256sum "$TEST_DIR/original.bin" "$TEST_DIR/restored.bin"

echo "SUCCESS: Discovery integration test passed"
bash tests/integration/test_discovery.sh