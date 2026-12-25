import os
import hashlib

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from uploader.generator import generate_image


IPFS_URL = os.getenv("IPFS_URL", "http://node1:8000").rstrip("/")


class UploadResult(BaseModel):
    cid: str
    filename: str
    size: int
    sha256: str


app = FastAPI(
    title="Mini-IPFS Uploader",
    description="Generates and uploads PNG images",
    version="1.0.0"
)


@app.post("/upload", response_model=UploadResult)
def upload_image():
    data = generate_image()

    try:
        response = httpx.put(
            f"{IPFS_URL}/files",
            files={
                "file": (
                    "generated.png",
                    data,
                    "image/png"
                )
            },
            timeout=60.0,
            trust_env=False
        )

        response.raise_for_status()

        cid = response.json()["cid"]

    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise HTTPException(
            status_code=502,
            detail="Unable to upload image to IPFS"
        ) from error

    return UploadResult(
        cid=cid,
        filename="generated.png",
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest()
    )
