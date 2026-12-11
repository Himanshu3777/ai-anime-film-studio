@echo off
echo Starting AI Anime Film Studio (Development Mode)...
echo.

echo Checking .env file...
if not exist .env (
    echo Creating .env from .env.example...
    copy .env.example .env
    echo.
    echo IMPORTANT: Please edit .env and add your API keys!
    echo.
    pause
)

echo.
echo Starting Redis...
start "Redis" docker run -d -p 6379:6379 --name anime-redis redis:7-alpine

echo.
echo Starting Backend API...
cd backend
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)
call venv\Scripts\activate
pip install -r requirements.txt -q
start "Backend" cmd /k "uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
cd ..

echo.
echo Starting Celery Worker...
cd backend
call venv\Scripts\activate
start "Worker" cmd /k "celery -A app.tasks.celery_app worker --loglevel=info --concurrency=2"
cd ..

echo.
echo Starting Frontend...
cd frontend
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)
call venv\Scripts\activate
pip install -r requirements.txt -q
start "Frontend" cmd /k "streamlit run app.py --server.port=8501"
cd ..

echo.
echo All services started!
echo Frontend: http://localhost:8501
echo Backend API: http://localhost:8000
echo API Docs: http://localhost:8000/docs
echo.
pause