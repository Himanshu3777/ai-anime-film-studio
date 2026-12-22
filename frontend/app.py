import os

import streamlit as st
import requests
import json
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
import uuid

# In Docker, compose sets API_BASE=http://backend:8000 (frontend container
# localhost is itself, not the backend). Locally, default to localhost.
API_BASE = os.environ.get("API_BASE", "http://localhost:8000")
APP_API_KEY = os.environ.get("APP_API_KEY", "")
API_HEADERS = {"X-API-Key": APP_API_KEY} if APP_API_KEY else {}

st.set_page_config(
    page_title="AI Anime Film Studio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    :root { --accent:#8b5cf6; --accent2:#ec4899; --gold:#f59e0b; }
    .stApp { background: radial-gradient(1200px 600px at 20% -10%, #2e1065 0%, transparent 60%),
               radial-gradient(1000px 500px at 90% 0%, #500724 0%, transparent 55%), #0b0714; color:#f5f3ff; }
    section[data-testid="stSidebar"] { background: linear-gradient(180deg,#17102b,#0b0714); border-right:1px solid #3b2a63; }
    .main-header { background: linear-gradient(120deg,#4c1d95,#be185d 55%,#b45309); padding:1.6rem 1rem;
        border-radius:20px; color:white; text-align:center; margin-bottom:1rem;
        box-shadow:0 18px 45px rgba(139,92,246,.35); border:1px solid rgba(255,255,255,.22); }
    .main-header h1 { margin:0; font-size:2.2rem; letter-spacing:.5px; }
    .main-header p { margin:.35rem 0 0; opacity:.92; }
    .steps { display:flex; gap:.6rem; flex-wrap:wrap; margin:0 0 1.2rem; }
    .step { flex:1 1 150px; background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.14);
        border-radius:14px; padding:.7rem .8rem; font-size:.9rem; }
    .step b { color:#fbbf24; }
    .scene-card,.character-card,.job-progress { border:1px solid rgba(255,255,255,.14); border-radius:16px;
        padding:1rem; margin:.5rem 0; background:rgba(255,255,255,.05); }
    .status-badge { display:inline-block; padding:.25rem .75rem; border-radius:20px; font-size:.8rem; font-weight:700; }
    .status-pending { background:#fef3c7; color:#92400e; }
    .status-running { background:#dbeafe; color:#1e40af; }
    .status-completed { background:#dcfce7; color:#166534; }
    .status-failed { background:#fee2e2; color:#991b1b; }
    .dialogue-box { background:rgba(255,255,255,.06); border-left:4px solid var(--accent);
        padding:.75rem; margin:.5rem 0; border-radius:0 10px 10px 0; }
    .emotion-tag { display:inline-block; background:#ede9fe; color:#5b21b6; padding:.15rem .5rem;
        border-radius:12px; font-size:.75rem; margin-left:.5rem; }
    .stButton>button, .stFormSubmitButton>button { border-radius:12px; border:0; font-weight:700;
        background:linear-gradient(120deg,var(--accent),var(--accent2)); color:white; padding:.55rem 1rem; }
    .stButton>button:hover, .stFormSubmitButton>button:hover { filter:brightness(1.12); color:white; }
    div[data-testid="stExpander"] { border:1px solid rgba(255,255,255,.14); border-radius:16px; background:rgba(255,255,255,.04); }
    input, textarea, select { border-radius:10px !important; }
</style>
""", unsafe_allow_html=True)



def _api_error(e) -> str:
    try:
        detail = e.response.json().get("detail")
        if detail:
            return str(detail)
    except Exception:
        pass
    return str(e)

def api_get(endpoint: str) -> Dict:
    try:
        response = requests.get(f"{API_BASE}{endpoint}", timeout=30, headers=API_HEADERS)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"API Error: {_api_error(e)}")
        return {}


def api_post(endpoint: str, data: Dict) -> Dict:
    try:
        response = requests.post(f"{API_BASE}{endpoint}", json=data, timeout=900, headers=API_HEADERS)  # generation jobs (free image/TTS) can take minutes
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"API Error: {_api_error(e)}")
        return {}


def api_patch(endpoint: str, data: Dict) -> Dict:
    try:
        response = requests.patch(f"{API_BASE}{endpoint}", json=data, timeout=30, headers=API_HEADERS)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"API Error: {_api_error(e)}")
        return {}


def api_delete(endpoint: str) -> bool:
    try:
        response = requests.delete(f"{API_BASE}{endpoint}", timeout=30, headers=API_HEADERS)
        return response.status_code == 204
    except Exception as e:
        st.error(f"API Error: {_api_error(e)}")
        return False


def format_status(status: str) -> str:
    return f'<span class="status-badge status-{status.lower().replace("_", "-")}">{status.replace("_", " ").title()}</span>'


def render_header():
    st.markdown("""
    <div class="main-header">
        <h1>🎬 AI Anime Film Studio</h1>
        <p>Hindi dialogue • Lip-sync • Same character har scene me • 9:16 Reels ready</p>
    </div>
    <div class="steps">
        <div class="step"><b>Step 1</b><br>Project banao<br><small>Title + duration</small></div>
        <div class="step"><b>Step 2</b><br>Character banao<br><small>Photo / description</small></div>
        <div class="step"><b>Step 3</b><br>Story generate karo<br><small>Hindi dialogue auto</small></div>
        <div class="step"><b>Step 4</b><br>Video banao<br><small>Image → Video → Voice → Lip-sync</small></div>
        <div class="step"><b>Step 5</b><br>Download karo<br><small>Final MP4, 9:16</small></div>
    </div>
    """, unsafe_allow_html=True)


def render_sidebar():
    with st.sidebar:
        st.markdown("### 🎬 Menu — kahan jana hai?")
        if "page" not in st.session_state:
            st.session_state.page = "📋 Projects"
        page = st.radio(
            "Select Page",
            ["📋 Projects", "🎭 Character Studio", "📝 Scene Editor", "⚙️ Job Monitor", "🔧 Providers"],
            label_visibility="collapsed",
            key="page"
        )
        
        st.markdown("---")
        st.markdown("### ⚡ Jaldi shuru karo")
        
        if st.button("🎞️ Load Sample Episode (Aakhri Mulaqat)", use_container_width=True):
            st.session_state.load_sample = True
            st.rerun()
        
        if st.button("🔄 Refresh Providers", use_container_width=True):
            st.session_state.refresh_providers = True
            st.rerun()
        
        st.markdown("---")
        st.markdown("### ⚙️ Settings")
        st.session_state.auto_refresh = st.checkbox("Auto-refresh jobs", value=True)
        st.session_state.refresh_interval = st.slider("Refresh interval (sec)", 5, 60, 10)
        
        return page


def _go_to(page_name: str, project_id: str):
    st.session_state.selected_project = project_id
    st.session_state.page = page_name


def render_projects_page():
    st.markdown("## 📋 Projects")
    
    col1, col2 = st.columns([3, 1])
    with col1:
        search = st.text_input("Search projects", placeholder="Search by title...")
    with col2:
        if st.button("➕ New Project", use_container_width=True):
            st.session_state.show_new_project = True
    
    if st.session_state.get("show_new_project"):
        with st.form("new_project_form"):
            st.markdown("### Create New Project")
            
            # Project type selector
            project_type = st.radio(
                "Project Type",
                ["Standard (60-300s)", "Long Video (5-30 min)"],
                horizontal=True
            )
            
            title = st.text_input("Title*", placeholder="Aakhri Mulaqat - The Last Promise")
            description = st.text_area("Description", placeholder="Romantic drama about two best friends...")
            genre = st.selectbox("Genre", ["Romantic Drama", "Action", "Comedy", "Fantasy", "Sci-Fi", "Slice of Life"])
            
            if project_type == "Long Video (5-30 min)":
                target_duration = st.number_input("Target Duration (seconds)", min_value=300, max_value=1800, value=300, step=30)
                st.caption("5-30 minutes (300-1800 seconds)")
            else:
                target_duration = st.number_input("Target Duration (seconds)", min_value=60, max_value=300, value=65)
            
            col1, col2 = st.columns(2)
            with col1:
                if st.form_submit_button("Create Project", use_container_width=True):
                    if title:
                        result = api_post("/projects/", {
                            "title": title,
                            "description": description,
                            "genre": genre,
                            "target_duration": target_duration
                        })
                        if result:
                            st.success("Project created!")
                            st.session_state.show_new_project = False
                            st.rerun()
            with col2:
                if st.form_submit_button("Cancel", use_container_width=True):
                    st.session_state.show_new_project = False
                    st.rerun()
    
    projects_data = api_get("/projects/")
    projects = projects_data.get("projects", [])
    
    if not projects:
        st.info("No projects yet. Create your first anime film project!")
        return
    
    for project in projects:
        with st.expander(f"🎬 {project['title']} - {project['status']}", expanded=False):
            col1, col2, col3 = st.columns(3)
            with col1:
                st.markdown(f"**Status:** {format_status(project['status'])}", unsafe_allow_html=True)
                st.markdown(f"**Genre:** {project['genre']}")
            with col2:
                st.markdown(f"**Duration:** {project['target_duration']}s")
                st.markdown(f"**Aspect:** {project['aspect_ratio']}")
            with col3:
                st.markdown(f"**Created:** {project['created_at'][:10]}")
                if project.get('final_video_url'):
                    st.markdown(f"✅ **Video Ready**")
            
            btn_col1, btn_col2, btn_col3, btn_col4 = st.columns(4)
            with btn_col1:
                st.button("🎭 Characters", key=f"char_{project['id']}", use_container_width=True,
                          on_click=_go_to, args=("🎭 Character Studio", project['id']))
            with btn_col2:
                st.button("📝 Scenes", key=f"scene_{project['id']}", use_container_width=True,
                          on_click=_go_to, args=("📝 Scene Editor", project['id']))
            with btn_col3:
                st.button("⚙️ Jobs", key=f"job_{project['id']}", use_container_width=True,
                          on_click=_go_to, args=("⚙️ Job Monitor", project['id']))
            with btn_col4:
                if st.button("🗑️ Delete", key=f"del_{project['id']}", use_container_width=True):
                    if api_delete(f"/projects/{project['id']}"):
                        st.success("Deleted")
                        st.rerun()


def render_character_studio():
    project_id = st.session_state.get("selected_project")
    if not project_id:
        st.warning("Select a project first")
        return
    
    st.markdown("## 🎭 Character Studio")
    
    project = api_get(f"/projects/{project_id}")
    st.markdown(f"### Project: {project.get('title', 'Unknown')}")
    
    characters = api_get(f"/projects/{project_id}/characters")
    
    tab1, tab2 = st.tabs(["Characters", "Generate References"])
    
    with tab1:
        with st.expander("➕ Apna Character Banao (Meera / Kabir)", expanded=not characters):
            with st.form("new_character_form"):
                c_name = st.text_input("Name*", placeholder="Meera")
                c_age = st.number_input("Age (adult, 18+)", min_value=18, max_value=100, value=23)
                c_gender = st.selectbox("Gender", ["female", "male", "other"])
                c_desc = st.text_area("Description — face, hair, eyes", placeholder="Beautiful adult woman, long wavy black hair, brown eyes, silver jhumka earrings")
                c_personality = st.text_input("Personality", placeholder="Gentle, emotional, expressive")
                c_voice = st.text_input("Voice Profile", placeholder="young_adult_female_hindi_soft_emotional")
                c_clothing = st.text_input("Clothing — har scene me same", placeholder="Stylish maroon kurti with jeans")
                if st.form_submit_button("Character Banao", use_container_width=True):
                    if c_name and c_desc:
                        result = api_post(f"/projects/{project_id}/characters", {
                            "name": c_name, "age": int(c_age), "gender": c_gender,
                            "description": c_desc, "personality": c_personality or "Gentle, emotional",
                            "voice_profile": c_voice or "young_adult_hindi_soft_emotional",
                            "clothing": c_clothing or "Modern fashionable outfit",
                            "consistent_features": {}
                        })
                        if result:
                            st.success(f"{c_name} ban gaya!")
                            st.rerun()
                    else:
                        st.warning("Name aur Description zaroor bharo")
        if not characters:
            st.info("No characters defined. Create default characters for Aakhri Mulaqat?")
            if st.button("Create Aira & Arjun", use_container_width=True):
                default_chars = [
                    {
                        "name": "Aira",
                        "age": 21,
                        "gender": "female",
                        "description": "Beautiful 21-year-old anime girl with long silky black hair, large expressive brown eyes, elegant facial features, modern fashionable clothing",
                        "personality": "Gentle, emotional, expressive, deeply loving",
                        "voice_profile": "young_adult_female_hindi_soft_emotional",
                        "clothing": "Modern fashionable outfit, elegant style",
                        "consistent_features": {
                            "hair_color": "black",
                            "hair_style": "long_silky",
                            "eye_color": "brown",
                            "eye_shape": "large_expressive"
                        }
                    },
                    {
                        "name": "Arjun",
                        "age": 23,
                        "gender": "male",
                        "description": "Handsome 23-year-old anime boy with black slightly messy hair, deep brown eyes, casual modern clothing",
                        "personality": "Warm, determined, emotionally expressive, deeply loving",
                        "voice_profile": "young_adult_male_hindi_warm_emotional",
                        "clothing": "Casual modern outfit, relaxed style",
                        "consistent_features": {
                            "hair_color": "black",
                            "hair_style": "slightly_messy",
                            "eye_color": "deep_brown",
                            "eye_shape": "deep_expressive"
                        }
                    }
                ]
                for char in default_chars:
                    api_post(f"/projects/{project_id}/characters", char)
                st.success("Default characters created!")
                st.rerun()
        else:
            for char in characters:
                with st.container():
                    st.markdown(f"""
                    <div class="character-card">
                        <h4>{char['name']} ({char['age']}yo {char['gender']})</h4>
                        <p><strong>Voice:</strong> {char['voice_profile']}</p>
                        <p><strong>Clothing:</strong> {char['clothing']}</p>
                        <p>{char['description']}</p>
                        <p><strong>Personality:</strong> {char['personality']}</p>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        if st.button(f"🖼️ Generate Refs", key=f"ref_{char['id']}"):
                            result = api_post(f"/projects/{project_id}/jobs/character-setup", {})
                            if result:
                                st.success("Reference generation started!")
                    with col2:
                        if st.button(f"🔧 Train LoRA", key=f"lora_{char['id']}"):
                            st.info("LoRA training would start here")
                    with col3:
                        if char.get('reference_images'):
                            st.markdown(f"📸 {len(char['reference_images'])} refs")
    
    with tab2:
        st.markdown("### Character Reference Generation")
        st.info("Generate reference images for consistent character appearance across all scenes.")
        
        if st.button("Generate All Character References", use_container_width=True):
            result = api_post(f"/projects/{project_id}/jobs/character-setup", {})
            if result:
                st.success("Job started! Check Job Monitor for progress.")


def render_scene_editor():
    project_id = st.session_state.get("selected_project")
    if not project_id:
        st.warning("Select a project first")
        return
    
    project = api_get(f"/projects/{project_id}")
    st.markdown(f"## 📝 Scene Editor - {project.get('title', 'Unknown')}")
    
    scenes = api_get(f"/projects/{project_id}/scenes/")
    
    if not scenes:
        st.info("No scenes yet. Apni story ka prompt daal kar generate karo.")
        story_concept = st.text_area(
            "Story Prompt — apni kahani yahan likho",
            height=180,
            placeholder="Baarish ki raat, railway station, Meera aur Kabir 5 saal baad milte hain...",
        )
        story_genre = st.selectbox("Genre", ["Romantic Drama", "Action", "Comedy", "Fantasy", "Sci-Fi", "Slice of Life"], key="story_genre")
        story_duration = st.number_input("Duration (seconds)", min_value=60, max_value=300, value=int(project.get("target_duration", 90)), key="story_duration")
        if st.button("✨ Meri Story Generate Karo", use_container_width=True):
            if story_concept.strip():
                with st.spinner("Story ban rahi hai, Hindi dialogue ke saath..."):
                    result = api_post(f"/projects/{project_id}/generate-story", {
                        "story_concept": story_concept,
                        "genre": story_genre,
                        "target_duration": int(story_duration)
                    })
                if result:
                    create_result = api_post(f"/projects/{project_id}/create-from-story", result)
                    if create_result:
                        st.success("Story ban gayi! Scenes neeche dikhenge.")
                        st.rerun()
            else:
                st.warning("Pehle story prompt likho")
        st.markdown("---")
        
        if st.button("🎬 Generate Sample Story (Aakhri Mulaqat)", use_container_width=True):
            result = api_post(f"/projects/{project_id}/generate-story", {
                "story_concept": "Aakhri Mulaqat",
                "genre": "Romantic Drama",
                "target_duration": 65
            })
            if result:
                create_result = api_post(f"/projects/{project_id}/create-from-story", result)
                if create_result:
                    st.success("Sample story generated!")
                    st.rerun()
        return
    
    for scene in scenes:
        with st.expander(f"Scene {scene['scene_number']} ({scene['start_time']:.1f}s - {scene['end_time']:.1f}s) - {scene['status']}", expanded=True):
            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.markdown(f"**Visual:** {scene['visual_description']}")
                st.markdown(f"**Camera:** {scene['camera_direction']}")
                st.markdown(f"**Lighting:** {scene['lighting']}")
                st.markdown(f"**Image Prompt:** {scene['image_prompt']}")
                st.markdown(f"**Video Prompt:** {scene['video_prompt']}")
                
                if scene.get('generated_image_url'):
                    st.image(scene['generated_image_url'], caption="Generated Image", width=300)
                
                if scene.get('generated_video_url'):
                    st.video(scene['generated_video_url'])
            
            with col2:
                st.markdown("**Characters in Scene:**")
                for sc in scene.get('scene_characters', []):
                    char = sc.get('character', {})
                    st.markdown(f"- {char.get('name', 'Unknown')}: {sc.get('expression', 'neutral')}")
                
                st.markdown("**Dialogues:**")
                for dlg in scene.get('dialogues', []):
                    emotion = dlg.get('emotion', 'neutral')
                    st.markdown(f"""
                    <div class="dialogue-box">
                        <strong>{dlg['character_name']}</strong>
                        <span class="emotion-tag">{emotion}</span>
                        <br>{dlg['text_hindi']}
                        <br><small>{dlg['start_time']:.1f}s - {dlg['end_time']:.1f}s</small>
                    </div>
                    """, unsafe_allow_html=True)
                
                btn_cols = st.columns(3)
                with btn_cols[0]:
                    if st.button("🖼️ Gen Image", key=f"img_{scene['id']}"):
                        result = api_post(f"/projects/{project_id}/jobs/scene-generation", {})
                        if result:
                            st.success("Started!")
                with btn_cols[1]:
                    if st.button("🎬 Gen Video", key=f"vid_{scene['id']}"):
                        st.info("Video generation would start")
                with btn_cols[2]:
                    if st.button("🎤 Gen Audio", key=f"aud_{scene['id']}"):
                        result = api_post(f"/projects/{project_id}/jobs/audio-generation", {})
                        if result:
                            st.success("Started!")


def render_job_monitor():
    project_id = st.session_state.get("selected_project")
    if not project_id:
        st.warning("Select a project first")
        return
    
    project = api_get(f"/projects/{project_id}")
    st.markdown(f"## ⚙️ Job Monitor - {project.get('title', 'Unknown')}")
    
    col1, col2 = st.columns([3, 1])
    with col2:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()
    
    jobs = api_get(f"/projects/{project_id}/jobs/")
    
    if not jobs:
        st.info("No jobs yet. Start a pipeline from the actions below.")
    else:
        for job in jobs:
            with st.container():
                st.markdown(f"""
                <div class="job-progress">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <div>
                            <strong>{job['job_type'].replace('_', ' ').title()}</strong>
                            <span class="status-badge status-{job['status'].lower()}">{job['status']}</span>
                        </div>
                        <div>{job['progress']}%</div>
                    </div>
                    <div style="margin-top: 0.5rem;">
                        <div style="background: #e0e0e0; border-radius: 10px; height: 8px;">
                            <div style="background: #667eea; border-radius: 10px; height: 100%; width: {job['progress']}%;"></div>
                        </div>
                        <small>{job.get('current_step', '')} | {job['completed_steps']}/{job['total_steps']} steps</small>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                if job['status'] == 'failed':
                    st.error(f"Error: {job.get('error_message', 'Unknown error')}")
                
                if job['status'] == 'completed' and job.get('result_data'):
                    st.json(job['result_data'])
    
    st.markdown("---")
    st.markdown("### Pipeline Actions")
    
    action_cols = st.columns(4)
    with action_cols[0]:
        if st.button("🎬 Full Pipeline", use_container_width=True):
            result = api_post(f"/projects/{project_id}/jobs/full-pipeline", {})
            if result:
                st.success("Full pipeline started!")
                st.rerun()
    with action_cols[1]:
        if st.button("📝 Story Gen", use_container_width=True):
            result = api_post(f"/projects/{project_id}/jobs/story-generation", {"story_concept": "Aakhri Mulaqat"})
            if result:
                st.success("Started!")
                st.rerun()
    with action_cols[2]:
        if st.button("🎭 Char Setup", use_container_width=True):
            result = api_post(f"/projects/{project_id}/jobs/character-setup", {})
            if result:
                st.success("Started!")
                st.rerun()
    with action_cols[3]:
        if st.button("🎬 Scene Gen", use_container_width=True):
            result = api_post(f"/projects/{project_id}/jobs/scene-generation", {})
            if result:
                st.success("Started!")
                st.rerun()
    
    action_cols2 = st.columns(4)
    with action_cols2[0]:
        if st.button("🎤 Audio Gen", use_container_width=True):
            result = api_post(f"/projects/{project_id}/jobs/audio-generation", {})
            if result:
                st.success("Started!")
                st.rerun()
    with action_cols2[1]:
        if st.button("👄 Lip-Sync", use_container_width=True):
            result = api_post(f"/projects/{project_id}/jobs/lipsync", {})
            if result:
                st.success("Started!")
                st.rerun()
    with action_cols2[2]:
        if st.button("🎞️ Final Render", use_container_width=True):
            result = api_post(f"/projects/{project_id}/jobs/final-render", {})
            if result:
                st.success("Started!")
                st.rerun()
    with action_cols2[3]:
        if project.get('final_video_url'):
            st.success("✅ Video Ready!")
            st.markdown(f"[Download Video]({project['final_video_url']})")
    
    st.markdown("---")
    st.markdown("### 🎬 Long Video & Batch Generation")
    
    # Long Video Generation
    long_cols = st.columns([2, 1, 1])
    with long_cols[0]:
        target_duration = st.number_input(
            "Target Duration (seconds)", 
            min_value=60, max_value=1800, value=300, step=30,
            help="5-30 minutes (60-1800 seconds)"
        )
    with long_cols[1]:
        segment_duration = st.number_input(
            "Segment Duration (seconds)", 
            min_value=5, max_value=15, value=10, step=1
        )
    with long_cols[2]:
        if st.button("🎬 Generate Long Video", use_container_width=True):
            result = api_post(
                f"/projects/{project_id}/jobs/long-video", 
                {"target_duration": target_duration, "segment_duration": segment_duration}
            )
            if result:
                st.success(f"Long video pipeline started ({target_duration}s)!")
                st.rerun()
    
    st.markdown("---")
    
    # Batch Generation
    st.markdown("#### 📦 Batch Generation (Multiple Projects)")
    batch_cols = st.columns([2, 1, 1])
    with batch_cols[0]:
        job_type = st.selectbox(
            "Job Type", 
            ["full_pipeline", "scene_generation", "audio_generation", "lipsync", "final_render"],
            key="batch_job_type"
        )
    with batch_cols[1]:
        priority = st.selectbox("Priority", ["high", "normal", "low"], key="batch_priority")
    with batch_cols[2]:
        if st.button("🚀 Queue Batch", use_container_width=True):
            # Get all projects
            all_projects = api_get("/projects/")
            project_ids = [p['id'] for p in all_projects.get('projects', [])]
            
            if project_ids:
                result = api_post("/batch/jobs", {
                    "project_ids": project_ids,
                    "job_type": job_type,
                    "priority": priority
                })
                if result:
                    st.success(f"Batch queued for {len(project_ids)} projects!")
                    st.rerun()
            else:
                st.warning("No projects to batch process")
    
    # Batch Status
    if st.button("📊 Check Batch Status"):
        batch_status = api_get("/batch/jobs/status")
        if batch_status:
            st.json(batch_status)


def render_providers_page():
    st.markdown("## 🔧 Provider Status")
    
    if st.button("🔄 Check All Providers", use_container_width=True):
        st.session_state.refresh_providers = True
    
    providers_data = api_get("/providers/status")
    
    if not providers_data:
        st.error("Could not fetch provider status")
        return
    
    st.markdown("### Default Providers")
    defaults = providers_data.get("defaults", {})
    for category, provider in defaults.items():
        st.markdown(f"- **{category.upper()}**: {provider}")
    
    st.markdown("### Provider Health")
    status = providers_data.get("status", {})
    
    for provider_key, health in status.items():
        category, name = provider_key.split(":", 1)
        healthy = health.get("healthy", False)
        status_icon = "✅" if healthy else "❌"
        
        with st.expander(f"{status_icon} {category.upper()}: {name}"):
            st.json(health)
    
    st.markdown("---")
    st.markdown("### TTS Voices")
    tts_provider = st.selectbox("Select TTS Provider", ["elevenlabs", "minimax", "google"])
    if st.button("Fetch Voices"):
        voices_data = api_get(f"/providers/tts/voices?provider={tts_provider}")
        if voices_data:
            st.json(voices_data)


def main():
    render_header()
    page = render_sidebar()
    
    if st.session_state.get("load_sample"):
        st.session_state.load_sample = False
        result = api_post("/projects/", {
            "title": "Aakhri Mulaqat - The Last Promise",
            "description": "Aira and Arjun have been best friends for years and secretly love each other. One evening, Arjun discovers Aira is leaving the city without telling him. He rushes to the railway station.",
            "genre": "Romantic Drama",
            "target_duration": 65
        })
        if result:
            st.session_state.selected_project = result['id']
            st.success("Sample project created! Generating story...")
            story_result = api_post(f"/projects/{result['id']}/generate-story", {
                "story_concept": "Aakhri Mulaqat"
            })
            if story_result:
                create_result = api_post(f"/projects/{result['id']}/create-from-story", story_result)
                if create_result:
                    st.success("Sample episode ready!")
                    st.rerun()
    
    if page == "📋 Projects":
        render_projects_page()
    elif page == "🎭 Character Studio":
        render_character_studio()
    elif page == "📝 Scene Editor":
        render_scene_editor()
    elif page == "⚙️ Job Monitor":
        render_job_monitor()
    elif page == "🔧 Providers":
        render_providers_page()


if __name__ == "__main__":
    main()