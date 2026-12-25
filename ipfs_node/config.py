import os


IPFS_PEER = os.getenv("IPFS_PEER", "").rstrip("/")
NODE_URL = os.getenv("NODE_URL", "").rstrip("/")

PEER_TIMEOUT = 5.0
DISCOVERY_INTERVAL = 3.0
