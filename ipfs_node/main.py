from threading import Thread, Event

from ipfs_node.discovery import (
    valid_peer, register_peer, get_peers, discovery_loop)
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, UploadFile, Path, Body
from fastapi.responses import Response, JSONResponse

from ipfs_node.database import init_db
from ipfs_node.storage import (
    save_file, get_manifest, get_block, save_block, save_manifest)
from ipfs_node.manifest import Manifest
from ipfs_node.hashing import verify_cid    
from ipfs_node.reconstruction import restore_file
from ipfs_node.replication import (
    PeerError, get_or_fetch_block, get_or_fetch_manifest, replicate_file)


MAX_FILE_SIZE = 16 * 1024 * 1024

CID = Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")]



@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()

    stop_event = Event()

    discovery_thread = Thread(
        target=discovery_loop,
        args=(stop_event,),
        daemon=True
    )

    discovery_thread.start()

    try:
        yield
    finally:
        stop_event.set()
        discovery_thread.join(timeout=1)


app = FastAPI(
    title="Mini-IPFS Node",
    description="Content-addressed file storage",
    version="1.0.0",
    lifespan=lifespan
)


@app.exception_handler(PeerError)
async def peer_error_handler(request, error):
    return JSONResponse(
        status_code=502,
        content={"detail": str(error)}
    )


@app.put("/files")
def upload_file(file: UploadFile):
    data = file.file.read(MAX_FILE_SIZE + 1)

    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(413, detail="File is too large")

    cid = save_file(data)

    replicate_file(cid)

    return {"cid": cid}


@app.get(
    "/files/{cid}",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/octet-stream": {
                    "schema": {
                        "type": "string",
                        "format": "binary"
                    }
                }
            },
            "description": "Reconstructed file"
        }
    }
)
def download_file(cid: CID):
    manifest = get_or_fetch_manifest(cid)

    if manifest is None:
        raise HTTPException(404, detail="Manifest not found")

    blocks = {}

    for block_cid in set(manifest.chunks):
        block = get_or_fetch_block(block_cid)

        if block is None:
            raise HTTPException(404, detail=f"Block not found: {block_cid}")

        blocks[block_cid] = block

    data = restore_file(manifest, blocks)

    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition":
                f'attachment; filename="{cid}"'
        }
    )


@app.get("/manifests/{cid}")
def download_manifest(cid: CID, local_only: bool = False):
    if local_only:
        manifest = get_manifest(cid)
    else:
        manifest = get_or_fetch_manifest(cid)

    if manifest is None:
        raise HTTPException(404, detail="Manifest not found")

    return Response(
        content=manifest.to_bytes(),
        media_type="application/json"
    )


@app.get(
    "/blocks/{cid}",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/octet-stream": {
                    "schema": {
                        "type": "string",
                        "format": "binary"
                    }
                }
            },
            "description": "Binary block data"
        }
    }
)
def download_block(cid: CID, local_only: bool = False):
    if local_only:
        block = get_block(cid)
    else:
        block = get_or_fetch_block(cid)

    if block is None:
        raise HTTPException(404, detail="Block not found")

    return Response(
        content=block,
        media_type="application/octet-stream"
    )


@app.put("/blocks/{cid}")
def receive_block(
    cid: CID,
    data: bytes = Body(
        media_type="application/octet-stream"
    )
):
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(413, detail="Block is too large")

    if not verify_cid(data, cid):
        raise HTTPException(400, detail="Invalid block CID")

    save_block(cid, data)

    return {"cid": cid}


@app.put("/manifests/{cid}")
def receive_manifest(cid: CID, payload: dict):
    try:
        manifest = Manifest(**payload)
    except (ValueError, TypeError) as error:
        raise HTTPException(400, detail="Invalid manifest") from error

    if manifest.size > MAX_FILE_SIZE:
        raise HTTPException(413, detail="File is too large")

    if manifest.get_cid() != cid:
        raise HTTPException(400, detail="Invalid manifest CID")

    blocks = {}

    for block_cid in set(manifest.chunks):
        block = get_block(block_cid)

        if block is None:
            raise HTTPException(409, detail=f"Missing block: {block_cid}")

        blocks[block_cid] = block

    try:
        restore_file(manifest, blocks)
    except ValueError as error:
        raise HTTPException(400, detail=str(error)) from error

    save_manifest(cid, manifest)

    return {"cid": cid}


@app.get("/peers")
def list_peers():
    return {"peers": get_peers()}


@app.post("/peers")
def add_peer(payload: dict):
    url = payload.get("url")

    if not valid_peer(url):
        raise HTTPException(400, detail="Invalid peer URL")

    register_peer(url)

    return {"peers": get_peers()}
