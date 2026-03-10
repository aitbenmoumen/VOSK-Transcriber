"""
src/microphone.py
-----------------
Mic capture — auto-detects sounddevice (preferred) or pyaudio.
Install: pip install sounddevice   OR   pip install pyaudio
"""
from __future__ import annotations
import logging, queue, threading
from typing import Optional
import numpy as np

logger     = logging.getLogger(__name__)
SAMPLE_RATE = 16_000
FRAMES      = 2_000   # samples per chunk

def _detect_backend() -> str:
    try:
        import sounddevice; return "sounddevice"
    except ImportError: pass
    try:
        import pyaudio; return "pyaudio"
    except ImportError: pass
    raise ImportError("No audio backend. Run: pip install sounddevice")

class _SoundDeviceStream:
    def __init__(self, q, device):
        self._q = q; self._device = device; self._stream = None
    def start(self):
        import sounddevice as sd
        def _cb(indata, frames, time, status):
            self._q.put((indata[:, 0] * 32767).astype(np.int16).tobytes())
        self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            blocksize=FRAMES, device=self._device, callback=_cb)
        self._stream.start()
        logger.info("Mic open via sounddevice (device=%s)", self._device or "default")
    def stop(self):
        if self._stream: self._stream.stop(); self._stream.close()

class _PyAudioStream:
    def __init__(self, q, device):
        self._q = q; self._device = device; self._pa = None; self._stream = None
        self._stop_ev = threading.Event()
    def start(self):
        import pyaudio
        self._pa = pyaudio.PyAudio()
        self._stream = self._pa.open(format=pyaudio.paInt16, channels=1, rate=SAMPLE_RATE,
            input=True, input_device_index=self._device, frames_per_buffer=FRAMES,
            stream_callback=lambda d,f,t,s: (self._q.put(d), pyaudio.paContinue)[1:])
        self._stream.start_stream()
        logger.info("Mic open via pyaudio (device=%s)", self._device or "default")
    def stop(self):
        self._stop_ev.set()
        if self._stream: self._stream.stop_stream(); self._stream.close()
        if self._pa: self._pa.terminate()

class MicrophoneStream:
    def __init__(self, audio_queue: queue.Queue, device_index: Optional[int] = None):
        backend = _detect_backend()
        logger.info("Audio backend: %s", backend)
        self._impl = _SoundDeviceStream(audio_queue, device_index) if backend == "sounddevice" \
                     else _PyAudioStream(audio_queue, device_index)
    def start(self): self._impl.start(); return self
    def stop(self):  self._impl.stop()

def list_input_devices():
    backend = _detect_backend()
    print(f"\nAvailable audio input devices (backend: {backend}):\n")
    if backend == "sounddevice":
        import sounddevice as sd
        default_in = sd.default.device[0]
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0:
                print(f"  [{i}] {d['name']}{' <- default' if i == default_in else ''}")
    else:
        import pyaudio; pa = pyaudio.PyAudio()
        for i in range(pa.get_device_count()):
            info = pa.get_device_info_by_index(i)
            if info["maxInputChannels"] > 0:
                print(f"  [{i}] {info['name']}{' <- default' if i == pa.get_default_input_device_info()['index'] else ''}")
        pa.terminate()
    print()
