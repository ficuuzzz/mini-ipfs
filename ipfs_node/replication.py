import logging

import httpx

from ipfs_node.config import IPFS_PEER, PEER_TIMEOUT
from ipfs_node.discovery import get_peers, register_peer
from ipfs_node.hashing import verify_cid
from ipfs_node.manifest import Manifest
from ipfs_node.storage import (
    get_block,
    get_manifest,
    save_block,
    save_manifest
)


logger = logging.getLogger(__name__)


class PeerError(Exception):
    pass


def _known_peers() -> list[str]:
    register_peer(IPFS_PEER)
    return get_peers()


def _fetch_from_peers(path: str, cid: str) -> bytes | None:
    failed = False

    for peer in _known_peers():
        try:
            response = httpx.get(
                f"{peer}{path}",
                params={"local_only": "true"},
                timeout=PEER_TIMEOUT,
                trust_env=False
            )

            if response.status_code == 404:
                continue

            response.raise_for_status()

            if not verify_cid(response.content, cid):
                failed = True
                logger.warning("Invalid CID from %s", peer)
                continue

            return response.content

        except httpx.HTTPError as error:
            failed = True
            logger.warning("Request to %s failed: %s", peer, error)

    if failed:
        raise PeerError("Unable to retrieve data from peers")

    return None


def get_or_fetch_block(cid: str) -> bytes | None:
    block = get_block(cid)

    if block is not None:
        return block

    block = _fetch_from_peers(f"/blocks/{cid}", cid)

    if block is None:
        return None

    save_block(cid, block)

    return block


def get_or_fetch_manifest(cid: str) -> Manifest | None:
    manifest = get_manifest(cid)

    if manifest is not None:
        return manifest

    data = _fetch_from_peers(f"/manifests/{cid}", cid)

    if data is None:
        return None

    try:
        manifest = Manifest.from_bytes(data)
    except (ValueError, TypeError) as error:
        raise PeerError("Peer returned an invalid manifest") from error

    if manifest.get_cid() != cid:
        raise PeerError("Invalid manifest CID")

    save_manifest(cid, manifest)

    return manifest


def replicate_file(cid: str) -> None:
    peers = _known_peers()

    if not peers:
        return

    manifest = get_manifest(cid)

    if manifest is None:
        raise ValueError("Manifest not found")

    blocks = {}

    for block_cid in dict.fromkeys(manifest.chunks):
        block = get_block(block_cid)

        if block is None:
            raise ValueError("Local block not found")

        blocks[block_cid] = block

    successful = 0

    with httpx.Client(
        timeout=PEER_TIMEOUT,
        trust_env=False
    ) as client:

        for peer in peers:
            try:
                for block_cid, block in blocks.items():
                    response = client.put(
                        f"{peer}/blocks/{block_cid}",
                        content=block,
                        headers={
                            "Content-Type": "application/octet-stream"
                        }
                    )

                    response.raise_for_status()

                response = client.put(
                    f"{peer}/manifests/{cid}",
                    content=manifest.to_bytes(),
                    headers={
                        "Content-Type": "application/json"
                    }
                )

                response.raise_for_status()

                successful += 1
                logger.info("File %s replicated to %s", cid, peer)

            except httpx.HTTPError as error:
                logger.warning(
                    "Replication to %s failed: %s",
                    peer,
                    error
                )

    if successful == 0:
        raise PeerError("File replication failed on all peers")
