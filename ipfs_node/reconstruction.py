from ipfs_node.chunking import assemble_chunks
from ipfs_node.hashing import verify_cid
from ipfs_node.manifest import Manifest


def restore_file(manifest: Manifest, blocks: dict[str, bytes]) -> bytes:
    if manifest.size < 0 or manifest.chunk_size <= 0:
        raise ValueError("Invalid manifest size")

    expected_count = (
        manifest.size + manifest.chunk_size - 1
    ) // manifest.chunk_size

    if len(manifest.chunks) != expected_count:
        raise ValueError("Invalid chunk count")

    chunks = []

    for index, cid in enumerate(manifest.chunks):
        if cid not in blocks:
            raise ValueError(f"Missing chunk: {cid}")

        chunk = blocks[cid]

        if not verify_cid(chunk, cid):
            raise ValueError(f"Corrupted chunk: {cid}")

        expected_size = min(
            manifest.chunk_size,
            manifest.size - index * manifest.chunk_size
        )

        if len(chunk) != expected_size:
            raise ValueError(f"Invalid chunk size: {cid}")

        chunks.append(chunk)

    return assemble_chunks(chunks)
