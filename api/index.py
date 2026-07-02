# api/index.py — Flask 단일 앱 (Vercel Python 런타임용)
# /api/claude : Anthropic API 프록시 (키를 브라우저에 노출하지 않음)
# /api/fill   : run.json → openpyxl로 이쁜 템플릿 Fill → xlsx 반환
import json, os, sys, hmac
import urllib.request, urllib.error
from flask import Flask, request, Response

# 함수 디렉터리를 import 경로에 추가 (Vercel에서 sibling 모듈 import 보장)
_BASE = os.path.dirname(os.path.abspath(__file__))
if _BASE not in sys.path:
    sys.path.insert(0, _BASE)

app = Flask(__name__)


def _cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-App-Pass"
    return resp


def _redis(commands):
    """Upstash Redis REST pipeline. commands = [["SET","k","v"], ...]"""
    url = os.environ.get("UPSTASH_REDIS_REST_URL") or os.environ.get("KV_REST_API_URL")
    token = os.environ.get("UPSTASH_REDIS_REST_TOKEN") or os.environ.get("KV_REST_API_TOKEN")
    if not url or not token:
        raise RuntimeError("Redis 미설정 (KV_REST_API_URL/TOKEN)")
    req = urllib.request.Request(
        url.rstrip("/") + "/pipeline",
        data=json.dumps(commands).encode("utf-8"),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


@app.route("/api/claude", methods=["POST", "OPTIONS"])
def claude():
    if request.method == "OPTIONS":
        return _cors(Response(""))
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return _cors(Response(json.dumps({"error": "ANTHROPIC_API_KEY 미설정"}),
                              mimetype="application/json", status=500))
    try:
        body = request.get_data()  # 브라우저가 보낸 그대로 중계
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read(); status = r.status
        except urllib.error.HTTPError as he:
            data = he.read(); status = he.code
        return _cors(Response(data, mimetype="application/json", status=status))
    except Exception as e:
        return _cors(Response(json.dumps({"error": str(e)}),
                              mimetype="application/json", status=500))


@app.route("/api/fill", methods=["POST", "OPTIONS"])
def fill():
    if request.method == "OPTIONS":
        return _cors(Response(""))
    try:
        payload = request.get_json(force=True) or {}
        run = payload.get("run") or {}
        which = payload.get("which", "capture")

        # 플랫폼 중립 익스포터 (LinkML·dbt·Context Pack) — 텍스트 산출, 템플릿 불필요
        import exporters as X
        if which in X.EXPORTS:
            fn, outname, mime = X.EXPORTS[which]
            data = fn(run).encode("utf-8")
            resp = Response(data, mimetype=mime)
            resp.headers["Content-Disposition"] = 'attachment; filename="%s"' % outname
            return _cors(resp)

        import fill_templates as F
        base = os.path.dirname(os.path.abspath(__file__))
        # 템플릿은 api/ 안에 번들됨(Vercel 함수 포함). 없으면 ../templates 폴백(로컬).
        if os.path.exists(os.path.join(base, "ontology_wave_IO_workbook.xlsx")):
            F.HERE = base
        else:
            tdir = os.path.join(base, "..", "templates")
            F.HERE = tdir if os.path.isdir(tdir) else base
        outdir = "/tmp/filled"; os.makedirs(outdir, exist_ok=True); F.OUT = outdir

        fnmap = {
            "capture": (F.fill_capture, "capture_workbook_FILLED.xlsx"),
            "tech":    (F.fill_tech,    "tech_workbook_FILLED.xlsx"),
            "merge":   (F.fill_merge,   "merge_FILLED.xlsx"),
            "foundry": (F.fill_foundry, "foundry_FILLED.xlsx"),
            "biz":     (F.fill_biz,     "biz_prep_FILLED.xlsx"),
        }
        fn, outname = fnmap.get(which, fnmap["capture"])
        fn(run)
        with open(os.path.join(outdir, outname), "rb") as f:
            data = f.read()
        resp = Response(data, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp.headers["Content-Disposition"] = 'attachment; filename="%s"' % outname
        return _cors(resp)
    except Exception as e:
        return _cors(Response(json.dumps({"error": str(e)}),
                              mimetype="application/json", status=500))


@app.route("/api/projects", methods=["POST", "OPTIONS"])
def projects():
    if request.method == "OPTIONS":
        return _cors(Response(""))
    try:
        payload = request.get_json(force=True) or {}
    except Exception:
        payload = {}
    # 공용 암호 검증
    need = os.environ.get("APP_PASSPHRASE")
    got = payload.get("pass") or request.headers.get("X-App-Pass") or ""
    if need and not hmac.compare_digest(str(need), str(got)):
        return _cors(Response(json.dumps({"error": "인증 실패"}),
                              mimetype="application/json", status=401))

    action = payload.get("action")
    try:
        if action == "list":
            res = _redis([["HGETALL", "ontology:index"]])
            arr = (res[0] or {}).get("result") or []
            items = {}
            for i in range(0, len(arr) - 1, 2):
                try:
                    items[arr[i]] = json.loads(arr[i + 1])
                except Exception:
                    pass
            return _cors(Response(json.dumps({"projects": items}), mimetype="application/json"))

        if action == "get":
            pid = str(payload.get("id", ""))
            res = _redis([["GET", "ontology:p:" + pid]])
            val = (res[0] or {}).get("result")
            proj = json.loads(val) if val else None
            return _cors(Response(json.dumps({"project": proj}), mimetype="application/json"))

        if action == "save":
            p = payload.get("project") or {}
            pid = str(p.get("id", ""))
            if not pid:
                return _cors(Response(json.dumps({"error": "id 없음"}),
                                      mimetype="application/json", status=400))
            meta = {"id": pid, "name": p.get("name", ""), "step": p.get("step", 0),
                    "updatedAt": p.get("updatedAt", 0), "createdAt": p.get("createdAt", 0)}
            _redis([["SET", "ontology:p:" + pid, json.dumps(p)],
                    ["HSET", "ontology:index", pid, json.dumps(meta)]])
            return _cors(Response(json.dumps({"ok": True}), mimetype="application/json"))

        if action == "delete":
            pid = str(payload.get("id", ""))
            _redis([["DEL", "ontology:p:" + pid], ["HDEL", "ontology:index", pid]])
            return _cors(Response(json.dumps({"ok": True}), mimetype="application/json"))

        return _cors(Response(json.dumps({"error": "unknown action"}),
                              mimetype="application/json", status=400))
    except Exception as e:
        return _cors(Response(json.dumps({"error": str(e)}),
                              mimetype="application/json", status=500))


@app.route("/api/health", methods=["GET"])
def health():
    return _cors(Response(json.dumps({"ok": True}), mimetype="application/json"))
