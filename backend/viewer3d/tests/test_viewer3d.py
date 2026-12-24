import json

import pytest

PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


@pytest.fixture
def assets(tmp_path, settings):
    settings.ASSETS_3D_DIR = tmp_path

    def write(items, files=()):
        (tmp_path / "catalog.json").write_text(json.dumps({"items": items}), encoding="utf-8")
        for name, data in files:
            (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / name).write_bytes(data)
        return tmp_path

    return write


def test_image_and_model_are_shown_without_code_change(client, assets):
    assets(
        [
            {"id": "virus-illustration", "title": "Virus illustration", "type": "image", "file": "virus.png"},
            {"id": "cow", "title": "Cow model", "type": "model", "file": "models/cow.glb"},
        ],
        [("virus.png", PNG_1PX), ("models/cow.glb", b"glTF-fake")],
    )
    html = client.get("/3d/").content.decode()
    assert "Virus illustration" in html and 'src="/3d/files/virus.png"' in html
    assert "zoom-open" in html
    assert "<model-viewer" in html and 'src="/3d/files/models/cow.glb"' in html
    assert "camera-controls" in html

    resp = client.get("/3d/files/virus.png")
    assert resp.status_code == 200 and resp["Content-Type"] == "image/png"
    assert resp["X-Content-Type-Options"] == "nosniff"
    assert client.get("/3d/files/models/cow.glb")["Content-Type"] == "model/gltf-binary"


def test_missing_file_is_reported_not_an_error(client, assets):
    assets([{"id": "virus-illustration", "title": "Virus", "type": "image", "file": "virus-illustration.png"}])
    resp = client.get("/3d/")
    assert resp.status_code == 200
    assert "File missing" in resp.content.decode()
    assert client.get("/3d/files/virus-illustration.png").status_code == 404


def test_only_catalog_files_are_served(client, assets):
    root = assets([], [("secret.txt", b"not listed")])
    (root.parent / "outside.png").write_bytes(PNG_1PX)
    assert client.get("/3d/files/secret.txt").status_code == 404
    assert client.get("/3d/files/catalog.json").status_code == 404
    assert client.get("/3d/files/../outside.png").status_code == 404


def test_invalid_entries_are_listed_and_skipped(client, assets):
    assets(
        [
            {"id": "ok", "title": "Fine", "type": "image", "file": "a.png"},
            {"id": "BAD ID", "title": "x", "type": "image", "file": "b.png"},
            {"id": "escape", "title": "x", "type": "image", "file": "../c.png"},
            {"id": "wrongext", "title": "x", "type": "model", "file": "d.png"},
            {"id": "notype", "title": "x", "file": "e.png"},
        ],
        [("a.png", PNG_1PX)],
    )
    html = client.get("/3d/").content.decode()
    assert "Fine" in html
    assert html.count("<li>") >= 4  # four problems listed
    assert "catalog.json problems" in html


def test_svg_served_with_restrictive_policy(client, assets):
    assets([{"id": "s", "title": "S", "type": "image", "file": "s.svg"}],
           [("s.svg", b'<svg xmlns="http://www.w3.org/2000/svg"/>')])
    resp = client.get("/3d/files/s.svg")
    assert "sandbox" in resp["Content-Security-Policy"]


def test_broken_catalog_json(client, settings, tmp_path):
    settings.ASSETS_3D_DIR = tmp_path
    (tmp_path / "catalog.json").write_text("{not json", encoding="utf-8")
    resp = client.get("/3d/")
    assert resp.status_code == 200 and "not valid JSON" in resp.content.decode()


def test_real_repository_catalog_lists_virus_illustration(client):
    html = client.get("/3d/").content.decode()
    assert "Foot-and-mouth disease virus" in html
    assert "/3d/files/virus-illustration.jpg" in html  # file present, not "file missing"
    response = client.get("/3d/files/virus-illustration.jpg")
    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"


def test_real_repository_catalog_serves_fmdv_capsid_model(client):
    html = client.get("/3d/").content.decode()
    assert "/3d/files/fmdv-capsid.glb" in html
    response = client.get("/3d/files/fmdv-capsid.glb")
    assert response.status_code == 200
    assert response["Content-Type"] == "model/gltf-binary"
    head = b"".join(response.streaming_content)[:4] if response.streaming else response.content[:4]
    assert head == b"glTF"
