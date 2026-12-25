DEFAULT_CHUNK_SIZE = 256 * 1024


def split_into_chunks(data: bytes, chunk_size: int = DEFAULT_CHUNK_SIZE) -> list[bytes]:
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive")

    return [
        data[i:i + chunk_size] 
        for i in range(0, len(data), chunk_size)
    ]


def assemble_chunks(chunks: list[bytes]) -> bytes:
    return b"".join(chunks)
