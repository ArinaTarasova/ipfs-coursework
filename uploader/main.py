import os
import random
import string

import requests
from fastapi import FastAPI, HTTPException

IPFS_NODE = os.getenv("IPFS_NODE", "http://ipfs-node-1:8000")

app = FastAPI(
    title="Uploader Service",
    description="Создаёт тестовый файл и загружает его в Mini IPFS.",
    version="1.0.0",
)


def generate_file() -> bytes:
    """Создаёт небольшой текстовый файл с произвольным содержимым."""
    alphabet = string.ascii_letters + string.digits + " "
    text = "".join(random.choice(alphabet) for _ in range(2000))
    return ("Файл создан сервисом uploader.\n" + text).encode("utf-8")


@app.get("/")
def health():
    return {"status": "ok"}


@app.post("/upload")
def create_and_upload():
    content = generate_file()
    try:
        response = requests.put(
            f"{IPFS_NODE}/files",
            files={"file": ("generated.txt", content, "text/plain")},
            timeout=30,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        raise HTTPException(status_code=502, detail=f"Ошибка загрузки в IPFS: {error}")

    result = response.json()
    return {
        "message": "Файл создан и загружен",
        "cid": result["cid"],
        "size": len(content),
        "node": IPFS_NODE,
    }
