"""Local labelling web app (stdlib only, listens on 127.0.0.1 only).

    python ml/tools/label_server.py --annotator maria [--port 8765] [--mode mixed|priority|random]

Open http://127.0.0.1:8765 . Keys: 0 = benign, 1-9 = classes 1-9, a = 11, s = 12, d = 13, k = skip, u = undo.
Labels are appended to ml/data/collection/labels.jsonl (git-ignored). Two people can label the same posts with different
--annotator names; build_collected_dataset.py then measures agreement.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import labels_io as L  # noqa: E402

PAGE = """<!doctype html><meta charset=utf-8><title>ScamGuard labelling</title>
<style>body{font:16px system-ui;max-width:860px;margin:24px auto;padding:0 12px;color:#111}
#text{white-space:pre-wrap;background:#f6f6f6;border-radius:8px;padding:14px;line-height:1.45;max-height:46vh;overflow:auto}
.meta{color:#555;font-size:13px;margin:6px 0}.btns{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
button{padding:8px 10px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer;font-size:14px;text-align:left}
button:hover{background:#eef}button.b{border-color:#2a7;background:#efe}.rule{font-size:13px;background:#fffbe6;padding:8px;border-radius:6px}
.stats{font-size:13px;color:#333;margin-top:14px}</style>
<h3>Label this Telegram post</h3>
<div class=rule><b>Rule:</b> choose a narrative class only if the post <i>itself advances</i> that narrative (false/misleading claim,
delegitimisation, fear-mongering). News reports (even about war, protests, prices), ordinary political criticism, promos, weather,
jokes and noise are <b>Benign (0)</b>. When unsure, pick Benign and add a note. The keyword hint is often wrong.</div>
<div class=meta id=meta></div><div id=text>loading…</div><div class=btns id=btns></div>
<div class=stats id=stats></div>
<script>
const NAMES=__NAMES__;const KEYS={10:'0',11:'a',12:'s',13:'d'};let cur=null;
function key(c){return KEYS[c]||String(c)}
const b=document.getElementById('btns');
Object.keys(NAMES).map(Number).sort((x,y)=>(x==10?-1:y==10?1:x-y)).forEach(c=>{const e=document.createElement('button');
 e.textContent=`[${key(c)}] ${NAMES[c]}`;if(c==10)e.className='b';e.onclick=()=>send(c);b.appendChild(e)});
for(const [t,f] of [['[k] skip',()=>send('skip')],['[u] undo',undo]]){const e=document.createElement('button');e.textContent=t;e.onclick=f;b.appendChild(e)}
async function next(){const r=await (await fetch('/api/next')).json();cur=r.post;stats(r.stats);
 if(!cur){document.getElementById('text').textContent='Nothing left to label. Collect more posts.';document.getElementById('meta').textContent='';return}
 document.getElementById('text').textContent=cur.text;
 document.getElementById('meta').innerHTML=`@${cur.channel} · ${cur.date||''} · views ${cur.views??'?'} · queue: ${cur._queue} · keyword hint score ${cur._hint} · <a target=_blank href="${cur.link}">open</a>`}
async function send(c){if(!cur)return;if(c==='skip'){skipped.add(cur.uid);return next()}
 const note=prompt_note();await fetch('/api/label',{method:'POST',body:JSON.stringify({uid:cur.uid,label:c,queue:cur._queue,note})});next()}
function prompt_note(){return ''}
async function undo(){await fetch('/api/undo',{method:'POST'});next()}
const skipped=new Set();
function stats(s){document.getElementById('stats').textContent=`You labelled ${s.mine} posts (${s.positive} narrative, ${s.benign} benign). Collected posts: ${s.total}. Unlabelled by you: ${s.todo}.`}
document.addEventListener('keydown',e=>{if(e.target.tagName==='INPUT')return;const k=e.key.toLowerCase();
 if(k==='k')return send('skip');if(k==='u')return undo();
 const m={'0':10,'a':11,'s':12,'d':13};const c=m[k]??(/^[1-9]$/.test(k)?Number(k):null);if(c)send(c)});
next();
</script>"""


def make_handler(annotator: str, mode: str, posts: dict[str, dict]):
    rng = random.Random()
    skipped: set[str] = set()

    def stats() -> dict:
        mine = L.current_labels(annotator)
        pos = sum(1 for v in mine.values() if v["label"] != 10)
        return {"mine": len(mine), "positive": pos, "benign": len(mine) - pos, "total": len(posts), "todo": len(posts) - len(mine)}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str = "application/json") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            if self.path == "/":
                page = PAGE.replace("__NAMES__", json.dumps(L.CATEGORIES))
                return self._send(200, page.encode(), "text/html")
            if self.path.startswith("/api/next"):
                for _ in range(20):
                    p = L.pick_next(posts, annotator, mode, rng)
                    if p is None or p["uid"] not in skipped:
                        break
                return self._send(200, json.dumps({"post": p, "stats": stats()}, ensure_ascii=False).encode())
            self._send(404, b"{}")

        def do_POST(self):  # noqa: N802
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/api/label":
                label = int(data["label"])
                if label not in L.CATEGORIES or data["uid"] not in posts:
                    return self._send(400, b'{"error":"bad label"}')
                L.record_label(data["uid"], label, annotator, data.get("queue", ""), data.get("note", ""))
            elif self.path == "/api/undo":
                mine = [e for e in L.load_labels() if e["annotator"] == annotator]
                live = L.current_labels(annotator)
                for ev in reversed(mine):
                    if (ev["uid"], annotator) in live and ev.get("label") is not None:
                        L.record_label(ev["uid"], None, annotator)
                        break
            self._send(200, b"{}")

    return H


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotator", required=True, help="your name; use a different one for a second labeller")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--mode", default="mixed", choices=["mixed", "priority", "random"])
    a = ap.parse_args()
    posts = L.load_posts()
    if not posts:
        sys.exit("No collected posts. Run ml/tools/collect_channels.py first.")
    print(f"{len(posts)} posts loaded. Open http://127.0.0.1:{a.port}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(a.annotator, a.mode, posts)).serve_forever()


if __name__ == "__main__":
    main()
