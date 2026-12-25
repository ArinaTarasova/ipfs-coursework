import subprocess
import time
import requests


NODE_1 = "http://localhost:8001"
NODE_2 = "http://localhost:8002"
CONTAINER_1 = "ipfs-node-1"


def wait_for_node(url, attempts=30):
    for _ in range(attempts):
        try:
            if requests.get(url + "/", timeout=2).ok:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise RuntimeError(f"Нода {url} не запустилась")


def main():
    print("Запускаю контейнеры...")
    subprocess.run(["docker", "compose", "up", "-d", "--build"], check=True)

    wait_for_node(NODE_1)
    wait_for_node(NODE_2)

    original = b"Integration test: replicated file content. " * 100
    response = requests.put(
        NODE_1 + "/files",
        files={"file": ("integration.txt", original, "text/plain")},
        timeout=20,
    )
    response.raise_for_status()
    cid = response.json()["cid"]
    print("Файл загружен на первую ноду. CID:", cid)

    # Даем второй ноде время принять копию файла.
    time.sleep(2)

    print("Останавливаю первую ноду...")
    subprocess.run(["docker", "stop", CONTAINER_1], check=True)

    print("Скачиваю файл со второй ноды...")
    downloaded = requests.get(NODE_2 + f"/files/{cid}", timeout=20)
    downloaded.raise_for_status()

    if downloaded.content != original:
        raise AssertionError("Содержимое скачанного файла отличается от оригинала")

    print("Интеграционный тест пройден: файл успешно получен со второй ноды.")


if __name__ == "__main__":
    main()
