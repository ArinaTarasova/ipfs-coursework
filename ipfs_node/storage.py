import hashlib
import json
from pathlib import Path


class FileStorage:
    """Простое файловое хранилище блоков и манифестов."""

    def __init__(self, storage_dir: str, chunk_size: int = 1024 * 1024):
        self.storage_dir = Path(storage_dir)
        self.blocks_dir = self.storage_dir / "blocks"
        self.manifests_dir = self.storage_dir / "manifests"
        self.blocks_dir.mkdir(parents=True, exist_ok=True)
        self.manifests_dir.mkdir(parents=True, exist_ok=True)
        self.chunk_size = chunk_size

    @staticmethod
    def calculate_cid(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def split_into_chunks(self, data: bytes) -> list[bytes]:
        if not data:
            return [b""]
        return [
            data[index:index + self.chunk_size]
            for index in range(0, len(data), self.chunk_size)
        ]

    def save_block(self, data: bytes) -> str:
        cid = self.calculate_cid(data)
        (self.blocks_dir / cid).write_bytes(data)
        return cid

    def get_block(self, cid: str) -> bytes | None:
        path = self.blocks_dir / cid
        if not path.is_file():
            return None
        return path.read_bytes()

    def save_manifest(self, manifest: dict) -> str:
        content = json.dumps(
            manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        cid = self.calculate_cid(content)
        (self.manifests_dir / cid).write_bytes(content)
        return cid

    def get_manifest(self, cid: str) -> dict | None:
        path = self.manifests_dir / cid
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def save_manifest_bytes(self, cid: str, content: bytes) -> None:
        if self.calculate_cid(content) != cid:
            raise ValueError("CID манифеста не совпадает с его содержимым")
        (self.manifests_dir / cid).write_bytes(content)

    def build_file(self, manifest: dict, get_block) -> bytes:
        result = bytearray()
        for block_cid in manifest["blocks"]:
            block = get_block(block_cid)
            if block is None:
                raise FileNotFoundError(f"Блок {block_cid} не найден")
            result.extend(block)
        return bytes(result)
