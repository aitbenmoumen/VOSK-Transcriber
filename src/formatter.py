"""
src/formatter.py
----------------
Format transcript segments and export to .txt or .srt files.
"""
from __future__ import annotations
from datetime import timedelta
from pathlib import Path
from typing import List

def _hms(seconds: float) -> str:
    h, rem = divmod(int(max(0, seconds)), 3600)
    m, s   = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def _srt_ts(seconds: float) -> str:
    ms = int(max(0, seconds) * 1000)
    h, rem = divmod(ms, 3_600_000); m, rem = divmod(rem, 60_000); s, ms = divmod(rem, 1_000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def format_final_line(text, start, end, session_start, speaker=None):
    tag = f"{speaker}: " if speaker else ""
    return f"[{_hms(start - session_start)} - {_hms(end - session_start)}] {tag}{text}"

class TranscriptExporter:
    def __init__(self, path=None, fmt="txt"):
        self._path = Path(path) if path else None
        self._fmt  = fmt
        self._idx  = 1
        if self._path:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text("", encoding="utf-8")

    def add(self, text, start, end, session_start, speaker=None):
        if not self._path: return
        with open(self._path, "a", encoding="utf-8") as f:
            if self._fmt == "srt":
                s = start - session_start; e = end - session_start
                tag = f"[{speaker}] " if speaker else ""
                f.write(f"{self._idx}\n{_srt_ts(s)} --> {_srt_ts(e)}\n{tag}{text}\n\n")
                self._idx += 1
            else:
                f.write(format_final_line(text, start, end, session_start, speaker) + "\n")
