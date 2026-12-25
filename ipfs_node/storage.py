from dataclasses import asdict

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ipfs_node.chunking import DEFAULT_CHUNK_SIZE
from ipfs_node.database import SessionLocal
from ipfs_node.hashing import verify_cid
from ipfs_node.manifest import Manifest, create_manifest
from ipfs_node.models import Block, ManifestRecord


def _insert_block(
    session: Session, cid: str, data: bytes
    ) -> None:

    if not verify_cid(data, cid):
        raise ValueError("Invalid block CID")

    statement = insert(Block).values(
        cid=cid,
        data=data
    ).on_conflict_do_nothing(
        index_elements=["cid"]
    )

    session.execute(statement)


def _insert_manifest(
    session: Session, cid: str, manifest: Manifest
    ) -> None:

    if manifest.get_cid() != cid:
        raise ValueError("Invalid manifest CID")

    statement = insert(ManifestRecord).values(
        cid=cid,
        payload=asdict(manifest)
    ).on_conflict_do_nothing(
        index_elements=["cid"]
    )

    session.execute(statement)


def save_block(cid: str, data: bytes) -> None:
    with SessionLocal.begin() as session:
        _insert_block(session, cid, data)


def save_manifest(cid: str, manifest: Manifest) -> None:
    with SessionLocal.begin() as session:
        _insert_manifest(session, cid, manifest)


def get_block(cid: str) -> bytes | None:
    with SessionLocal() as session:
        record = session.get(Block, cid)

        if record is None:
            return None

        if not verify_cid(record.data, cid):
            raise ValueError("Corrupted block")

        return record.data


def get_manifest(cid: str) -> Manifest | None:
    with SessionLocal() as session:
        record = session.get(ManifestRecord, cid)

        if record is None:
            return None

        manifest = Manifest(**record.payload)

        if manifest.get_cid() != cid:
            raise ValueError("Corrupted manifest")

        return manifest


def save_file(
    data: bytes, chunk_size: int = DEFAULT_CHUNK_SIZE
    ) -> str:

    manifest, chunks = create_manifest(data, chunk_size)
    manifest_cid = manifest.get_cid()

    with SessionLocal.begin() as session:
        for cid, chunk in zip(manifest.chunks, chunks):
            _insert_block(session, cid, chunk)

        _insert_manifest(session, manifest_cid, manifest)

    return manifest_cid
