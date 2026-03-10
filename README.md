# VOSK Real-Time Transcription

Fully offline speech-to-text. No API key needed for transcription.

## Structure
```
vosk_project/
├── src/
│   ├── transcriber.py    VOSK model download + recognizer
│   ├── microphone.py     Mic capture (sounddevice / pyaudio)
│   ├── formatter.py      .txt / .srt export
│   ├── session.py        Core engine (noise gate, filters)
│   ├── main.py           Standalone CLI
│   ├── agent_client.py   HTTP client for the AI agent API
│   ├── agent_bridge.py   Mic -> VOSK -> AI Agent
│   ├── mcp_server.py     FastMCP server (7 tools)
│   └── tunnel.py         MCP + localtunnel/cloudflared
├── models/               Auto-created on first run
├── output/               Saved transcripts
├── .env                  Your config
├── requirements.txt
└── README.md
```

## Installation
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
pip install sounddevice        # audio backend (Windows recommended)
```

## Usage

### 1. Standalone mic transcription
```bash
python src/main.py
python src/main.py --model en-large --export output/session.txt
```

### 2. Stream speech to AI agent  ← main use case
```bash
# Fill .env first (AGENT_API_URL and AGENT_API_KEY)
python src/agent_bridge.py
python src/agent_bridge.py --session my-meeting --model en-large
```

### 3. MCP server (Claude Desktop / remote)
```bash
python src/mcp_server.py                   # stdio
python src/tunnel.py --subdomain my-vosk  # remote via tunnel
```

## .env
```
AGENT_API_URL=https://studio-api.ai.syntax-rnd.com/api/v1/agents/<id>/invoke
AGENT_API_KEY=your-key-here
VOSK_MODELS_DIR=models
```

## Models
| Key       | Size    | Language |
|-----------|---------|----------|
| en-small  | ~40 MB  | English (fast) |
| en-large  | ~1.8 GB | English (best) |
| fr-small  | ~41 MB  | French |
| de-small  | ~45 MB  | German |
| es-small  | ~39 MB  | Spanish |
| ar        | ~318 MB | Arabic |

## Tuning
| Problem              | Fix                          |
|----------------------|------------------------------|
| "the/a" spam         | `--noise-gate 500`           |
| Speech cut off       | `--noise-gate 150`           |
| Wrong mic            | `--list-devices` then `--device N` |
