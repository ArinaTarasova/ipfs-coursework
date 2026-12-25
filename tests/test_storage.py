import json

from ipfs_node.storage import FileStorage


def test_split_into_chunks(tmp_path):
    storage = FileStorage(str(tmp_path), chunk_size=4)
    chunks = storage.split_into_chunks(b"abcdefghij")
    assert chunks == [b"abcd", b"efgh", b"ij"]


def test_calculate_cid_is_repeatable(tmp_path):
    storage = FileStorage(str(tmp_path))
    first_cid = storage.calculate_cid(b"hello")
    second_cid = storage.calculate_cid(b"hello")
    assert first_cid == second_cid
    assert first_cid != storage.calculate_cid(b"Hello")


def test_build_file_from_manifest(tmp_path):
    storage = FileStorage(str(tmp_path), chunk_size=3)
    first = storage.save_block(b"abc")
    second = storage.save_block(b"def")
    manifest = {"blocks": [first, second]}
    result = storage.build_file(manifest, storage.get_block)
    assert result == b"abcdef"


def test_manifest_cid_and_content(tmp_path):
    storage = FileStorage(str(tmp_path))
    manifest = {"filename": "a.txt", "size": 3, "blocks": ["abc"]}
    cid = storage.save_manifest(manifest)
    assert storage.get_manifest(cid) == manifest
