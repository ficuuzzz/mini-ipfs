import hashlib

def calculate_cid(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def verify_cid(data: bytes, cid: str) -> bool:
    return calculate_cid(data) == cid
