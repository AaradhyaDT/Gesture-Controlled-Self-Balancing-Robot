@echo off
start ollama serve
timeout /t 3 /nobreak >nul
set OLLAMA_API_BASE=http://localhost:11434
cd /d %~dp0
aider --model ollama/qwen2.5-coder:7b --no-show-model-warnings
pause