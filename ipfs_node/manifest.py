import re
import json
from dataclasses import dataclass, asdict

from ipfs_node.chunking import DEFAULT_CHUNK_SIZE, split_into_chunks
from ipfs_node.hashing import calculate_cid


@dataclass
class Manifest:
    size: int
    chunk_size: int
    chunks: list[str]

    def __post_init__(self):
        if type(self.size) is not int or self.size < 0:
            raise ValueError("Invalid file size")

        if type(self.chunk_size) is not int or self.chunk_size <= 0:
            raise ValueError("Invalid chunk size")

        if not isinstance(self.chunks, list):
            raise ValueError("Invalid chunk list")

        expected_count = (
            self.size + self.chunk_size - 1) // self.chunk_size

        if len(self.chunks) != expected_count:
            raise ValueError("Invalid chunk count")

        for cid in self.chunks:
            if not isinstance(cid, str):
                raise ValueError("Invalid chunk CID")

            if not re.fullmatch(r"[0-9a-f]{64}", cid):
                raise ValueError("Invalid chunk CID")

    def to_bytes(self) -> bytes:
        return json.dumps(
            asdict(self),
            sort_keys=True,
            separators=(",", ":")
        ).encode("utf-8")

    def get_cid(self) -> str:
        return calculate_cid(self.to_bytes())

    @classmethod
    def from_bytes(cls, data: bytes) -> "Manifest":
        return cls(**json.loads(data))


def create_manifest(
    data: bytes, chunk_size: int = DEFAULT_CHUNK_SIZE
    ) -> tuple[Manifest, list[bytes]]:

    chunks = split_into_chunks(data, chunk_size)

    manifest = Manifest(
        size=len(data),
        chunk_size=chunk_size,
        chunks=[calculate_cid(chunk) for chunk in chunks]
    )

    return manifest, chunks
