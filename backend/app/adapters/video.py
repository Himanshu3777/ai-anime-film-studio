import fal_client
import replicate
from typing import Optional, Dict, Any, List
from .base import VideoGenerationAdapter, GenerationResult
import structlog

logger = structlog.get_logger()


class FalVideoAdapter(VideoGenerationAdapter):
    def __init__(
        self,
        api_key: str,
        default_model: str = "fal-ai/minimax-video-01",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        fal_client.api_key = api_key
        self.default_model = default_model
    
    def get_provider_name(self) -> str:
        return f"fal-video-{self.default_model}"
    
    async def health_check(self) -> bool:
        try:
            result = await fal_client.subscribe_async(
                self.default_model,
                arguments={
                    "prompt": "test",
                    "duration": 5
                },
                timeout=60
            )
            return "video" in result
        except Exception as e:
            logger.error("fal_video_health_check_failed", error=str(e))
            return False
    
    async def generate_video(
        self,
        image_url: str,
        prompt: str,
        duration: float = 10.0,
        reference_images: Optional[List[str]] = None,
        reference_video: Optional[str] = None,
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        motion_scale: float = 1.0,
        camera_movement: Optional[str] = None,
        **kwargs
    ) -> GenerationResult:
        try:
            args = {
                "prompt": prompt,
                "image_url": image_url,
                "duration": min(int(duration), 10),
                "motion_scale": motion_scale,
            }
            
            if reference_images:
                args["reference_images"] = reference_images
            
            if reference_video:
                args["reference_video"] = reference_video
            
            if first_frame:
                args["first_frame"] = first_frame
            
            if last_frame:
                args["last_frame"] = last_frame
            
            if camera_movement:
                args["camera_movement"] = camera_movement
            
            args.update(kwargs)
            
            result = await fal_client.subscribe_async(
                self.default_model,
                arguments=args,
                timeout=300
            )
            
            video_url = result.get("video", {}).get("url") if isinstance(result.get("video"), dict) else result.get("video")
            
            if video_url:
                return GenerationResult(
                    success=True,
                    data=video_url,
                    metadata={"model": self.default_model, "duration": duration}
                )
            return GenerationResult(success=False, error="No video returned")
        except Exception as e:
            logger.error("fal_video_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def extend_video(
        self,
        video_url: str,
        prompt: str,
        duration: float = 10.0,
        **kwargs
    ) -> GenerationResult:
        try:
            result = await fal_client.subscribe_async(
                "fal-ai/minimax-video-01-extend",
                arguments={
                    "video_url": video_url,
                    "prompt": prompt,
                    "duration": min(int(duration), 10),
                },
                timeout=300
            )
            
            video_url = result.get("video", {}).get("url") if isinstance(result.get("video"), dict) else result.get("video")
            
            if video_url:
                return GenerationResult(
                    success=True,
                    data=video_url,
                    metadata={"model": "minimax-extend", "duration": duration}
                )
            return GenerationResult(success=False, error="No video returned")
        except Exception as e:
            logger.error("fal_video_extend_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))


class KlingVideoAdapter(VideoGenerationAdapter):
    def __init__(
        self,
        api_key: str,
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        fal_client.api_key = api_key
        self.model = "fal-ai/kling-video/v1.6/pro"
    
    def get_provider_name(self) -> str:
        return "fal-kling-v1.6-pro"
    
    async def health_check(self) -> bool:
        try:
            result = await fal_client.subscribe_async(
                self.model,
                arguments={"prompt": "test", "duration": 5},
                timeout=60
            )
            return "video" in result
        except Exception as e:
            logger.error("kling_health_check_failed", error=str(e))
            return False
    
    async def generate_video(
        self,
        image_url: str,
        prompt: str,
        duration: float = 10.0,
        reference_images: Optional[List[str]] = None,
        reference_video: Optional[str] = None,
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        motion_scale: float = 1.0,
        camera_movement: Optional[str] = None,
        **kwargs
    ) -> GenerationResult:
        try:
            args = {
                "prompt": prompt,
                "image_url": image_url,
                "duration": min(int(duration), 10),
                "cfg_scale": kwargs.get("cfg_scale", 0.5),
                "mode": kwargs.get("mode", "std"),
            }
            
            if reference_images:
                args["reference_images"] = reference_images
            
            if camera_movement:
                args["camera_control"] = camera_movement
            
            result = await fal_client.subscribe_async(
                self.model,
                arguments=args,
                timeout=300
            )
            
            video_url = result.get("video", {}).get("url") if isinstance(result.get("video"), dict) else result.get("video")
            
            if video_url:
                return GenerationResult(
                    success=True,
                    data=video_url,
                    metadata={"model": self.model, "duration": duration}
                )
            return GenerationResult(success=False, error="No video returned")
        except Exception as e:
            logger.error("kling_video_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def extend_video(
        self,
        video_url: str,
        prompt: str,
        duration: float = 10.0,
        **kwargs
    ) -> GenerationResult:
        return await self.generate_video(
            image_url=video_url,
            prompt=prompt,
            duration=duration,
            **kwargs
        )


class SeedanceVideoAdapter(VideoGenerationAdapter):
    def __init__(
        self,
        api_key: str,
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        fal_client.api_key = api_key
        self.model = "fal-ai/seedance-v2"
    
    def get_provider_name(self) -> str:
        return "fal-seedance-v2"
    
    async def health_check(self) -> bool:
        try:
            result = await fal_client.subscribe_async(
                self.model,
                arguments={"prompt": "test", "duration": 5},
                timeout=60
            )
            return "video" in result
        except Exception as e:
            logger.error("seedance_health_check_failed", error=str(e))
            return False
    
    async def generate_video(
        self,
        image_url: str,
        prompt: str,
        duration: float = 10.0,
        reference_images: Optional[List[str]] = None,
        reference_video: Optional[str] = None,
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        motion_scale: float = 1.0,
        camera_movement: Optional[str] = None,
        **kwargs
    ) -> GenerationResult:
        try:
            args = {
                "prompt": prompt,
                "image_url": image_url,
                "duration": min(int(duration), 10),
            }
            
            if reference_images:
                args["reference_images"] = reference_images
            
            if first_frame:
                args["first_frame"] = first_frame
            
            if last_frame:
                args["last_frame"] = last_frame
            
            result = await fal_client.subscribe_async(
                self.model,
                arguments=args,
                timeout=300
            )
            
            video_url = result.get("video", {}).get("url") if isinstance(result.get("video"), dict) else result.get("video")
            
            if video_url:
                return GenerationResult(
                    success=True,
                    data=video_url,
                    metadata={"model": self.model, "duration": duration}
                )
            return GenerationResult(success=False, error="No video returned")
        except Exception as e:
            logger.error("seedance_video_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def extend_video(
        self,
        video_url: str,
        prompt: str,
        duration: float = 10.0,
        **kwargs
    ) -> GenerationResult:
        return await self.generate_video(
            image_url=video_url,
            prompt=prompt,
            duration=duration,
            **kwargs
        )


class ReplicateVideoAdapter(VideoGenerationAdapter):
    def __init__(
        self,
        api_token: str,
        default_model: str = "genmo/mochi-1-preview",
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
                input={"prompt": "test", "num_frames": 16}
            )
            return bool(output)
        except Exception as e:
            logger.error("replicate_video_health_check_failed", error=str(e))
            return False
    
    async def generate_video(
        self,
        image_url: str,
        prompt: str,
        duration: float = 10.0,
        reference_images: Optional[List[str]] = None,
        reference_video: Optional[str] = None,
        first_frame: Optional[str] = None,
        last_frame: Optional[str] = None,
        motion_scale: float = 1.0,
        camera_movement: Optional[str] = None,
        **kwargs
    ) -> GenerationResult:
        try:
            input_data = {
                "prompt": prompt,
                "image": image_url,
                "num_frames": int(duration * 8),
                "fps": 8,
            }
            
            output = await self.client.async_run(self.default_model, input=input_data)
            
            if output:
                return GenerationResult(
                    success=True,
                    data=output[0] if isinstance(output, list) else output,
                    metadata={"model": self.default_model, "duration": duration}
                )
            return GenerationResult(success=False, error="No output returned")
        except Exception as e:
            logger.error("replicate_video_generation_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def extend_video(
        self,
        video_url: str,
        prompt: str,
        duration: float = 10.0,
        **kwargs
    ) -> GenerationResult:
        return await self.generate_video(
            image_url=video_url,
            prompt=prompt,
            duration=duration,
            **kwargs
        )