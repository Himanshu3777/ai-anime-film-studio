import json
import structlog
from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..adapters import provider_registry, TextGenerationAdapter, GenerationResult
from ..models.project import Project, Character, Scene, SceneCharacter, Dialogue, EmotionType, ProjectStatus
from ..schemas.project import StoryGenerationRequest, StoryGenerationResponse, SceneCreate, CharacterCreate, DialogueCreate
from ..core.config import settings

logger = structlog.get_logger()

def _parse_story_json(raw: str) -> dict:
    """Parse LLM JSON, tolerating markdown fences and surrounding text."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]
    return json.loads(text)



STORY_SYSTEM_PROMPT = """You are a master anime storyteller specializing in romantic Hindi anime films.
Create cinematic, emotionally resonant stories with deep character development.

RULES:
1. All dialogue MUST be in natural Hindi (Devanagari script)
2. Characters: Aira (21F) and Arjun (23M) - maintain their established personalities
3. Scene structure: Visual description, camera direction, lighting, prompts for image/video/audio generation
4. Each scene 8-10 seconds, total duration as specified
5. Emotions (use exactly these values): neutral, happy, sad, angry, surprised, fearful, disgusted, romantic, determined, hopeful, desperate, crying, smiling_through_tears
6. Camera: cinematic movements (slow zoom, pan, close-up, pullback, dolly, tilt)
7. Lighting: sunset, golden hour, soft cinematic, dramatic, natural
8. Return valid JSON only"""

LONG_STORY_SYSTEM_PROMPT = """You are a master anime storyteller creating EXTENDED cinematic anime films (5-30 minutes).
Generate detailed, multi-act stories with character arcs, subplots, and emotional depth.

RULES:
1. All dialogue MUST be in natural Hindi (Devanagari script)
2. Structure: 3-Act structure (Setup → Confrontation → Resolution)
3. Scene duration: 8-12 seconds each
4. Acts separated by major plot points
5. Character development across acts
6. Subplots that resolve in final act
7. Visual continuity: consistent locations, lighting progression
8. Return valid JSON with acts array"""

SCENE_GENERATION_PROMPT = """Generate a complete anime episode script for "Aakhri Mulaqat - The Last Promise"

Story: Aira and Arjun have been best friends for years and secretly love each other. One evening, Arjun discovers Aira is leaving the city without telling him. He rushes to the railway station. Aira stands near the train with tears. Arjun asks why she's leaving. Aira explains her family is moving. Arjun expresses his love. Aira reveals she loves him too. Train starts moving. They promise distance won't end their relationship. Emotional cinematic ending.

Format as JSON with:
- title: string
- description: string
- genre: string
- target_duration: number
- scenes: array of objects with:
  - scene_number: int
  - start_time: float
  - end_time: float
  - duration: float
  - visual_description: string
  - camera_direction: string
  - lighting: string
  - background_prompt: string
  - image_prompt: string
  - video_prompt: string
  - audio_prompt: string
  - lip_sync_instructions: string
  - characters: array of {character_name, position, action, expression}
  - dialogues: array of {character_name, text_hindi, emotion, start_time, end_time}

Characters:
- Aira: 21F, long silky black hair, large expressive brown eyes, elegant, modern fashionable, soft emotional Hindi voice
- Arjun: 23M, black slightly messy hair, deep brown eyes, casual modern, warm emotional Hindi voice

Return ONLY valid JSON."""

LONG_STORY_PROMPT_TEMPLATE = """Create an EXTENDED anime film script based on this concept: {story_concept}

Genre: {genre}
Target Duration: {target_duration} seconds ({target_minutes:.1f} minutes)
Style: {style}
Language: {language}

Characters:
{characters_json}

REQUIREMENTS:
- 3-Act Structure:
  ACT 1 (Setup): ~25% - Introduction, world-building, inciting incident
  ACT 2 (Confrontation): ~50% - Rising action, conflicts, character development, midpoint twist
  ACT 3 (Resolution): ~25% - Climax, falling action, emotional resolution
  
- Scene Count: {estimated_scenes} scenes (~{avg_scene_duration}s each)
- Each scene: 8-12 seconds
- All dialogue in {language} (Devanagari script)
- Cinematic anime style with detailed prompts
- Character-consistent descriptions across all scenes
- Emotional depth with varied emotions per act
- Visual continuity: track locations, time of day, lighting changes
- Subplots that resolve in Act 3
- Return ONLY valid JSON with this structure:
{{
  "title": "...",
  "description": "...",
  "genre": "...",
  "target_duration": {target_duration},
  "acts": [
    {{"act_number": 1, "title": "...", "scenes": [...]}},
    {{"act_number": 2, "title": "...", "scenes": [...]}},
    {{"act_number": 3, "title": "...", "scenes": [...]}}
  ]
}}
"""


class StoryService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.llm_adapter: Optional[TextGenerationAdapter] = None
    
    def _get_llm(self) -> TextGenerationAdapter:
        if self.llm_adapter is None:
            provider_name = settings.DEFAULT_LLM_PROVIDER
            adapter = provider_registry.get_text_generator(provider_name)
            if adapter is None:
                raise ValueError(f"LLM provider '{provider_name}' not configured")
            self.llm_adapter = adapter
        return self.llm_adapter
    
    async def generate_story(self, request: StoryGenerationRequest) -> StoryGenerationResponse:
        llm = self._get_llm()
        
        if request.story_concept.lower().strip() in ["aakhri mulaqat", "last promise", "sample", "default"]:
            prompt = SCENE_GENERATION_PROMPT
        else:
            prompt = f"""Create an anime episode script based on this concept: {request.story_concept}
            
Genre: {request.genre}
Target Duration: {request.target_duration} seconds
Style: {request.style}
Language: {request.language}

Characters:
{json.dumps([c.model_dump() for c in request.characters], ensure_ascii=False, indent=2)}

Requirements:
- All dialogue in {request.language} (Devanagari)
- Cinematic anime style
- Scene breakdown with visual, camera, lighting, prompts
- Character-consistent descriptions
- Emotional depth
- Return valid JSON only"""
        
        result = await llm.generate_story(
            prompt=prompt,
            system_prompt=STORY_SYSTEM_PROMPT,
            temperature=0.7,
            max_tokens=8000
        )
        
        if not result.success:
            raise Exception(f"Story generation failed: {result.error}")
        
        try:
            story_data = _parse_story_json(result.data)
        except json.JSONDecodeError as e:
            logger.error("story_json_parse_failed", error=str(e), raw=result.data[:500])
            raise Exception(f"Failed to parse story JSON: {e}")
        
        return StoryGenerationResponse(
            project_id=UUID("00000000-0000-0000-0000-000000000000"),
            title=story_data.get("title", "Untitled"),
            description=story_data.get("description", ""),
            scenes=[SceneCreate(**s) for s in story_data.get("scenes", [])],
            characters=[CharacterCreate(**c) for c in story_data.get("characters", [])],
            estimated_duration=story_data.get("target_duration", request.target_duration)
        )
    
    async def create_project_from_story(self, story: StoryGenerationResponse) -> Project:
        project = Project(
            title=story.title,
            description=story.description,
            genre="Romantic Drama",
            language="Hindi",
            target_duration=story.estimated_duration,
            aspect_ratio="9:16",
            resolution_width=1080,
            resolution_height=1920,
            style="cinematic japanese anime",
            status=ProjectStatus.DRAFT
        )
        
        self.db.add(project)
        await self.db.flush()
        
        for char_data in story.characters:
            character = Character(
                project_id=project.id,
                name=char_data.name,
                age=char_data.age,
                gender=char_data.gender,
                description=char_data.description,
                personality=char_data.personality,
                voice_profile=char_data.voice_profile,
                clothing=char_data.clothing,
                consistent_features=char_data.consistent_features
            )
            self.db.add(character)
        
        await self.db.flush()
        
        characters = await self.db.execute(
            select(Character).where(Character.project_id == project.id)
        )
        char_map = {c.name: c for c in characters.scalars().all()}
        
        for scene_data in story.scenes:
            scene = Scene(
                project_id=project.id,
                scene_number=scene_data.scene_number,
                start_time=scene_data.start_time,
                end_time=scene_data.end_time,
                duration=scene_data.duration,
                visual_description=scene_data.visual_description,
                camera_direction=scene_data.camera_direction,
                lighting=scene_data.lighting,
                background_prompt=scene_data.background_prompt,
                image_prompt=scene_data.image_prompt,
                video_prompt=scene_data.video_prompt,
                audio_prompt=scene_data.audio_prompt,
                lip_sync_instructions=scene_data.lip_sync_instructions
            )
            self.db.add(scene)
            await self.db.flush()
            
            for sc_char in scene_data.characters:
                if sc_char.character_name in char_map:
                    scene_char = SceneCharacter(
                        scene_id=scene.id,
                        character_id=char_map[sc_char.character_name].id,
                        position=sc_char.position,
                        action=sc_char.action,
                        expression=sc_char.expression
                    )
                    self.db.add(scene_char)
            
            for dialogue in scene_data.dialogues:
                if dialogue.character_name in char_map:
                    dlg = Dialogue(
                        scene_id=scene.id,
                        character_id=char_map[dialogue.character_name].id,
                        character_name=dialogue.character_name,
                        text_hindi=dialogue.text_hindi,
                        text_romanized=dialogue.text_romanized,
                        emotion=EmotionType(dialogue.emotion) if isinstance(dialogue.emotion, str) else dialogue.emotion,
                        start_time=dialogue.start_time,
                        end_time=dialogue.end_time
                    )
                    self.db.add(dlg)
        
        await self.db.commit()
        await self.db.refresh(project)
        
        return project
    
    async def generate_long_story(self, request: StoryGenerationRequest) -> StoryGenerationResponse:
        """Generate extended story with 3-act structure for long videos"""
        llm = self._get_llm()
        
        target_minutes = request.target_duration / 60
        estimated_scenes = max(12, request.target_duration // 10)
        avg_scene_duration = request.target_duration / estimated_scenes
        
        characters_json = json.dumps(
            [c.model_dump() for c in request.characters], 
            ensure_ascii=False, indent=2
        )
        
        prompt = LONG_STORY_PROMPT_TEMPLATE.format(
            story_concept=request.story_concept,
            genre=request.genre,
            target_duration=request.target_duration,
            target_minutes=target_minutes,
            style=request.style,
            language=request.language,
            characters_json=characters_json,
            estimated_scenes=estimated_scenes,
            avg_scene_duration=round(avg_scene_duration, 1)
        )
        
        result = await llm.generate_story(
            prompt=prompt,
            system_prompt=LONG_STORY_SYSTEM_PROMPT,
            temperature=0.8,
            max_tokens=16000
        )
        
        if not result.success:
            raise Exception(f"Long story generation failed: {result.error}")
        
        try:
            story_data = _parse_story_json(result.data)
        except json.JSONDecodeError as e:
            logger.error("long_story_json_parse_failed", error=str(e), raw=result.data[:500])
            raise Exception(f"Failed to parse long story JSON: {e}")
        
        # Flatten acts into scenes
        all_scenes = []
        scene_number = 1
        current_time = 0.0
        
        for act in story_data.get("acts", []):
            for scene_data in act.get("scenes", []):
                scene_data["scene_number"] = scene_number
                scene_data["start_time"] = current_time
                scene_data["end_time"] = current_time + scene_data.get("duration", 10)
                current_time = scene_data["end_time"]
                scene_data["act_number"] = act.get("act_number", 1)
                all_scenes.append(SceneCreate(**scene_data))
                scene_number += 1
        
        return StoryGenerationResponse(
            project_id=UUID("00000000-0000-0000-0000-000000000000"),
            title=story_data.get("title", "Untitled"),
            description=story_data.get("description", ""),
            scenes=all_scenes,
            characters=[CharacterCreate(**c) for c in story_data.get("characters", [])],
            estimated_duration=story_data.get("target_duration", request.target_duration)
        )
    
    async def get_project(self, project_id: UUID) -> Optional[Project]:
        result = await self.db.execute(
            select(Project).where(Project.id == project_id)
        )
        return result.scalar_one_or_none()
    
    async def update_project_status(self, project_id: UUID, status: ProjectStatus):
        project = await self.get_project(project_id)
        if project:
            project.status = status
            await self.db.commit()