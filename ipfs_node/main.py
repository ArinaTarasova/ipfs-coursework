import base64
import json
import logging
import os

import requests
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response

from ipfs_node.storage import FileStorage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

STORAGE_DIR = os.getenv("IPFS_STORAGE", "/data")
CHUNK_SIZE = int(os.getenv("IPFS_CHUNK_SIZE", "1048576"))
IPFS_PEER = os.getenv("IPFS_PEER", "").rstrip("/")
storage = FileStorage(STORAGE_DIR, CHUNK_SIZE)

app = FastAPI(
    title="Mini IPFS Node",
    description="Упрощённое хранилище файлов по содержимому.",
    version="1.0.0",
)


def get_block_with_replication(cid: str) -> bytes | None:
    block = storage.get_block(cid)
    if block is not None:
        return block

    if not IPFS_PEER:
        return None

    try:
        response = requests.get(f"{IPFS_PEER}/blocks/{cid}", timeout=5)
        if response.status_code == 200:
            block = response.content
            if storage.calculate_cid(block) != cid:
                logger.error("Получен блок с неправильным CID: %s", cid)
                return None
            storage.save_block(block)
            return block
    except requests.RequestException as error:
        logger.warning("Не удалось получить блок у соседа: %s", error)
    return None


def replicate_to_peer(manifest_cid: str, manifest: dict) -> None:
    """Передаёт соседней ноде манифест и все блоки после загрузки файла."""
    if not IPFS_PEER:
        return

    blocks = {}
    for block_cid in manifest["blocks"]:
        block = storage.get_block(block_cid)
        if block is not None:
            blocks[block_cid] = base64.b64encode(block).decode("ascii")

    manifest_path = storage.manifests_dir / manifest_cid
    payload = {
        "manifest_cid": manifest_cid,
        "manifest": base64.b64encode(manifest_path.read_bytes()).decode("ascii"),
        "blocks": blocks,
    }
    try:
        response = requests.post(
            f"{IPFS_PEER}/internal/replicate", json=payload, timeout=15
        )
        response.raise_for_status()
        logger.info("Файл %s передан соседней ноде", manifest_cid)
    except requests.RequestException as error:
        # Основная загрузка остаётся успешной, даже если сосед временно недоступен.
        logger.warning("Не удалось выполнить репликацию: %s", error)


@app.get("/")
def health():
    return {"status": "ok"}


@app.put("/files")
async def upload_file(file: UploadFile = File(...)):
    content = await file.read()
    chunks = storage.split_into_chunks(content)
    block_cids = [storage.save_block(chunk) for chunk in chunks]

    manifest = {
        "filename": file.filename or "uploaded_file",
        "size": len(content),
        "chunk_size": CHUNK_SIZE,
        "blocks": block_cids,
    }
    manifest_cid = storage.save_manifest(manifest)
    replicate_to_peer(manifest_cid, manifest)

    return {"cid": manifest_cid, "filename": manifest["filename"], "size": len(content)}


@app.get("/manifests/{cid}")
def get_manifest(cid: str):
    manifest = storage.get_manifest(cid)
    if manifest is None:
        raise HTTPException(status_code=404, detail="Манифест не найден")
    return manifest


@app.get("/blocks/{cid}")
def get_block(cid: str):
    block = get_block_with_replication(cid)
    if block is None:
        raise HTTPException(status_code=404, detail="Блок не найден")
    return Response(content=block, media_type="application/octet-stream")


@app.get("/files/{cid}")
def download_file(cid: str):
    manifest = storage.get_manifest(cid)
    if manifest is None:
        raise HTTPException(status_code=404, detail="Манифест не найден")

    try:
        content = storage.build_file(manifest, get_block_with_replication)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))

    filename = manifest.get("filename", "downloaded_file")
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/internal/replicate")
def receive_replica(payload: dict):
    """Внутренний endpoint для приёма копии от соседней ноды."""
    try:
        manifest_cid = payload["manifest_cid"]
        manifest_bytes = base64.b64decode(payload["manifest"])
        storage.save_manifest_bytes(manifest_cid, manifest_bytes)

        for cid, encoded_block in payload["blocks"].items():
            block = base64.b64decode(encoded_block)
            if storage.calculate_cid(block) != cid:
                raise ValueError(f"Неверный CID блока {cid}")
            storage.save_block(block)
    except (KeyError, ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error))

    return {"status": "replicated", "cid": manifest_cid}
