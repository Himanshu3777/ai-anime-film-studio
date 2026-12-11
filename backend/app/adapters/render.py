import httpx
import json
from typing import Optional, Dict, Any, List
from .base import VideoRenderAdapter, GenerationResult
import structlog

logger = structlog.get_logger()


class CreatomateAdapter(VideoRenderAdapter):
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.creatomate.com/v1",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.base_url = base_url
        self.client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=300.0
        )
        self.default_template_id = kwargs.get("template_id")
    
    def get_provider_name(self) -> str:
        return "creatomate"
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.get("/renders")
            return response.status_code == 200
        except Exception as e:
            logger.error("creatomate_health_check_failed", error=str(e))
            return False
    
    async def render(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        try:
            template_id = kwargs.get("template_id", self.default_template_id)
            
            if template_id:
                return await self._render_from_template(template_id, scenes, output_settings, **kwargs)
            else:
                return await self._render_from_json(scenes, output_settings, **kwargs)
        except Exception as e:
            logger.error("creatomate_render_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def _render_from_template(
        self,
        template_id: str,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        modifications = self._build_modifications(scenes, output_settings)
        
        payload = {
            "template_id": template_id,
            "modifications": modifications,
            "output_format": "mp4",
            "width": output_settings.get("width", 1080),
            "height": output_settings.get("height", 1920),
            "frame_rate": output_settings.get("fps", 30),
        }
        
        response = await self.client.post("/renders", json=payload)
        
        if response.status_code in (200, 201):
            result = response.json()
            render_id = result.get("id")
            
            if render_id:
                return await self._poll_render(render_id)
            
            return GenerationResult(success=False, error="No render ID returned")
        
        return GenerationResult(
            success=False,
            error=f"Creatomate API error: {response.status_code} - {response.text}"
        )
    
    async def _render_from_json(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        template_json = self._build_template_json(scenes, output_settings)
        
        payload = {
            "source": template_json,
            "output_format": "mp4",
            "width": output_settings.get("width", 1080),
            "height": output_settings.get("height", 1920),
            "frame_rate": output_settings.get("fps", 30),
        }
        
        response = await self.client.post("/renders", json=payload)
        
        if response.status_code in (200, 201):
            result = response.json()
            render_id = result.get("id")
            
            if render_id:
                return await self._poll_render(render_id)
            
            return GenerationResult(success=False, error="No render ID returned")
        
        return GenerationResult(
            success=False,
            error=f"Creatomate API error: {response.status_code} - {response.text}"
        )
    
    def _build_modifications(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        modifications = []
        
        for i, scene in enumerate(scenes):
            base_name = f"scene_{i+1}"
            
            if scene.get("video_url"):
                modifications.append({
                    "name": f"{base_name}_video",
                    "source": scene["video_url"]
                })
            
            if scene.get("audio_url"):
                modifications.append({
                    "name": f"{base_name}_audio",
                    "source": scene["audio_url"]
                })
            
            if scene.get("subtitle_text"):
                modifications.append({
                    "name": f"{base_name}_subtitle",
                    "text": scene["subtitle_text"]
                })
            
            if scene.get("background_music"):
                modifications.append({
                    "name": f"{base_name}_bgm",
                    "source": scene["background_music"],
                    "volume": scene.get("bgm_volume", 0.3)
                })
        
        return modifications
    
    def _build_template_json(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any]
    ) -> Dict[str, Any]:
        elements = []
        current_time = 0.0
        
        for i, scene in enumerate(scenes):
            duration = scene.get("duration", 8.0)
            
            if scene.get("video_url"):
                elements.append({
                    "type": "video",
                    "source": scene["video_url"],
                    "time": current_time,
                    "duration": duration,
                    "fit": "cover",
                    "x": "0%",
                    "y": "0%",
                    "width": "100%",
                    "height": "100%"
                })
            
            if scene.get("audio_url"):
                elements.append({
                    "type": "audio",
                    "source": scene["audio_url"],
                    "time": current_time,
                    "duration": duration,
                    "volume": 1.0
                })
            
            if scene.get("subtitle_text"):
                elements.append({
                    "type": "text",
                    "text": scene["subtitle_text"],
                    "time": current_time,
                    "duration": duration,
                    "x": "50%",
                    "y": "85%",
                    "width": "90%",
                    "font_family": "Noto Sans Devanagari",
                    "font_size": 48,
                    "color": "#ffffff",
                    "stroke_color": "#000000",
                    "stroke_width": 2,
                    "text_align": "center",
                    "vertical_align": "bottom"
                })
            
            if scene.get("background_music"):
                elements.append({
                    "type": "audio",
                    "source": scene["background_music"],
                    "time": current_time,
                    "duration": duration,
                    "volume": scene.get("bgm_volume", 0.3)
                })
            
            current_time += duration
        
        return {
            "output_format": "mp4",
            "width": output_settings.get("width", 1080),
            "height": output_settings.get("height", 1920),
            "frame_rate": output_settings.get("fps", 30),
            "elements": elements
        }
    
    async def _poll_render(self, render_id: str, max_attempts: int = 120) -> GenerationResult:
        import asyncio
        
        for attempt in range(max_attempts):
            try:
                response = await self.client.get(f"/renders/{render_id}")
                
                if response.status_code == 200:
                    result = response.json()
                    status = result.get("status")
                    
                    if status == "succeeded":
                        return GenerationResult(
                            success=True,
                            data=result.get("url"),
                            metadata={"render_id": render_id}
                        )
                    elif status == "failed":
                        return GenerationResult(
                            success=False,
                            error=result.get("error", "Render failed")
                        )
                
                await asyncio.sleep(5)
            except Exception as e:
                logger.error("creatomate_poll_failed", error=str(e))
                await asyncio.sleep(5)
        
        return GenerationResult(success=False, error="Render polling timeout")
    
    async def create_template(
        self,
        name: str,
        template_json: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        try:
            payload = {
                "name": name,
                "source": template_json
            }
            
            response = await self.client.post("/templates", json=payload)
            
            if response.status_code in (200, 201):
                return GenerationResult(
                    success=True,
                    data=response.json(),
                    metadata={"template_name": name}
                )
            
            return GenerationResult(
                success=False,
                error=f"Template creation failed: {response.status_code} - {response.text}"
            )
        except Exception as e:
            logger.error("creatomate_create_template_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    async def close(self):
        await self.client.aclose()


class ShotstackAdapter(VideoRenderAdapter):
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.shotstack.io/stage",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.base_url = base_url
        self.client = httpx.AsyncClient(
            base_url=base_url,
            headers={
                "x-api-key": api_key,
                "Content-Type": "application/json"
            },
            timeout=300.0
        )
    
    def get_provider_name(self) -> str:
        return "shotstack"
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.get("/render")
            return response.status_code == 200
        except Exception as e:
            logger.error("shotstack_health_check_failed", error=str(e))
            return False
    
    async def render(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        try:
            timeline = self._build_timeline(scenes, output_settings)
            
            payload = {
                "timeline": timeline,
                "output": {
                    "format": "mp4",
                    "resolution": "hd",
                    "aspectRatio": "9:16",
                    "fps": output_settings.get("fps", 30)
                }
            }
            
            response = await self.client.post("/render", json=payload)
            
            if response.status_code in (200, 201):
                result = response.json()
                render_id = result.get("response", {}).get("id")
                
                if render_id:
                    return await self._poll_render(render_id)
                
                return GenerationResult(success=False, error="No render ID returned")
            
            return GenerationResult(
                success=False,
                error=f"Shotstack API error: {response.status_code} - {response.text}"
            )
        except Exception as e:
            logger.error("shotstack_render_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    def _build_timeline(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any]
    ) -> Dict[str, Any]:
        tracks = []
        current_time = 0.0
        
        video_clips = []
        audio_clips = []
        title_clips = []
        
        for i, scene in enumerate(scenes):
            duration = scene.get("duration", 8.0)
            
            if scene.get("video_url"):
                video_clips.append({
                    "asset": {
                        "type": "video",
                        "src": scene["video_url"]
                    },
                    "start": current_time,
                    "length": duration,
                    "fit": "cover",
                    "position": "center"
                })
            
            if scene.get("audio_url"):
                audio_clips.append({
                    "asset": {
                        "type": "audio",
                        "src": scene["audio_url"]
                    },
                    "start": current_time,
                    "length": duration,
                    "volume": 1.0
                })
            
            if scene.get("subtitle_text"):
                title_clips.append({
                    "asset": {
                        "type": "title",
                        "text": scene["subtitle_text"],
                        "font": {
                            "family": "Noto Sans Devanagari",
                            "size": 48,
                            "color": "#ffffff"
                        },
                        "background": "#000000aa",
                        "padding": 20
                    },
                    "start": current_time,
                    "length": duration,
                    "position": "bottom",
                    "offset": {"y": 0.15}
                })
            
            if scene.get("background_music"):
                audio_clips.append({
                    "asset": {
                        "type": "audio",
                        "src": scene["background_music"]
                    },
                    "start": current_time,
                    "length": duration,
                    "volume": scene.get("bgm_volume", 0.3)
                })
            
            current_time += duration
        
        if video_clips:
            tracks.append({"clips": video_clips})
        if audio_clips:
            tracks.append({"clips": audio_clips})
        if title_clips:
            tracks.append({"clips": title_clips})
        
        return {
            "tracks": tracks,
            "background": "#000000"
        }
    
    async def _poll_render(self, render_id: str, max_attempts: int = 120) -> GenerationResult:
        import asyncio
        
        for attempt in range(max_attempts):
            try:
                response = await self.client.get(f"/render/{render_id}")
                
                if response.status_code == 200:
                    result = response.json()
                    status = result.get("response", {}).get("status")
                    
                    if status == "done":
                        return GenerationResult(
                            success=True,
                            data=result.get("response", {}).get("url"),
                            metadata={"render_id": render_id}
                        )
                    elif status == "failed":
                        return GenerationResult(
                            success=False,
                            error=result.get("response", {}).get("error", "Render failed")
                        )
                
                await asyncio.sleep(5)
            except Exception as e:
                logger.error("shotstack_poll_failed", error=str(e))
                await asyncio.sleep(5)
        
        return GenerationResult(success=False, error="Render polling timeout")
    
    async def create_template(
        self,
        name: str,
        template_json: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        return GenerationResult(
            success=False,
            error="Template creation not implemented for Shotstack"
        )
    
    async def close(self):
        await self.client.aclose()


class JSON2VideoAdapter(VideoRenderAdapter):
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.json2video.com/v2",
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.base_url = base_url
        self.client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=300.0
        )
    
    def get_provider_name(self) -> str:
        return "json2video"
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.get("/movies")
            return response.status_code == 200
        except Exception as e:
            logger.error("json2video_health_check_failed", error=str(e))
            return False
    
    async def render(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        try:
            movie = self._build_movie(scenes, output_settings)
            
            payload = {
                "movie": movie,
                "resolution": "1080x1920",
                "fps": output_settings.get("fps", 30),
                "format": "mp4"
            }
            
            response = await self.client.post("/movies", json=payload)
            
            if response.status_code in (200, 201):
                result = response.json()
                movie_id = result.get("movie", {}).get("id")
                
                if movie_id:
                    return await self._poll_movie(movie_id)
                
                return GenerationResult(success=False, error="No movie ID returned")
            
            return GenerationResult(
                success=False,
                error=f"JSON2Video API error: {response.status_code} - {response.text}"
            )
        except Exception as e:
            logger.error("json2video_render_failed", error=str(e))
            return GenerationResult(success=False, error=str(e))
    
    def _build_movie(
        self,
        scenes: List[Dict[str, Any]],
        output_settings: Dict[str, Any]
    ) -> Dict[str, Any]:
        scenes_list = []
        current_time = 0
        
        for i, scene in enumerate(scenes):
            duration = scene.get("duration", 8.0)
            duration_frames = int(duration * output_settings.get("fps", 30))
            
            elements = []
            
            if scene.get("video_url"):
                elements.append({
                    "type": "video",
                    "src": scene["video_url"],
                    "start": 0,
                    "duration": duration_frames,
                    "sizing": "cover",
                    "position": "center"
                })
            
            if scene.get("audio_url"):
                elements.append({
                    "type": "audio",
                    "src": scene["audio_url"],
                    "start": 0,
                    "duration": duration_frames,
                    "volume": 1.0
                })
            
            if scene.get("subtitle_text"):
                elements.append({
                    "type": "text",
                    "text": scene["subtitle_text"],
                    "start": 0,
                    "duration": duration_frames,
                    "font": {
                        "family": "Noto Sans Devanagari",
                        "size": 48,
                        "color": "white"
                    },
                    "background": "rgba(0,0,0,0.7)",
                    "position": "bottom",
                    "margin": "0 0 100px 0"
                })
            
            if scene.get("background_music"):
                elements.append({
                    "type": "audio",
                    "src": scene["background_music"],
                    "start": 0,
                    "duration": duration_frames,
                    "volume": scene.get("bgm_volume", 0.3)
                })
            
            scenes_list.append({
                "elements": elements,
                "duration": duration_frames
            })
        
        return {
            "scenes": scenes_list,
            "settings": {
                "resolution": "1080x1920",
                "fps": output_settings.get("fps", 30)
            }
        }
    
    async def _poll_movie(self, movie_id: str, max_attempts: int = 120) -> GenerationResult:
        import asyncio
        
        for attempt in range(max_attempts):
            try:
                response = await self.client.get(f"/movies/{movie_id}")
                
                if response.status_code == 200:
                    result = response.json()
                    status = result.get("movie", {}).get("status")
                    
                    if status == "done":
                        return GenerationResult(
                            success=True,
                            data=result.get("movie", {}).get("url"),
                            metadata={"movie_id": movie_id}
                        )
                    elif status == "failed":
                        return GenerationResult(
                            success=False,
                            error=result.get("movie", {}).get("error", "Movie failed")
                        )
                
                await asyncio.sleep(5)
            except Exception as e:
                logger.error("json2video_poll_failed", error=str(e))
                await asyncio.sleep(5)
        
        return GenerationResult(success=False, error="Movie polling timeout")
    
    async def create_template(
        self,
        name: str,
        template_json: Dict[str, Any],
        **kwargs
    ) -> GenerationResult:
        return GenerationResult(
            success=False,
            error="Template creation not implemented for JSON2Video"
        )
    
    async def close(self):
        await self.client.aclose()