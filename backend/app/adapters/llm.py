import json
import httpx
import google.generativeai as genai
from openai import AsyncOpenAI
from anthropic import AsyncAnthropic
from typing import Optional, Dict, Any, List
from .base import TextGenerationAdapter, GenerationResult
import structlog

logger = structlog.get_logger()


class GeminiAdapter(TextGenerationAdapter):
    def __init__(self, api_key: str, model: str = "gemini-2.0-flash-lite", **kwargs):
        super().__init__(api_key, **kwargs)
        genai.configure(api_key=api_key)
        self.model_name = model
        self.model = genai.GenerativeModel(model)
    
    def get_provider_name(self) -> str:
        return f"gemini-{self.model_name}"
    
    async def health_check(self) -> bool:
        try:
            response = await self.model.generate_content_async("Hello")
            return bool(response.text)
        except Exception as e:
            logger.error("gemini_health_check_failed", error=str(e))
            return False
    
    async def generate_story(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4000,
        **kwargs
    ) -> GenerationResult:
        try:
            full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            response = await self.model.generate_content_async(
                full_prompt,
                generation_config=genai.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                )
            )
            return GenerationResult(
                success=True,
                data=response.text,
                metadata={"model": self.model_name, "tokens": len(response.text)}
            )
        except Exception as e:
            logger.error("gemini_story_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def generate_dialogue(
        self,
        scene_context: str,
        character_profiles: List[Dict],
        language: str = "Hindi",
        **kwargs
    ) -> GenerationResult:
        prompt = f"""Generate natural {language} dialogue for this scene:
        
Scene Context: {scene_context}

Characters:
{json.dumps(character_profiles, ensure_ascii=False, indent=2)}

Requirements:
- All dialogue in {language} (Devanagari script)
- Natural, emotional, character-appropriate
- Include emotion for each line
- Match character personalities exactly
- Return JSON format with: character_name, text_hindi, emotion, start_time, end_time"""
        
        return await self.generate_story(prompt, temperature=0.8)


class OpenAIAdapter(TextGenerationAdapter):
    def __init__(self, api_key: str, model: str = "gpt-4o-mini", **kwargs):
        super().__init__(api_key, **kwargs)
        # trust_env=False: broken proxy env vars must not crash adapter init
        self.client = AsyncOpenAI(api_key=api_key, http_client=httpx.AsyncClient(trust_env=False, timeout=60))
        self.model_name = model
    
    def get_provider_name(self) -> str:
        return f"openai-{self.model_name}"
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=10
            )
            return True
        except Exception as e:
            logger.error("openai_health_check_failed", error=str(e))
            return False
    
    async def generate_story(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4000,
        **kwargs
    ) -> GenerationResult:
        try:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return GenerationResult(
                success=True,
                data=response.choices[0].message.content,
                metadata={"model": self.model_name, "usage": response.usage.model_dump() if response.usage else {}}
            )
        except Exception as e:
            logger.error("openai_story_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def generate_dialogue(
        self,
        scene_context: str,
        character_profiles: List[Dict],
        language: str = "Hindi",
        **kwargs
    ) -> GenerationResult:
        prompt = f"""Generate natural {language} dialogue for this scene:
        
Scene Context: {scene_context}

Characters:
{json.dumps(character_profiles, ensure_ascii=False, indent=2)}

Requirements:
- All dialogue in {language} (Devanagari script)
- Natural, emotional, character-appropriate
- Include emotion for each line
- Match character personalities exactly
- Return JSON format with: character_name, text_hindi, emotion, start_time, end_time"""
        
        return await self.generate_story(prompt, temperature=0.8)


class NvidiaAdapter(TextGenerationAdapter):
    """Nvidia NIM via its OpenAI-compatible endpoint.

    Verified 2026-12-11 with custom.nvidia: list-models returns 33 models,
    chat with nvidia/nemotron-3.5-lightning-30b-a3b returns Hindi text.
    Reasoning models spend ~900 tokens on reasoning, so max_tokens must
    stay high (4000) or the reply is cut off with content empty.
    """

    NIM_BASE_URL = "https://integrate.api.nvidia.com/v1"

    def __init__(self, api_key: str, model: str = "nvidia/nemotron-3.5-lightning-30b-a3b", **kwargs):
        super().__init__(api_key, **kwargs)
        self.client = AsyncOpenAI(api_key=api_key, base_url=self.NIM_BASE_URL, http_client=httpx.AsyncClient(trust_env=False, timeout=60))
        self.model_name = model

    def get_provider_name(self) -> str:
        return f"nvidia-{self.model_name}"

    async def health_check(self) -> bool:
        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=4000
            )
            return bool(response.choices[0].message.content)
        except Exception as e:
            logger.error("nvidia_health_check_failed", error=str(e))
            return False

    async def generate_story(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4000,
        **kwargs
    ) -> GenerationResult:
        try:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = response.choices[0].message.content or ""
            return GenerationResult(
                success=True,
                data=content,
                metadata={"model": self.model_name, "usage": response.usage.model_dump() if response.usage else {}}
            )
        except Exception as e:
            logger.error("nvidia_story_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))

    async def generate_dialogue(
        self,
        scene_context: str,
        character_profiles: List[Dict],
        language: str = "Hindi",
        **kwargs
    ) -> GenerationResult:
        prompt = f"""Generate natural {language} dialogue for this scene:

Scene Context: {scene_context}

Characters:
{json.dumps(character_profiles, ensure_ascii=False, indent=2)}

Requirements:
- All dialogue in {language} (Devanagari script)
- Natural, emotional, character-appropriate
- Include emotion for each line
- Match character personalities exactly
- Return JSON format with: character_name, text_hindi, emotion, start_time, end_time"""

        return await self.generate_story(prompt, temperature=0.8)


class AnthropicAdapter(TextGenerationAdapter):
    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-20241022", **kwargs):
        super().__init__(api_key, **kwargs)
        self.client = AsyncAnthropic(api_key=api_key)
        self.model_name = model
    
    def get_provider_name(self) -> str:
        return f"anthropic-{self.model_name}"
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.messages.create(
                model=self.model_name,
                max_tokens=10,
                messages=[{"role": "user", "content": "Hello"}]
            )
            return True
        except Exception as e:
            logger.error("anthropic_health_check_failed", error=str(e))
            return False
    
    async def generate_story(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4000,
        **kwargs
    ) -> GenerationResult:
        try:
            messages = [{"role": "user", "content": prompt}]
            
            response = await self.client.messages.create(
                model=self.model_name,
                messages=messages,
                system=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return GenerationResult(
                success=True,
                data=response.content[0].text,
                metadata={"model": self.model_name, "usage": response.usage.model_dump() if response.usage else {}}
            )
        except Exception as e:
            logger.error("anthropic_story_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def generate_dialogue(
        self,
        scene_context: str,
        character_profiles: List[Dict],
        language: str = "Hindi",
        **kwargs
    ) -> GenerationResult:
        prompt = f"""Generate natural {language} dialogue for this scene:
        
Scene Context: {scene_context}

Characters:
{json.dumps(character_profiles, ensure_ascii=False, indent=2)}

Requirements:
- All dialogue in {language} (Devanagari script)
- Natural, emotional, character-appropriate
- Include emotion for each line
- Match character personalities exactly
- Return JSON format with: character_name, text_hindi, emotion, start_time, end_time"""
        
        return await self.generate_story(prompt, temperature=0.8)