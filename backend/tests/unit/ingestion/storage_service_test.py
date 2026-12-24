
from pathlib import Path

import pytest

from app.ingestion import storage_service


def test_save_document_creates_file(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "STORAGE_DIR", tmp_path)

    content = b"sample pdf content"

    result = storage_service.save_document(content)

    assert result.startswith("documents/")
    assert result.endswith(".pdf")

    saved_file = tmp_path / Path(result).name

    assert saved_file.exists()
    assert saved_file.read_bytes() == content


def test_save_document_creates_storage_directory(tmp_path, monkeypatch):
    storage_dir = tmp_path / "documents"
    monkeypatch.setattr(storage_service, "STORAGE_DIR", storage_dir)

    result = storage_service.save_document(b"pdf data")

    assert storage_dir.is_dir()
    assert (storage_dir / Path(result).name).exists()


def test_save_document_removes_temporary_file_after_rename_failure(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(storage_service, "STORAGE_DIR", tmp_path)

    def fail_replace(self, target):
        raise OSError("Simulated rename failure")

    monkeypatch.setattr(Path, "replace", fail_replace)

    with pytest.raises(OSError, match="Simulated rename failure"):
        storage_service.save_document(b"pdf data")

    assert list(tmp_path.iterdir()) == []


def test_save_document_uses_unique_filenames(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "STORAGE_DIR", tmp_path)

    first = storage_service.save_document(b"first")
    second = storage_service.save_document(b"second")

    assert first != second
    assert (tmp_path / Path(first).name).exists()
    assert (tmp_path / Path(second).name).exists()


def test_delete_document_removes_existing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "STORAGE_DIR", tmp_path)

    file_path = tmp_path / "sample.pdf"
    file_path.write_bytes(b"pdf data")

    storage_service.delete_document("documents/sample.pdf")

    assert not file_path.exists()


def test_delete_document_ignores_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "STORAGE_DIR", tmp_path)

    storage_service.delete_document("documents/missing.pdf")

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "storage_path",
    [
        "",
        ".",
        "..",
        "documents/sample.txt",
        "documents/sample.PDF",
        "documents/",
    ],
)
def test_delete_document_rejects_invalid_paths(
    tmp_path, monkeypatch, storage_path
):
    monkeypatch.setattr(storage_service, "STORAGE_DIR", tmp_path)

    with pytest.raises(ValueError, match="Invalid document storage path"):
        storage_service.delete_document(storage_path)


def test_delete_document_does_not_delete_outside_storage(
    tmp_path, monkeypatch
):
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir()

    outside_file = tmp_path / "sample.pdf"
    outside_file.write_bytes(b"important data")

    monkeypatch.setattr(storage_service, "STORAGE_DIR", storage_dir)

    # The supplied path is reduced to its filename.
    # Only storage_dir/sample.pdf can be considered for deletion.
    storage_service.delete_document("../sample.pdf")

    assert outside_file.exists()
