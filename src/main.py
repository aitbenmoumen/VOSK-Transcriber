"""
src/main.py  —  Standalone CLI transcription
Usage: python src/main.py [options]
  --model       en-small | en-large | fr-small | de-small | es-small | ar
  --export      output/session.txt  (or .srt with --fmt srt)
  --noise-gate  RMS threshold (default 300, raise to suppress noise)
  --no-partials Only show final sentences
  --device      Microphone device index (see --list-devices)
  --list-devices
  --list-models
"""
from __future__ import annotations
import argparse, logging, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv; load_dotenv()

_ROOT        = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MODELS_DIR  = os.path.join(_ROOT, "models")

def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group()
    g.add_argument("--model",       default="en-small")
    g.add_argument("--model-path",  default=None)
    p.add_argument("--export",      default=None)
    p.add_argument("--fmt",         default="txt", choices=["txt","srt"])
    p.add_argument("--models-dir",  default=_MODELS_DIR)
    p.add_argument("--device",      default=None, type=int)
    p.add_argument("--noise-gate",  default=300, type=int)
    p.add_argument("--no-partials", action="store_true")
    p.add_argument("--list-devices",action="store_true")
    p.add_argument("--list-models", action="store_true")
    args = p.parse_args()

    if args.list_devices:
        from microphone import list_input_devices; list_input_devices(); return
    if args.list_models:
        from transcriber import VOSK_MODELS, ModelManager
        mgr = ModelManager(args.models_dir); dl = set(mgr.list_downloaded())
        print("\nAvailable models:\n")
        for k, v in VOSK_MODELS.items():
            print(f"  {k:<12} {v['size']}{'  [downloaded]' if k in dl else ''}")
        print(); return

    if args.model_path:
        from pathlib import Path; model_path = Path(args.model_path)
        if not model_path.exists(): print(f"Not found: {model_path}"); sys.exit(1)
    else:
        from transcriber import ModelManager
        model_path = ModelManager(args.models_dir).get_model_path(args.model)

    from session import RealtimeSession
    RealtimeSession(
        model_path    = str(model_path),
        device_index  = args.device,
        export_path   = args.export,
        export_fmt    = args.fmt,
        show_partials = not args.no_partials,
        noise_gate    = args.noise_gate,
    ).run_forever()

if __name__ == "__main__": main()
