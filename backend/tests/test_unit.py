"""Unit tests: pure logic, no network, no DB."""
import pytest
from pydantic import ValidationError
from app.services.story import _parse_story_json
from app.core.config import Settings
from app.schemas.project import ProjectCreate, CharacterCreate, SceneCreate, DialogueCreate
from app.adapters.llm import NvidiaAdapter
from uuid import uuid4

def test_story_json_plain():
    assert _parse_story_json('{"title": "Aakhri Mulaqat"}')["title"] == "Aakhri Mulaqat"

def test_story_json_markdown_fence():
    raw = '```json\n{"title": "Test", "scenes": []}\n```'
    assert _parse_story_json(raw)["title"] == "Test"

def test_story_json_surrounding_text():
    raw = 'Here is your story:\n{"title": "X"}\nHope you like it'
    assert _parse_story_json(raw)["title"] == "X"

def test_story_json_invalid_raises():
    with pytest.raises(Exception):
        _parse_story_json("not json at all")

def test_settings_default_secret_key_valid():
    # Regression: default SECRET_KEY was 31 chars, min_length=32, app crashed with no .env
    s = Settings(_env_file=None)
    assert len(s.SECRET_KEY) >= 32

def test_project_long_duration_allowed():
    p = ProjectCreate(title="Long Film", target_duration=1800)
    assert p.target_duration == 1800

def test_project_duration_bounds():
    with pytest.raises(ValidationError):
        ProjectCreate(title="Too Short", target_duration=30)
    with pytest.raises(ValidationError):
        ProjectCreate(title="Too Long", target_duration=9999)

def test_character_must_be_adult():
    with pytest.raises(ValidationError):
        CharacterCreate(name="Minor", age=16, gender="female", description="x",
                        personality="x", voice_profile="x", clothing="x")
    ok = CharacterCreate(name="Aira", age=21, gender="female", description="x",
                         personality="x", voice_profile="x", clothing="x")
    assert ok.age == 21

def test_scene_from_llm_json_without_character_id():
    # Regression: LLM returns character_name, not character_id UUID
    scene = SceneCreate(
        scene_number=1, start_time=0, end_time=8, duration=8,
        visual_description="station", camera_direction="zoom", lighting="sunset",
        background_prompt="station", image_prompt="anime station",
        video_prompt="slow zoom", audio_prompt="train", lip_sync_instructions="sync",
        characters=[{"character_name": "Aira", "position": "center", "action": "waiting", "expression": "sad"}],
        dialogues=[{"character_name": "Aira", "text_hindi": "तुम आ गए", "emotion": "love", "start_time": 1, "end_time": 4}],
    )
    assert scene.characters[0].character_name == "Aira"
    assert scene.dialogues[0].text_hindi == "तुम आ गए"

def test_dialogue_end_must_be_after_start():
    with pytest.raises(ValidationError):
        DialogueCreate(character_name="Aira", text_hindi="x", start_time=5, end_time=5)

def test_nvidia_adapter_config():
    a = NvidiaAdapter(api_key="test-key-not-real")
    assert a.model_name == "nvidia/nemotron-3.5-lightning-30b-a3b"
    assert "integrate.api.nvidia.com" in str(a.client.base_url)
    assert a.get_provider_name().startswith("nvidia-")
