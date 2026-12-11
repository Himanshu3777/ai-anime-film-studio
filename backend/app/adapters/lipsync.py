import httpx
import fal_client
from typing import Optional, Dict, Any, List
from .base import LipSyncAdapter, GenerationResult
import structlog

logger = structlog.get_logger()


class SyncSoAdapter(LipSyncAdapter):
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.sync.so/v2",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.base_url = base_url
        self.client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=300.0
        )
        self.default_model = kwargs.get("default_model", "lipsync-2-pro")
    
    def get_provider_name(self) -> str:
        return f"sync-so-{self.default_model}"
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.get("/models")
            return response.status_code == 200
        except Exception as e:
            logger.error("sync_so_health_check_failed", error=str(e))
            return False
    
    async def sync(
        self,
        video_url: str,
        audio_url: str,
        **kwargs
    ) -> GenerationResult:
        try:
            model = kwargs.get("model", self.default_model)
            
            payload = {
                "model": model,
                "input": {
                    "video_url": video_url,
                    "audio_url": audio_url,
                },
                "options": {
                    "output_format": kwargs.get("output_format", "mp4"),
                    "video_quality": kwargs.get("video_quality", "high"),
                }
            }
            
            if "synergize" in kwargs:
                payload["options"]["synergize"] = kwargs["synergize"]
            
            response = await self.client.post("/generate", json=payload)
            
            if response.status_code == 200:
                result = response.json()
                job_id = result.get("id")
                
                if job_id:
                    final_result = await self._poll_job(job_id)
                    return final_result
                
                return GenerationResult(success=False, error="No job ID returned")
            
            return GenerationResult(
                success=False,
                error=f"Sync.so API error: {response.status_code} - {response.text}"
            )
        except Exception as e:
            logger.error("sync_so_sync_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def _poll_job(self, job_id: str, max_attempts: int = 60) -> GenerationResult:
        for attempt in range(max_attempts):
            try:
                response = await self.client.get(f"/generate/{job_id}")
                
                if response.status_code == 200:
                    result = response.json()
                    status = result.get("status")
                    
                    if status == "completed":
                        return GenerationResult(
                            success=True,
                            data=result.get("output_url"),
                            metadata={"job_id": job_id, "model": self.default_model}
                        )
                    elif status == "failed":
                        return GenerationResult(
                            success=False,
                            error=result.get("error", "Job failed")
                        )
                
                await asyncio.sleep(5)
            except Exception as e:
                logger.error("sync_so_poll_failed", error=str(e))
                await asyncio.sleep(5)
        
        return GenerationResult(success=False, error="Job polling timeout")
    
    async def sync_batch(
        self,
        jobs: List[Dict[str, str]],
        **kwargs
    ) -> GenerationResult:
        try:
            model = kwargs.get("model", self.default_model)
            
            payload = {
                "model": model,
                "inputs": [
                    {"video_url": job["video_url"], "audio_url": job["audio_url"]}
                    for job in jobs
                ],
                "options": {
                    "output_format": kwargs.get("output_format", "mp4"),
                    "video_quality": kwargs.get("video_quality", "high"),
                }
            }
            
            response = await self.client.post("/batch", json=payload)
            
            if response.status_code == 200:
                result = response.json()
                batch_id = result.get("id")
                
                if batch_id:
                    return await self._poll_batch(batch_id)
                
                return GenerationResult(success=False, error="No batch ID returned")
            
            return GenerationResult(
                success=False,
                error=f"Sync.so Batch API error: {response.status_code} - {response.text}"
            )
        except Exception as e:
            logger.error("sync_so_batch_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def _poll_batch(self, batch_id: str, max_attempts: int = 120) -> GenerationResult:
        import asyncio
        
        for attempt in range(max_attempts):
            try:
                response = await self.client.get(f"/batch/{batch_id}")
                
                if response.status_code == 200:
                    result = response.json()
                    status = result.get("status")
                    
                    if status == "completed":
                        outputs = result.get("outputs", [])
                        return GenerationResult(
                            success=True,
                            data=[o.get("output_url") for o in outputs],
                            metadata={"batch_id": batch_id, "count": len(outputs)}
                        )
                    elif status == "failed":
                        return GenerationResult(
                            success=False,
                            error=result.get("error", "Batch failed")
                        )
                
                await asyncio.sleep(5)
            except Exception as e:
                logger.error("sync_so_batch_poll_failed", error=str(e))
                await asyncio.sleep(5)
        
        return GenerationResult(success=False, error="Batch polling timeout")
    
    async def close(self):
        await self.client.aclose()


class Wav2LipFalAdapter(LipSyncAdapter):
    def __init__(
        self,
        api_key: str,
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        fal_client.api_key = api_key
        self.model = kwargs.get("model", "fal-ai/wav2lip")
    
    def get_provider_name(self) -> str:
        return f"fal-wav2lip"
    
    async def health_check(self) -> bool:
        try:
            result = await fal_client.subscribe_async(
                self.model,
                arguments={
                    "video_url": "https://example.com/test.mp4",
                    "audio_url": "https://example.com/test.mp3"
                },
                timeout=60
            )
            return "video" in result
        except Exception as e:
            logger.error("wav2lip_health_check_failed", error=str(e))
            return False
    
    async def sync(
        self,
        video_url: str,
        audio_url: str,
        **kwargs
    ) -> GenerationResult:
        try:
            args = {
                "video_url": video_url,
                "audio_url": audio_url,
                "face_det_batch_size": kwargs.get("face_det_batch_size", 16),
                "wav2lip_batch_size": kwargs.get("wav2lip_batch_size", 128),
                "resize_factor": kwargs.get("resize_factor", 1),
                "crop": kwargs.get("crop", [0, -1, 0, -1]),
                "box": kwargs.get("box", [-1, -1, -1, -1]),
                "rotate": kwargs.get("rotate", False),
                "nosmooth": kwargs.get("nosmooth", False),
                "static": kwargs.get("static", False),
                "fps": kwargs.get("fps", 25),
                "pads": kwargs.get("pads", [0, 10, 0, 0]),
            }
            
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
                    metadata={"model": self.model}
                )
            
            return GenerationResult(success=False, error="No video returned")
        except Exception as e:
            logger.error("wav2lip_sync_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def sync_batch(
        self,
        jobs: List[Dict[str, str]],
        **kwargs
    ) -> GenerationResult:
        results = []
        for job in jobs:
            result = await self.sync(job["video_url"], job["audio_url"], **kwargs)
            if result.success:
                results.append(result.data)
            else:
                return GenerationResult(
                    success=False,
                    error=f"Batch job failed: {result.error}"
                )
        
        return GenerationResult(
            success=True,
            data=results,
            metadata={"count": len(results)}
        )


class DIDLipSyncAdapter(LipSyncAdapter):
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.d-id.com",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.base_url = base_url
        self.client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Basic {api_key}"},
            timeout=300.0
        )
    
    def get_provider_name(self) -> str:
        return "d-id"
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.get("/talks")
            return response.status_code == 200
        except Exception as e:
            logger.error("d_id_health_check_failed", error=str(e))
            return False
    
    async def sync(
        self,
        video_url: str,
        audio_url: str,
        **kwargs
    ) -> GenerationResult:
        try:
            payload = {
                "source_url": video_url,
                "script": {
                    "type": "audio",
                    "audio_url": audio_url,
                    "provider": {
                        "type": "microsoft",
                        "voice_id": kwargs.get("voice_id", "hi-IN-SwaraNeural")
                    }
                },
                "config": {
                    "fluent": kwargs.get("fluent", False),
                    "pad_audio": kwargs.get("pad_audio", 0.0),
                    "result_format": kwargs.get("result_format", "mp4")
                }
            }
            
            response = await self.client.post("/talks", json=payload)
            
            if response.status_code == 201:
                result = response.json()
                talk_id = result.get("id")
                
                if talk_id:
                    return await self._poll_talk(talk_id)
                
                return GenerationResult(success=False, error="No talk ID returned")
            
            return GenerationResult(
                success=False,
                error=f"D-ID API error: {response.status_code} - {response.text}"
            )
        except Exception as e:
            logger.error("d_id_sync_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def _poll_talk(self, talk_id: str, max_attempts: int = 60) -> GenerationResult:
        import asyncio
        
        for attempt in range(max_attempts):
            try:
                response = await self.client.get(f"/talks/{talk_id}")
                
                if response.status_code == 200:
                    result = response.json()
                    status = result.get("status")
                    
                    if status == "done":
                        return GenerationResult(
                            success=True,
                            data=result.get("result_url"),
                            metadata={"talk_id": talk_id}
                        )
                    elif status == "error":
                        return GenerationResult(
                            success=False,
                            error=result.get("error", "Talk generation failed")
                        )
                
                await asyncio.sleep(5)
            except Exception as e:
                logger.error("d_id_poll_failed", error=str(e))
                await asyncio.sleep(5)
        
        return GenerationResult(success=False, error="Talk polling timeout")
    
    async def sync_batch(
        self,
        jobs: List[Dict[str, str]],
        **kwargs
    ) -> GenerationResult:
        results = []
        for job in jobs:
            result = await self.sync(job["video_url"], job["audio_url"], **kwargs)
            if result.success:
                results.append(result.data)
            else:
                return GenerationResult(
                    success=False,
                    error=f"Batch job failed: {result.error}"
                )
        
        return GenerationResult(
            success=True,
            data=results,
            metadata={"count": len(results)}
        )
    
    async def close(self):
        await self.client.aclose()