import re
from threading import Lock, Event

import httpx

from ipfs_node.config import (
    IPFS_PEER, NODE_URL, DISCOVERY_INTERVAL
)


_peers: set[str] = set()
_lock = Lock()


def valid_peer(url: str) -> bool:
    return isinstance(url, str) and bool(
        re.fullmatch(r"http://node[1-9][0-9]*:8000", url)
    )


def register_peer(url: str) -> None:
    if not valid_peer(url) or url == NODE_URL:
        return

    with _lock:
        _peers.add(url)


def get_peers() -> list[str]:
    with _lock:
        return sorted(_peers)


def discover_peers() -> None:
    if not NODE_URL:
        return

    for peer in get_peers():
        try:
            response = httpx.post(
                f"{peer}/peers",
                json={"url": NODE_URL},
                timeout=2.0,
                trust_env=False
            )

            response.raise_for_status()

            peers = response.json()["peers"]

            if isinstance(peers, list):
                for discovered_peer in peers:
                    register_peer(discovered_peer)

        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            continue


def discovery_loop(stop_event: Event) -> None:
    register_peer(IPFS_PEER)

    while not stop_event.is_set():
        discover_peers()

        stop_event.wait(DISCOVERY_INTERVAL)
