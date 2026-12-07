import json
import subprocess
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = "/tmp/homelab-ebpf-policy-demo"
OPERATIONS = {"control": ROOT + "/control.txt", "protected": ROOT + "/protected.txt"}
COUNTS = Counter()
DURATION = Counter()
LOCK = threading.Lock()

HTML = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HomeLab Runtime Protection</title>
<style>
body{font:16px system-ui,sans-serif;background:#101827;color:#e8eef7;max-width:920px;margin:40px auto;padding:0 24px}
h1{font-size:36px;margin-bottom:8px}p{color:#9fb1c9;line-height:1.5}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px}
article{background:#1b283b;border:1px solid #33455d;border-radius:12px;padding:22px}button{background:#2866cc;color:white;border:0;border-radius:8px;padding:12px 16px;font:inherit;cursor:pointer}
button:disabled{opacity:.6}pre{white-space:pre-wrap;background:#101827;padding:14px;border-radius:8px;min-height:70px}.ok{color:#70e3ad}.denied{color:#ffb56b}.error{color:#ff7b82}
small{color:#aab9cb}
</style>
<h1>Runtime Protection</h1><p>Controlled synthetic file operations. Compare the normal and policy-restricted paths.</p>
<main><article><h2>Control operation</h2><p>Expected to remain available.</p><button onclick="run('control',this)">Read control file</button><pre id="control">Not tested</pre></article>
<article><h2>Protected operation</h2><p>Expected to be denied only with the scoped policy in enforce mode.</p><button onclick="run('protected',this)">Read protected file</button><pre id="protected">Not tested</pre></article></main>
<p><small>HTTP status, elapsed time, and UTC timestamp are measured by the application/browser. Policy mode is managed separately.</small></p>
<script>
async function run(op, button) {
 const out=document.getElementById(op);button.disabled=true;out.className='';out.textContent='Running...';
 const start=performance.now();
 try {
  const r=await fetch('/api/'+op,{cache:'no-store'}); const d=await r.json();
  out.className=r.ok?'ok':(r.status===403?'denied':'error');
  out.textContent='HTTP '+r.status+' | '+d.status+'\\n'+d.message+'\\nBackend: '+d.duration_ms+' ms | Browser: '+(performance.now()-start).toFixed(2)+' ms\\n'+new Date().toISOString();
 } catch(e) {out.className='error';out.textContent='Request failed';}
 finally {button.disabled=false;}
}
</script></html>"""

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            return self.reply(200, HTML.encode(), "text/html; charset=utf-8")
        if self.path == "/health":
            return self.reply(200, b"ok\n", "text/plain")
        if self.path == "/metrics":
            with LOCK:
                lines = ["# TYPE homelab_demo_requests_total counter"]
                for (op, status), count in sorted(COUNTS.items()):
                    lines.append(f'homelab_demo_requests_total{{operation="{op}",status="{status}"}} {count}')
                lines += ["# TYPE homelab_demo_request_duration_seconds summary"]
                for op in OPERATIONS:
                    count = sum(n for (o, _), n in COUNTS.items() if o == op)
                    lines += [f'homelab_demo_request_duration_seconds_count{{operation="{op}"}} {count}',
                              f'homelab_demo_request_duration_seconds_sum{{operation="{op}"}} {DURATION[op]}']
            return self.reply(200, ("\n".join(lines)+"\n").encode(), "text/plain; version=0.0.4")
        op = self.path.removeprefix("/api/")
        if not self.path.startswith("/api/") or op not in OPERATIONS:
            return self.reply(404, b"not found\n", "text/plain")
        start = time.monotonic()
        try:
            result = subprocess.run([ROOT + "/reader", OPERATIONS[op]], capture_output=True, text=True, timeout=2, check=False)
            if result.returncode == 0:
                status, message = 200, result.stdout.strip()
            elif result.returncode == 1 and "Permission denied" in result.stderr:
                status, message = 403, "Permission denied (synthetic operation)"
            else:
                status, message = 500, "Synthetic operation failed"
        except (OSError, subprocess.TimeoutExpired):
            status, message = 500, "Synthetic operation failed"
        elapsed = time.monotonic() - start
        with LOCK:
            COUNTS[op, status] += 1
            DURATION[op] += elapsed
        payload = {"status": "allowed" if status == 200 else "denied" if status == 403 else "error",
                   "message": message, "duration_ms": round(elapsed * 1000, 3)}
        return self.reply(status, json.dumps(payload).encode(), "application/json")

    def log_message(self, format, *args):
        pass

ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
