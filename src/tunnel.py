"""
src/tunnel.py  —  Launch MCP server + public tunnel together
Usage:
  python src/tunnel.py                          # port 8000, random URL
  python src/tunnel.py --subdomain my-vosk     # fixed: https://my-vosk.loca.lt
  python src/tunnel.py --tunnel cloudflared    # use Cloudflare instead

Requires (pick one):
  npm install -g localtunnel       (needs Node.js)
  OR download cloudflared from https://developers.cloudflare.com
"""
from __future__ import annotations
import argparse, os, subprocess, sys, threading, time
from dotenv import load_dotenv; load_dotenv()

def _print_url(url):
    print("\n" + "="*60)
    print(f"  Public MCP URL : {url}")
    print(f"  SSE endpoint   : {url}/sse")
    print("="*60 + "\n")

def start_server(port):
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_server.py")
    proc = subprocess.Popen([sys.executable, script, "--http", "--port", str(port)],
                            stdout=sys.stdout, stderr=sys.stderr)
    print(f"[tunnel] MCP server started (PID {proc.pid}) on port {port}")
    return proc

def start_localtunnel(port, subdomain):
    cmd = ["lt", "--port", str(port)] + (["--subdomain", subdomain] if subdomain else [])
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    line = proc.stdout.readline().strip()
    url  = next((p for p in line.split() if p.startswith("https://")), None)
    if url: _print_url(url)
    else:   print(f"[tunnel] localtunnel: {line}")
    return proc

def start_cloudflared(port):
    proc = subprocess.Popen(["cloudflared","tunnel","--url",f"http://localhost:{port}"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    def _watch():
        for line in proc.stdout:
            for part in line.split():
                if part.startswith("https://") and "cloudflare" in part:
                    _print_url(part); return
    threading.Thread(target=_watch, daemon=True).start()
    return proc

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port",      default=8000, type=int)
    p.add_argument("--subdomain", default=None)
    p.add_argument("--tunnel",    default="localtunnel", choices=["localtunnel","cloudflared"])
    args = p.parse_args()

    server = start_server(args.port); time.sleep(2)
    tunnel = start_localtunnel(args.port, args.subdomain) if args.tunnel=="localtunnel" \
             else start_cloudflared(args.port)
    print("Press Ctrl-C to stop.\n")
    try:
        server.wait()
    except KeyboardInterrupt:
        print("\n[tunnel] Shutting down ...")
        server.terminate(); tunnel.terminate()
        server.wait(); tunnel.wait()

if __name__ == "__main__": main()
