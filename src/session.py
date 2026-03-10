"""
src/session.py
--------------
Orchestrates mic -> VOSK -> output.
Includes: noise gate, hallucination filter, Windows ANSI fix.
"""
from __future__ import annotations
import logging, os, queue, sys, threading, time
from typing import Callable, Optional
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from transcriber import VoskTranscriber, TranscriptResult
from microphone  import MicrophoneStream
from formatter   import TranscriptExporter, format_final_line

# Windows: enable ANSI escape codes for in-place line updates
if os.name == "nt":
    import ctypes
    ctypes.windll.kernel32.SetConsoleMode(ctypes.windll.kernel32.GetStdHandle(-10), 7)

logger = logging.getLogger(__name__)

NOISE_GATE_RMS = 300
_HALLUCINATIONS = {"the","a","an","and","or","but","in","on","at","to","of","it","is","i","uh","um","hm","mm"}

def _rms(pcm: bytes) -> float:
    s = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    return float(np.sqrt(np.mean(s**2))) if len(s) else 0.0

def _is_hallucination(text: str) -> bool:
    words = text.lower().split()
    return not words or (len(words) <= 2 and all(w in _HALLUCINATIONS for w in words))

class RealtimeSession:
    def __init__(self, model_path, device_index=None, export_path=None,
                 export_fmt="txt", show_partials=True, noise_gate=NOISE_GATE_RMS,
                 on_final: Optional[Callable[[str, float, float], None]] = None):
        self._q             = queue.Queue()
        self._transcriber   = VoskTranscriber(model_path)
        self._mic           = MicrophoneStream(self._q, device_index=device_index)
        self._exporter      = TranscriptExporter(export_path, fmt=export_fmt)
        self._show_partials = show_partials
        self._noise_gate    = noise_gate
        self._on_final      = on_final
        self._stop          = threading.Event()
        self._session_start = 0.0

    def start(self):
        self._session_start = time.time()
        self._mic.start()

    def stop(self):
        self._stop.set()
        self._mic.stop()
        r = self._transcriber.flush()
        if r and r.text and not _is_hallucination(r.text):
            self._handle_final(r, time.time())

    def run_forever(self):
        self.start()
        print("\n  Listening ... (Ctrl-C to stop)\n")
        if self._noise_gate > 0:
            logger.info("Noise gate: RMS threshold = %d", self._noise_gate)
        try:
            self._recognition_loop()
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()
            print("\n\nSession ended.")
            if self._exporter._path:
                print(f"Transcript saved -> {self._exporter._path}")

    def _recognition_loop(self):
        utt_start = None
        while not self._stop.is_set():
            try:
                chunk = self._q.get(timeout=0.3)
            except queue.Empty:
                continue
            now = time.time()
            if _rms(chunk) < self._noise_gate:
                if utt_start is None: continue
            else:
                if utt_start is None: utt_start = now
            r = self._transcriber.feed(chunk)
            if r is None: continue
            r.timestamp = now
            if r.is_final:
                start = utt_start or now
                utt_start = None
                if not _is_hallucination(r.text):
                    self._handle_final(r, start)
                elif self._show_partials:
                    sys.stdout.write("\033[2K\r"); sys.stdout.flush()
            elif self._show_partials and len(r.text.split()) >= 2:
                self._print_partial(r)

    def _handle_final(self, r: TranscriptResult, start: float):
        if self._show_partials:
            sys.stdout.write("\033[2K\r"); sys.stdout.flush()
        print(format_final_line(r.text, start, r.timestamp, self._session_start))
        self._exporter.add(r.text, start, r.timestamp, self._session_start)
        if self._on_final:
            self._on_final(r.text, start - self._session_start, r.timestamp - self._session_start)

    def _print_partial(self, r: TranscriptResult):
        offset = r.timestamp - self._session_start
        h, rem = divmod(int(offset), 3600); m, s = divmod(rem, 60)
        sys.stdout.write(f"\033[2K\r[{h:02d}:{m:02d}:{s:02d}] ... {r.text}")
        sys.stdout.flush()
