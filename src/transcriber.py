"""
src/transcriber.py
------------------
VOSK model downloader and streaming recognizer wrapper.
"""
from __future__ import annotations
import json, logging, time, urllib.request, zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
CHUNK_SIZE  = 4_000

VOSK_MODELS = {
    "en-small": {"url": "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",  "name": "vosk-model-small-en-us-0.15",  "size": "~40 MB"},
    "en-large": {"url": "https://alphacephei.com/vosk/models/vosk-model-en-us-0.22.zip",         "name": "vosk-model-en-us-0.22",         "size": "~1.8 GB"},
    "fr-small": {"url": "https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip",      "name": "vosk-model-small-fr-0.22",      "size": "~41 MB"},
    "de-small": {"url": "https://alphacephei.com/vosk/models/vosk-model-small-de-0.15.zip",      "name": "vosk-model-small-de-0.15",      "size": "~45 MB"},
    "es-small": {"url": "https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip",      "name": "vosk-model-small-es-0.42",      "size": "~39 MB"},
    "ar":       {"url": "https://alphacephei.com/vosk/models/vosk-model-ar-mgb2-0.4.zip",        "name": "vosk-model-ar-mgb2-0.4",        "size": "~318 MB"},
}

@dataclass
class TranscriptResult:
    text:      str
    is_final:  bool
    timestamp: float = field(default_factory=time.time)
    words:     List[dict] = field(default_factory=list)

class ModelManager:
    def __init__(self, models_dir: str = "models"):
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)

    def get_model_path(self, model_key: str) -> Path:
        if model_key not in VOSK_MODELS:
            raise ValueError(f"Unknown model '{model_key}'. Available: {', '.join(VOSK_MODELS)}")
        info      = VOSK_MODELS[model_key]
        model_dir = self.models_dir / info["name"]
        if model_dir.exists():
            logger.info("Model '%s' already downloaded.", model_key)
            return model_dir
        print(f"\n  Downloading VOSK model '{model_key}' ({info['size']}) ...")
        zip_path = self.models_dir / f"{info['name']}.zip"
        urllib.request.urlretrieve(info["url"], zip_path,
            reporthook=lambda c,b,t: print(f"\r    {min(int(c*b*100/t),100)}%", end="", flush=True))
        print()
        print("    Extracting ...", end=" ", flush=True)
        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(self.models_dir)
        print("done.")
        zip_path.unlink()
        print(f"  Model ready at: {model_dir}\n")
        return model_dir

    def list_downloaded(self) -> List[str]:
        return [k for k, v in VOSK_MODELS.items() if (self.models_dir / v["name"]).exists()]

class VoskTranscriber:
    def __init__(self, model_path: str, word_timestamps: bool = True):
        from vosk import Model, KaldiRecognizer, SetLogLevel
        SetLogLevel(-1)
        path = Path(model_path)
        if not path.exists():
            raise FileNotFoundError(f"VOSK model not found: {path}")
        logger.info("Loading VOSK model ...")
        model = Model(str(path))
        self._rec = KaldiRecognizer(model, SAMPLE_RATE)
        self._rec.SetWords(word_timestamps)
        logger.info("VOSK model loaded.")

    def feed(self, pcm_bytes: bytes) -> Optional[TranscriptResult]:
        if self._rec.AcceptWaveform(pcm_bytes):
            data = json.loads(self._rec.Result())
            text = data.get("text", "").strip()
            return TranscriptResult(text=text, is_final=True, words=data.get("result", [])) if text else None
        else:
            data = json.loads(self._rec.PartialResult())
            text = data.get("partial", "").strip()
            return TranscriptResult(text=text, is_final=False) if text else None

    def flush(self) -> Optional[TranscriptResult]:
        data = json.loads(self._rec.FinalResult())
        text = data.get("text", "").strip()
        return TranscriptResult(text=text, is_final=True, words=data.get("result", [])) if text else None
