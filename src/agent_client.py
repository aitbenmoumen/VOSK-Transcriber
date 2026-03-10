"""
src/agent_client.py
-------------------
Sends transcript segments to the remote AI agent API.
Runs in a background thread — transcription is never blocked by network.
"""
from __future__ import annotations
import logging, os, queue, threading, time
from dataclasses import dataclass, field
from typing import Optional
import requests

logger = logging.getLogger(__name__)

@dataclass
class AgentMessage:
    text:  str
    start: float
    end:   float
    seq:   int

class AgentClient:
    """
    Parameters
    ----------
    api_url    : Agent invoke URL
    api_key    : Platform API key (or set AGENT_API_KEY in .env)
    session_id : Keeps conversation context across turns
    timeout    : HTTP timeout in seconds
    """
    def __init__(self, api_url: str, api_key: Optional[str] = None,
                 session_id: Optional[str] = None, timeout: int = 60):
        self._url        = api_url
        self._api_key    = api_key or os.environ.get("AGENT_API_KEY", "")
        self._session_id = session_id or f"vosk-{int(time.time())}"
        self._timeout    = timeout
        self._queue: queue.Queue = queue.Queue()
        self._stop       = threading.Event()
        self._thread     = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()
        logger.info("AgentClient ready | session=%s | url=%s", self._session_id, self._url)

    def send(self, msg: AgentMessage):
        self._queue.put(msg)

    def stop(self, timeout: float = 5.0):
        self._queue.join()
        self._stop.set()
        self._thread.join(timeout=timeout)

    def _worker(self):
        while not self._stop.is_set():
            try:
                msg = self._queue.get(timeout=0.3)
            except queue.Empty:
                continue
            self._call_agent(msg)
            self._queue.task_done()

    def _call_agent(self, msg: AgentMessage):
        try:
            resp = requests.post(
                self._url,
                headers={"Content-Type": "application/json", "x-api-key": self._api_key},
                json={"input": [{"type": "text", "text": msg.text}], "session_id": self._session_id},
                timeout=self._timeout,
            )
            resp.raise_for_status()
            reply = self._extract_reply(resp.json())
            print(f"\n[{msg.seq:03d}] You  : {msg.text}")
            print(f"       Agent: {reply}\n")
        except requests.exceptions.Timeout:
            logger.error("seq=%d timed out", msg.seq)
        except requests.exceptions.HTTPError as e:
            logger.error("seq=%d HTTP %s: %s", msg.seq, e.response.status_code, e.response.text[:200])
        except Exception as e:
            logger.error("seq=%d error: %s", msg.seq, e)

    @staticmethod
    def _extract_reply(result: dict) -> str:
        for key in ("output", "response", "result", "text", "message", "answer"):
            if key in result:
                val = result[key]
                if isinstance(val, str): return val
                if isinstance(val, list):
                    texts = [i.get("text","") for i in val if isinstance(i,dict) and i.get("type")=="text"]
                    if texts: return " ".join(texts)
        import json; return json.dumps(result, ensure_ascii=False)
