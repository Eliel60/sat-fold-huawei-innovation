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
    html = client.get("/3d/virus/").content.decode()
    assert "Virus illustration" in html and 'src="/3d/files/virus.png?v=' in html
    assert "zoom-open" in html
    assert "<model-viewer" in html and 'src="/3d/files/models/cow.glb?v=' in html
    assert "camera-controls" in html

    resp = client.get("/3d/files/virus.png")
    assert resp.status_code == 200 and resp["Content-Type"] == "image/png"
    assert resp["X-Content-Type-Options"] == "nosniff"
    assert client.get("/3d/files/models/cow.glb")["Content-Type"] == "model/gltf-binary"


def test_missing_file_is_reported_not_an_error(client, assets):
    assets([{"id": "virus-illustration", "title": "Virus", "type": "image", "file": "virus-illustration.png"}])
    resp = client.get("/3d/virus/")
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
    html = client.get("/3d/virus/").content.decode()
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
    resp = client.get("/3d/virus/")
    assert resp.status_code == 200 and "not valid JSON" in resp.content.decode()


def test_real_repository_catalog_shows_only_the_capsid(client):
    html = client.get("/3d/virus/").content.decode()
    assert "Foot-and-mouth disease virus" in html
    assert "Illustrations and other models" not in html  # no gallery below the viewer
    assert "virus-illustration.jpg" not in html
    assert client.get("/3d/files/virus-illustration.jpg").status_code == 404  # not listed


def test_real_repository_catalog_serves_fmdv_capsid_model(client):
    html = client.get("/3d/virus/").content.decode()
    assert "/3d/files/fmdv-capsid.glb" in html
    response = client.get("/3d/files/fmdv-capsid.glb")
    assert response.status_code == 200
    assert response["Content-Type"] == "model/gltf-binary"
    head = b"".join(response.streaming_content)[:4] if response.streaming else response.content[:4]
    assert head == b"glTF"


DETAILS = {
    "facts": [["Source", "PDB 1BBT"]],
    "parts": [{"material": "VP1", "label": "VP1", "color": "#4a8fe0", "role": "Outer protein"}],
    "variants": [
        {"id": "full", "label": "Full capsid", "file": "cap.glb",
         "hotspots": [{"id": "fivefold", "label": "5-fold axis", "text": "Five VP1 meet",
                       "position": [0.1, 0.2, 1.4], "normal": [0, 0, 1]},
                      {"id": "bad", "label": "no position"}]},
        {"id": "cutaway", "label": "Cut-away", "file": "cap-cut.glb", "hotspots": []},
    ],
}


def test_featured_model_with_details_variants_and_labels(client, assets):
    assets(
        [{"id": "capsid", "title": "Capsid", "type": "model", "file": "cap.glb",
          "details": "cap.details.json"}],
        [("cap.glb", b"glTF-full"), ("cap-cut.glb", b"glTF-cut"),
         ("cap.details.json", json.dumps(DETAILS).encode())],
    )
    html = client.get("/3d/virus/").content.decode()
    assert 'id="mv"' in html and "structure-viewer.js" in html
    assert 'data-src="/3d/files/cap-cut.glb?v=' in html  # view switch
    assert 'data-position="0.1m 0.2m 1.4m"' in html and "5-fold axis" in html
    assert "no position" not in html  # invalid hotspot skipped
    assert 'data-material="VP1"' in html and "PDB 1BBT" in html
    assert b"".join(client.get("/3d/files/cap-cut.glb").streaming_content) == b"glTF-cut"  # variant served
    assert client.get("/3d/files/cap.details.json").status_code == 404  # not a listed file


def test_bad_details_file_is_reported(client, assets):
    assets(
        [{"id": "capsid", "title": "Capsid", "type": "model", "file": "cap.glb",
          "details": "../secret.json"}],
        [("cap.glb", b"glTF-full")],
    )
    html = client.get("/3d/virus/").content.decode()
    assert "details must be a .json path inside assets/3d/" in html
    assert 'src="/3d/files/cap.glb?v=' in html  # still shown, in the gallery


def test_real_capsid_details(client):
    html = client.get("/3d/virus/").content.decode()
    assert "fmdv-capsid-cutaway.glb" in html
    for label in ("5-fold axis", "3-fold axis", "2-fold axis", "VP1 G-H loop", "VP4"):
        assert label in html
    assert client.get("/3d/files/fmdv-capsid-cutaway.glb")["Content-Type"] == "model/gltf-binary"


def test_malformed_details_structure_and_single_variant_model(client, assets):
    assets(
        [{"id": "bad", "title": "Bad", "type": "model", "file": "a.glb", "details": "bad.json"}],
        [("a.glb", b"glTF-a"), ("bad.json", b'["not-an-object"]')],
    )
    resp = client.get("/3d/virus/")
    assert resp.status_code == 200
    assert "must be a JSON object" in resp.content.decode()

    single = {
        "parts": [{"material": "VP1", "color": "red; background:url(x)"}],
        "variants": [{"id": "main", "label": "Main", "file": "a.glb",
                      "hotspots": [{"id": "pt", "label": "Point", "position": [0, 0, 1], "normal": [0, 0, 1]}]}],
    }
    assets(
        [{"id": "solo", "title": "Solo", "type": "model", "file": "a.glb", "details": "solo.json"}],
        [("a.glb", b"glTF-a"), ("solo.json", json.dumps(single).encode())],
    )
    html = client.get("/3d/virus/").content.decode()
    assert 'data-model-id="solo"' in html and 'data-variant="main"' in html
    assert "--c: #888888" in html and "url(x)" not in html
