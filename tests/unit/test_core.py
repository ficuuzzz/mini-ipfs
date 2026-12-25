import pytest

from ipfs_node.chunking import split_into_chunks, assemble_chunks
from ipfs_node.hashing import calculate_cid, verify_cid
from ipfs_node.manifest import Manifest, create_manifest
from ipfs_node.reconstruction import restore_file


def test_split_into_chunks():
    assert split_into_chunks(b"HelloWorld", 4) == [
        b"Hell", b"oWor", b"ld"
    ]


def test_assemble_chunks():
    assert assemble_chunks([
        b"Hell", b"oWor", b"ld"
    ]) == b"HelloWorld"


def test_empty_file():
    assert split_into_chunks(b"", 4) == []
    assert assemble_chunks([]) == b""


def test_invalid_chunk_size():
    with pytest.raises(ValueError):
        split_into_chunks(b"Hello", 0)


def test_calculate_cid():
    assert calculate_cid(b"hello") == (
        "2cf24dba5fb0a30e26e83b2ac5b9e29e"
        "1b161e5c1fa7425e73043362938b9824"
    )


def test_verify_cid():
    cid = calculate_cid(b"hello")

    assert verify_cid(b"hello", cid)
    assert not verify_cid(b"Hello", cid)


def test_manifest_serialization():
    manifest, _ = create_manifest(b"HelloWorld", 4)

    restored = Manifest.from_bytes(manifest.to_bytes())

    assert restored == manifest
    assert restored.get_cid() == manifest.get_cid()


def test_manifest_determinism():
    first, _ = create_manifest(b"HelloWorld", 4)
    second, _ = create_manifest(b"HelloWorld", 4)
    third, _ = create_manifest(b"HelloWorld!", 4)

    assert first.get_cid() == second.get_cid()
    assert first.get_cid() != third.get_cid()


def test_restore_file():
    data = b"HelloWorld"
    manifest, chunks = create_manifest(data, 4)

    blocks = dict(zip(manifest.chunks, chunks))

    assert restore_file(manifest, blocks) == data


def test_duplicate_chunks():
    data = b"ABCDABCDABCD"
    manifest, chunks = create_manifest(data, 4)

    blocks = dict(zip(manifest.chunks, chunks))

    assert len(manifest.chunks) == 3
    assert len(blocks) == 1
    assert restore_file(manifest, blocks) == data


def test_missing_chunk():
    manifest, chunks = create_manifest(b"HelloWorld", 4)

    blocks = dict(zip(manifest.chunks, chunks))
    del blocks[manifest.chunks[0]]

    with pytest.raises(ValueError, match="Missing chunk"):
        restore_file(manifest, blocks)


def test_corrupted_chunk():
    manifest, chunks = create_manifest(b"HelloWorld", 4)

    blocks = dict(zip(manifest.chunks, chunks))
    blocks[manifest.chunks[0]] = b"XXXX"

    with pytest.raises(ValueError, match="Corrupted chunk"):
        restore_file(manifest, blocks)


def test_restore_empty_file():
    manifest, _ = create_manifest(b"", 4)

    assert restore_file(manifest, {}) == b""
