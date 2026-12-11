@echo off
echo Starting AI Anime Film Studio...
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
echo Starting services with Docker Compose...
docker-compose up -d --build

echo.
echo Services starting...
echo Frontend: http://localhost:8501
echo Backend API: http://localhost:8000
echo API Docs: http://localhost:8000/docs
echo.
echo Press any key to exit...
pause