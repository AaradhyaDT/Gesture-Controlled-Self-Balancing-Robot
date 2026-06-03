@echo off
set ANTHROPIC_BASE_URL=http://localhost:11434/v1
set ANTHROPIC_API_KEY=
set CLAUDE_CODE_MODEL=qwen2.5-coder:7b
set CLAUDE_SMALL_FAST_MODEL=qwen2.5-coder:7b
claude --model qwen2.5-coder:7b
pause
```

Also make sure **Ollama is running first** before launching the `.bat`. You can verify by opening a browser and going to:
```
http://localhost:11434