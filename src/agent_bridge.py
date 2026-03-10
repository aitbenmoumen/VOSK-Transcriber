"""
src/agent_bridge.py  —  Stream mic -> VOSK -> AI Agent API
Usage: python src/agent_bridge.py [options]
  --model       en-small | en-large | ...  (default: en-small)
  --session     custom session ID (auto-generated if omitted)
  --noise-gate  RMS threshold (default 300)
  --device      mic device index
  --no-console  silent mode
"""
from __future__ import annotations
import argparse, logging, os, sys
from uuid import uuid4

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv; load_dotenv()

_ROOT       = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MODELS_DIR = os.path.join(_ROOT, "models")

def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    p = argparse.ArgumentParser(description="Stream VOSK transcription to AI agent")
    p.add_argument("--api-url",    default=os.environ.get("AGENT_API_URL"))
    p.add_argument("--api-key",    default=os.environ.get("AGENT_API_KEY"))
    p.add_argument("--session",    default=None)
    p.add_argument("--model",      default="en-small")
    p.add_argument("--models-dir", default=_MODELS_DIR)
    p.add_argument("--device",     default=None, type=int)
    p.add_argument("--noise-gate", default=300, type=int)
    p.add_argument("--no-console", action="store_true")
    args = p.parse_args()

    if not args.api_url:
        print("\nMissing AGENT_API_URL — set it in .env or pass --api-url\n"); sys.exit(1)
    if not args.api_key:
        print("\nMissing AGENT_API_KEY — set it in .env or pass --api-key\n"); sys.exit(1)

    from agent_client import AgentClient, AgentMessage
    from session      import RealtimeSession
    from transcriber  import ModelManager

    session_id = args.session or f"vosk-{uuid4().hex[:8]}"
    seq        = 0
    client     = AgentClient(api_url=args.api_url, api_key=args.api_key, session_id=session_id)
    model_path = ModelManager(args.models_dir).get_model_path(args.model)

    def on_final(text: str, start: float, end: float):
        nonlocal seq; seq += 1
        client.send(AgentMessage(text=text, start=start, end=end, seq=seq))

    print(f"\n  Agent API  : {args.api_url}")
    print(f"  Session ID : {session_id}")
    print(f"  Model      : {args.model}")

    RealtimeSession(
        model_path    = str(model_path),
        device_index  = args.device,
        show_partials = not args.no_console,
        noise_gate    = args.noise_gate,
        on_final      = on_final,
    ).run_forever()

    client.stop()

if __name__ == "__main__": main()
