"""
src/mcp_server.py  —  FastMCP server exposing VOSK as MCP tools
Usage:
  python src/mcp_server.py              # stdio (Claude Desktop)
  python src/mcp_server.py --http       # HTTP/SSE (for tunnel/remote)
  python src/mcp_server.py --http --port 8000

Tools: start_transcription, stop_transcription, get_transcript,
       get_status, list_models, list_devices, download_model
"""
from __future__ import annotations
import argparse, logging, os, sys, threading, time
from pathlib import Path
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv; load_dotenv()
from mcp.server.fastmcp import FastMCP

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

_ROOT       = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MODELS_DIR = Path(os.environ.get("VOSK_MODELS_DIR", os.path.join(_ROOT, "models")))

mcp = FastMCP("vosk-transcription")

_lock            = threading.Lock()
_session         = None
_transcript_lines: list[str] = []
_session_start   = 0.0
_is_running      = False

def _hms(s):
    h,r=divmod(int(s),3600); m,sec=divmod(r,60); return f"{h:02d}:{m:02d}:{sec:02d}"

def _on_final(text, start, end):
    with _lock: _transcript_lines.append(f"[{_hms(start)} - {_hms(end)}] {text}")

def _resolve_model(key):
    from transcriber import ModelManager
    return ModelManager(models_dir=_MODELS_DIR).get_model_path(key)

@mcp.tool()
def start_transcription(model: str = "en-small", device_index: Optional[int] = None,
                         noise_gate: int = 300, export_path: Optional[str] = None) -> str:
    """Start a live mic transcription session in the background."""
    global _session, _transcript_lines, _session_start, _is_running
    with _lock:
        if _is_running: return "A session is already running. Call stop_transcription first."
    try:
        model_path = _resolve_model(model)
    except Exception as e: return f"Failed to load model: {e}"
    try:
        from session import RealtimeSession
        with _lock: _transcript_lines=[]; _session_start=time.time(); _is_running=True
        _session = RealtimeSession(str(model_path), device_index=device_index,
            export_path=export_path, show_partials=False, noise_gate=noise_gate, on_final=_on_final)
        def _run():
            global _is_running
            try: _session.start(); _session._recognition_loop()
            except Exception as e: logger.error("Session error: %s", e)
            finally:
                with _lock: _is_running=False
        threading.Thread(target=_run, daemon=True).start()
        return f"Transcription started.\n  Model: {model}\n  Device: {device_index or 'default'}\n  Noise gate: {noise_gate}"
    except Exception as e:
        with _lock: _is_running=False
        return f"Failed to start: {e}"

@mcp.tool()
def stop_transcription() -> str:
    """Stop the session and return the full transcript."""
    global _session, _is_running
    with _lock:
        if not _is_running and _session is None: return "No session running."
    if _session: _session.stop()
    with _lock:
        _is_running=False; lines=list(_transcript_lines)
    return f"Session stopped. {len(lines)} segment(s).\n\n=== TRANSCRIPT ===\n" + "\n".join(lines)

@mcp.tool()
def get_transcript() -> str:
    """Get the transcript so far without stopping."""
    with _lock: running=_is_running; lines=list(_transcript_lines)
    return f"Status: {'LIVE' if running else 'stopped'} | {len(lines)} segment(s)\n\n" + "\n".join(lines)

@mcp.tool()
def get_status() -> str:
    """Check if a session is running."""
    with _lock: running=_is_running; count=len(_transcript_lines); elapsed=time.time()-_session_start if _session_start else 0
    if running:
        h,r=divmod(int(elapsed),3600); m,s=divmod(r,60)
        return f"RUNNING | Duration: {h:02d}:{m:02d}:{s:02d} | Segments: {count}"
    return f"No active session. Last session: {count} segment(s)."

@mcp.tool()
def list_models() -> str:
    """List available VOSK models."""
    from transcriber import VOSK_MODELS, ModelManager
    dl = set(ModelManager(_MODELS_DIR).list_downloaded())
    return "\n".join([f"  {k:<12} {v['size']}{'  [downloaded]' if k in dl else ''}" for k,v in VOSK_MODELS.items()])

@mcp.tool()
def list_devices() -> str:
    """List audio input devices on the server."""
    try:
        import sounddevice as sd; devices=sd.query_devices(); default_in=sd.default.device[0]
        return "\n".join([f"  [{i}] {d['name']}{' <- default' if i==default_in else ''}"
            for i,d in enumerate(devices) if d["max_input_channels"]>0])
    except Exception as e: return f"Could not list devices: {e}"

@mcp.tool()
def download_model(model: str = "en-small") -> str:
    """Pre-download a VOSK model."""
    try: return f"Model '{model}' ready at: {_resolve_model(model)}"
    except Exception as e: return f"Failed: {e}"

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--http",  action="store_true")
    p.add_argument("--host",  default="0.0.0.0")
    p.add_argument("--port",  default=8000, type=int)
    args = p.parse_args()
    if args.http:
        logger.info("HTTP/SSE mode on %s:%d", args.host, args.port)
        mcp.run(transport="sse", host=args.host, port=args.port)
    else:
        logger.info("Starting in stdio mode")
        mcp.run(transport="stdio")
