import fal_client
import replicate
import httpx
import json
import base64
from typing import Optional, Dict, Any, List
from .base import ImageGenerationAdapter, GenerationResult
import structlog

logger = structlog.get_logger()


class FalImageAdapter(ImageGenerationAdapter):
    def __init__(
        self,
        api_key: str,
        default_model: str = "fal-ai/flux-pro/v1.1",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        fal_client.api_key = api_key
        self.default_model = default_model
    
    def get_provider_name(self) -> str:
        return f"fal-{self.default_model}"
    
    async def health_check(self) -> bool:
        try:
            result = await fal_client.subscribe_async(
                "fal-ai/flux-pro/v1.1",
                arguments={"prompt": "test", "image_size": "square_hd"},
                timeout=30
            )
            return "images" in result
        except Exception as e:
            logger.error("fal_image_health_check_failed", error=str(e))
            return False
    
    def _build_arguments(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1080,
        height: int = 1920,
        reference_images: Optional[List[str]] = None,
        lora_model_id: Optional[str] = None,
        controlnet_images: Optional[List[Dict]] = None,
        seed: Optional[int] = None,
        steps: int = 30,
        guidance_scale: float = 7.5,
        **kwargs
    ) -> Dict[str, Any]:
        aspect_ratio = self._get_aspect_ratio(width, height)
        
        args = {
            "prompt": prompt,
            "negative_prompt": negative_prompt or "blurry, low quality, distorted, ugly, deformed, extra limbs, bad anatomy",
            "aspect_ratio": aspect_ratio,
            "num_inference_steps": steps,
            "guidance_scale": guidance_scale,
        }
        
        if seed is not None:
            args["seed"] = seed
        
        if reference_images:
            args["image_url"] = reference_images[0] if len(reference_images) == 1 else reference_images
        
        if lora_model_id:
            args["loras"] = [{"path": lora_model_id, "scale": 1.0}]
        
        if controlnet_images:
            args["controlnet"] = controlnet_images
        
        args.update(kwargs)
        return args
    
    def _get_aspect_ratio(self, width: int, height: int) -> str:
        ratio = width / height
        if abs(ratio - 9/16) < 0.02:
            return "9:16"
        elif abs(ratio - 16/9) < 0.02:
            return "16:9"
        elif abs(ratio - 1) < 0.02:
            return "1:1"
        elif abs(ratio - 4/5) < 0.02:
            return "4:5"
        elif abs(ratio - 3/4) < 0.02:
            return "3:4"
        return "custom"
    
    async def generate_image(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1080,
        height: int = 1920,
        reference_images: Optional[List[str]] = None,
        lora_model_id: Optional[str] = None,
        controlnet_images: Optional[List[Dict]] = None,
        seed: Optional[int] = None,
        steps: int = 30,
        guidance_scale: float = 7.5,
        **kwargs
    ) -> GenerationResult:
        try:
            args = self._build_arguments(
                prompt, negative_prompt, width, height,
                reference_images, lora_model_id, controlnet_images,
                seed, steps, guidance_scale, **kwargs
            )
            
            result = await fal_client.subscribe_async(
                self.default_model,
                arguments=args,
                timeout=120
            )
            
            images = result.get("images", [])
            if images:
                return GenerationResult(
                    success=True,
                    data=images[0].get("url"),
                    metadata={"model": self.default_model, "images": images, "seed": result.get("seed")}
                )
            return GenerationResult(success=False, error="No images returned")
        except Exception as e:
            logger.error("fal_image_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def generate_character_references(
        self,
        character_description: str,
        num_images: int = 5,
        **kwargs
    ) -> GenerationResult:
        try:
            prompts = [
                f"Character reference sheet, {character_description}, front view, neutral expression, full body, anime style, high quality",
                f"Character reference sheet, {character_description}, 3/4 view, slight smile, anime style, high quality",
                f"Character reference sheet, {character_description}, profile view, neutral, anime style, high quality",
                f"Character reference sheet, {character_description}, close-up face, emotional expression, anime style, high quality",
                f"Character reference sheet, {character_description}, back view, hair detail, anime style, high quality",
            ][:num_images]
            
            results = []
            for i, prompt in enumerate(prompts):
                result = await self.generate_image(
                    prompt=prompt,
                    width=1024,
                    height=1536,
                    seed=kwargs.get("base_seed", 42) + i,
                    **kwargs
                )
                if result.success:
                    results.append(result.data)
            
            return GenerationResult(
                success=len(results) > 0,
                data=results,
                metadata={"count": len(results)}
            )
        except Exception as e:
            logger.error("fal_character_references_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def train_lora(
        self,
        character_name: str,
        reference_images: List[str],
        **kwargs
    ) -> GenerationResult:
        try:
            result = await fal_client.subscribe_async(
                "fal-ai/flux-lora-training",
                arguments={
                    "images": reference_images,
                    "trigger_word": character_name.lower().replace(" ", "_"),
                    "steps": kwargs.get("steps", 1000),
                    "learning_rate": kwargs.get("learning_rate", 0.0004),
                },
                timeout=1800
            )
            
            return GenerationResult(
                success=True,
                data=result.get("lora_url"),
                metadata={"lora_id": result.get("lora_id"), "trigger_word": character_name}
            )
        except Exception as e:
            logger.error("fal_lora_training_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))


class ReplicateImageAdapter(ImageGenerationAdapter):
    def __init__(
        self,
        api_token: str,
        default_model: str = "black-forest-labs/flux-dev",
        **kwargs
    ):
        super().__init__(api_token, **kwargs)
        self.client = replicate.Client(api_token=api_token)
        self.default_model = default_model
    
    def get_provider_name(self) -> str:
        return f"replicate-{self.default_model}"
    
    async def health_check(self) -> bool:
        try:
            output = await self.client.async_run(
                self.default_model,
                input={"prompt": "test", "aspect_ratio": "9:16"}
            )
            return bool(output)
        except Exception as e:
            logger.error("replicate_image_health_check_failed", error=str(e))
            return False
    
    async def generate_image(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1080,
        height: int = 1920,
        reference_images: Optional[List[str]] = None,
        lora_model_id: Optional[str] = None,
        controlnet_images: Optional[List[Dict]] = None,
        seed: Optional[int] = None,
        steps: int = 30,
        guidance_scale: float = 7.5,
        **kwargs
    ) -> GenerationResult:
        try:
            aspect_ratio = self._get_aspect_ratio_replicate(width, height)
            
            input_data = {
                "prompt": prompt,
                "negative_prompt": negative_prompt or "blurry, low quality, distorted, ugly, deformed",
                "aspect_ratio": aspect_ratio,
                "num_inference_steps": steps,
                "guidance": guidance_scale,
            }
            
            if seed is not None:
                input_data["seed"] = seed
            
            if lora_model_id:
                input_data["lora_url"] = lora_model_id
                input_data["lora_scale"] = 1.0
            
            output = await self.client.async_run(self.default_model, input=input_data)
            
            if output and len(output) > 0:
                return GenerationResult(
                    success=True,
                    data=output[0] if isinstance(output, list) else output,
                    metadata={"model": self.default_model}
                )
            return GenerationResult(success=False, error="No output returned")
        except Exception as e:
            logger.error("replicate_image_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    def _get_aspect_ratio_replicate(self, width: int, height: int) -> str:
        ratio = width / height
        if abs(ratio - 9/16) < 0.02:
            return "9:16"
        elif abs(ratio - 16/9) < 0.02:
            return "16:9"
        elif abs(ratio - 1) < 0.02:
            return "1:1"
        elif abs(ratio - 4/5) < 0.02:
            return "4:5"
        return "9:16"
    
    async def generate_character_references(
        self,
        character_description: str,
        num_images: int = 5,
        **kwargs
    ) -> GenerationResult:
        try:
            prompts = [
                f"Character reference sheet, {character_description}, front view, neutral expression, full body, anime style, high quality",
                f"Character reference sheet, {character_description}, 3/4 view, slight smile, anime style, high quality",
                f"Character reference sheet, {character_description}, profile view, neutral, anime style, high quality",
                f"Character reference sheet, {character_description}, close-up face, emotional expression, anime style, high quality",
                f"Character reference sheet, {character_description}, back view, hair detail, anime style, high quality",
            ][:num_images]
            
            results = []
            for i, prompt in enumerate(prompts):
                result = await self.generate_image(
                    prompt=prompt,
                    width=1024,
                    height=1536,
                    seed=kwargs.get("base_seed", 42) + i,
                    **kwargs
                )
                if result.success:
                    results.append(result.data)
            
            return GenerationResult(
                success=len(results) > 0,
                data=results,
                metadata={"count": len(results)}
            )
        except Exception as e:
            logger.error("replicate_character_references_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def train_lora(
        self,
        character_name: str,
        reference_images: List[str],
        **kwargs
    ) -> GenerationResult:
        try:
            training = await self.client.async_trainings.create(
                version="ostris/flux-dev-lora-trainer:452609862971222136913461678746337154797",
                input={
                    "images": reference_images,
                    "trigger_word": character_name.lower().replace(" ", "_"),
                    "steps": kwargs.get("steps", 1000),
                    "learning_rate": kwargs.get("learning_rate", 0.0004),
                }
            )
            
            return GenerationResult(
                success=True,
                data=training.id,
                metadata={"training_id": training.id, "status": training.status}
            )
        except Exception as e:
            logger.error("replicate_lora_training_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))