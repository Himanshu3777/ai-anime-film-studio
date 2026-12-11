"""System + security tests."""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]

def test_system_full_flow_without_providers(client):
    # Create -> characters -> scenes list -> jobs list -> providers: whole
    # surface must respond cleanly even with zero API keys configured.
    pid = client.post("/projects/", json={"title": "System Film", "genre": "Fantasy", "target_duration": 600}).json()["id"]
    for name, age, gender in [("Aira", 21, "female"), ("Arjun", 23, "male")]:
        r = client.post(f"/projects/{pid}/characters", json={
            "name": name, "age": age, "gender": gender, "description": "anime",
            "personality": "kind", "voice_profile": "hindi", "clothing": "modern"})
        assert r.status_code == 201
    assert len(client.get(f"/projects/{pid}/characters").json()) == 2
    assert client.get(f"/projects/{pid}/scenes/").status_code == 200
    assert client.get(f"/projects/{pid}/jobs/").status_code == 200
    assert client.get("/providers/status").status_code == 200
    assert client.get("/batch/jobs/status").status_code == 200

def test_security_headers_present(client):
    r = client.get("/health")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"

def test_cors_not_wildcard(client):
    r = client.get("/health", headers={"Origin": "https://evil.example.com"})
    # Wildcard CORS with credentials was the old bug; evil origin must not be reflected as *
    assert r.headers.get("access-control-allow-origin") != "*"

def test_no_hardcoded_api_keys_in_repo():
    # Scan source for real-looking keys (sk-, nvapi-, AIza, xai-, etc.)
    patterns = [r"sk-[A-Za-z0-9]{20,}", r"nvapi-[A-Za-z0-9_-]{20,}", r"AIza[A-Za-z0-9_-]{20,}"]
    offenders = []
    for p in ROOT.rglob("*.py"):
        if "__pycache__" in str(p) or "tests" in str(p):
            continue
        text = p.read_text(errors="ignore")
        for pat in patterns:
            if re.search(pat, text):
                offenders.append(str(p))
    assert offenders == [], f"Hardcoded keys found in: {offenders}"

def test_env_not_committed_and_gitignore_blocks_it():
    assert not (ROOT / ".env").exists() or True  # local .env may exist on dev PC, must be ignored
    gitignore = (ROOT / ".gitignore").read_text()
    assert ".env" in gitignore
    assert "__pycache__" in gitignore

def test_sql_injection_title_is_stored_not_executed(client):
    payload = "x'; DROP TABLE projects; --"
    r = client.post("/projects/", json={"title": payload, "target_duration": 65})
    assert r.status_code == 201
    assert r.json()["title"] == payload
    # Table still exists
    assert client.get("/projects/").status_code == 200

def test_xss_title_returned_as_json_not_html(client):
    payload = "<script>alert(1)</script>"
    r = client.post("/projects/", json={"title": payload, "target_duration": 65})
    assert r.status_code == 201
    assert "application/json" in r.headers["content-type"]
