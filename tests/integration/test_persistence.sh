#!/usr/bin/env bash
set -euo pipefail

TEST_DIR=$(mktemp -d)
trap 'rm -rf "$TEST_DIR"' EXIT

NODE1="http://127.0.0.1:8001"

echo "1. Generating test file"
python3 -c 'import os,sys; open(sys.argv[1],"wb").write(os.urandom(600000))' \
  "$TEST_DIR/original.bin"

echo "2. Uploading file to node1"
CID=$(curl -fsS --max-time 60 -X PUT \
  -F "file=@$TEST_DIR/original.bin" \
  "$NODE1/files" \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["cid"])')

echo "CID: $CID"

echo "3. Recreating node1 and db1"
docker compose up -d --force-recreate --wait db1 node1

echo "4. Checking local manifest"
curl -fsS --max-time 15 \
  "$NODE1/manifests/$CID?local_only=true" \
  -o "$TEST_DIR/manifest.json"

echo "5. Checking local blocks"
BLOCKS=$(python3 -c \
  'import sys,json; print("\n".join(json.load(sys.stdin)["chunks"]))' \
  < "$TEST_DIR/manifest.json")

for BLOCK in $BLOCKS; do
  curl -fsS --max-time 15 \
    "$NODE1/blocks/$BLOCK?local_only=true" \
    -o /dev/null
done

echo "6. Downloading file"
curl -fsS --max-time 60 \
  "$NODE1/files/$CID" \
  -o "$TEST_DIR/restored.bin"

echo "7. Comparing files"
cmp "$TEST_DIR/original.bin" "$TEST_DIR/restored.bin"

sha256sum "$TEST_DIR/original.bin" "$TEST_DIR/restored.bin"

echo "SUCCESS: Persistence integration test passed"
