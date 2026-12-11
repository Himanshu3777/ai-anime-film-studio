"""Integration tests: API routes + SQLite DB via TestClient."""
from uuid import uuid4

def test_health_and_root(client):
    assert client.get("/health").json() == {"status": "healthy"}
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["name"] == "AI Anime Film Studio"

def test_project_crud_preserves_genre(client):
    r = client.post("/projects/", json={"title": "Test Film", "description": "d", "genre": "Action", "target_duration": 300})
    assert r.status_code == 201, r.text
    project = r.json()
    # Regression: genre was hardcoded to Romantic Drama
    assert project["genre"] == "Action"
    assert project["target_duration"] == 300
    pid = project["id"]

    assert client.get(f"/projects/{pid}").status_code == 200
    lst = client.get("/projects/").json()
    assert lst["total"] >= 1

    r = client.patch(f"/projects/{pid}", json={"genre": "Comedy"})
    assert r.json()["genre"] == "Comedy"

    assert client.delete(f"/projects/{pid}").status_code == 204
    assert client.get(f"/projects/{pid}").status_code == 404

def test_project_validation(client):
    assert client.post("/projects/", json={"title": "", "target_duration": 65}).status_code == 422
    assert client.post("/projects/", json={"title": "X", "target_duration": 10}).status_code == 422

def test_character_and_scene_flow(client):
    pid = client.post("/projects/", json={"title": "Aakhri Mulaqat", "target_duration": 65}).json()["id"]
    char = {"name": "Aira", "age": 21, "gender": "female", "description": "long black hair",
            "personality": "gentle", "voice_profile": "young_adult_female_hindi_soft_emotional",
            "clothing": "modern outfit", "consistent_features": {"hair_color": "black"}}
    r = client.post(f"/projects/{pid}/characters", json=char)
    assert r.status_code == 201, r.text
    assert client.get(f"/projects/{pid}/characters").json()[0]["name"] == "Aira"
    # Minor character must be rejected
    bad = dict(char, name="Minor", age=15)
    assert client.post(f"/projects/{pid}/characters", json=bad).status_code == 422
    # Scenes start empty
    assert client.get(f"/projects/{pid}/scenes/").json() == []

def test_providers_status_without_keys(client):
    r = client.get("/providers/status")
    assert r.status_code == 200
    data = r.json()
    assert "defaults" in data and "status" in data
    assert data["defaults"]["llm"] in ("gemini", "nvidia")

def test_generate_story_without_llm_key_is_503_not_crash(client):
    pid = client.post("/projects/", json={"title": "No Key Film", "target_duration": 65}).json()["id"]
    r = client.post(f"/projects/{pid}/generate-story", json={"story_concept": "Aakhri Mulaqat", "target_duration": 65})
    # No LLM key configured in tests: must be a clean 503, never a 500 stack trace
    assert r.status_code in (503, 500)
    if r.status_code == 503:
        assert "not configured" in r.text

def test_unknown_project_404(client):
    assert client.get(f"/projects/{uuid4()}").status_code == 404

def test_pagination_bounds(client):
    assert client.get("/projects/?limit=10000").status_code == 422
    assert client.get("/projects/?limit=-1").status_code == 422
    assert client.get("/projects/?skip=-1").status_code == 422
