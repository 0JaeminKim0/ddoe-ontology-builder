# build_docs.py — DDOE 문서 조판: docs/*.md → 동일 이름 .html (자족적, 인쇄=PDF 대응)
# 원칙: MD가 원본(source of truth), HTML은 빌드 산출물. 의존성 0 — 이 문서들이 쓰는 MD 부분집합만 처리.
# 사용: python docs/build_docs.py
import os
import re
import sys
import html as H

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
# (파일, 언어, 강조색, 챕터 셀렉터) — 챕터 단위로 인쇄 페이지가 나뉜다
DOCS = [
    ("ddoe-playbook.md", "ko", "#8A3103", "h1.ch"),   # 플레이북 v0.4 — 챕터가 h1
    ("ddoe-whitepaper.md", "ko", "#1F3A5F", "h1.ch"), # 백서 KR v0.3 — 챕터가 h1
]

CSS = """
:root{--accent:%(accent)s;--ink:#20242B;--sub:#5A6472;--line:#DDE2E9;--bg:#FFFFFF;--soft:#F6F7F9}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-size:15.5px;line-height:1.72;
 font-family:%(bodyfont)s;-webkit-font-smoothing:antialiased}
.page{max-width:860px;margin:0 auto;padding:64px 56px 96px}
h1{font-size:34px;line-height:1.25;margin:0 0 10px;letter-spacing:-.01em;font-family:%(headfont)s}
.cover{border-bottom:3px solid var(--accent);padding-bottom:26px;margin-bottom:34px}
.cover .meta{margin:14px 0 0;padding:12px 18px;background:var(--soft);border-left:4px solid var(--accent);
 color:var(--sub);font-size:14px;line-height:1.75}
.cover .meta p{margin:4px 0}
h1.ch{font-size:27px;margin:64px 0 4px;padding-top:20px;border-top:2px solid var(--accent);letter-spacing:-.01em}
h1.ch+h2{border-top:none;margin-top:2px;padding-top:0;font-size:16.5px;color:var(--sub);font-weight:600}
h2{font-size:23px;margin:52px 0 14px;padding-top:14px;border-top:1px solid var(--line);
 letter-spacing:-.01em;font-family:%(headfont)s}
h2 .no,h1.ch .no{color:var(--accent);margin-right:10px;font-variant-numeric:tabular-nums}
h3{font-size:17.5px;margin:30px 0 8px;font-family:%(headfont)s}
h4{font-size:15.5px;margin:22px 0 6px}
p{margin:10px 0}
strong{font-weight:700}
del{color:var(--sub);text-decoration:none;background:#FFF6E5;border-radius:4px;padding:1px 6px;font-size:.92em}
blockquote{margin:14px 0;padding:10px 18px;background:var(--soft);border-left:4px solid var(--accent);color:var(--sub)}
blockquote p{margin:4px 0}
code{background:var(--soft);border:1px solid var(--line);border-radius:4px;padding:1px 6px;
 font-family:ui-monospace,'Cascadia Code',Consolas,monospace;font-size:.88em}
pre{background:#23272E;color:#E8EAED;border-radius:10px;padding:18px 20px;overflow-x:auto;line-height:1.55}
pre code{background:none;border:none;color:inherit;padding:0;font-size:13px}
table{border-collapse:collapse;width:100%%;margin:16px 0;font-size:14px}
th{background:var(--soft);text-align:left;border-bottom:2px solid var(--accent)}
th,td{border:1px solid var(--line);padding:8px 12px;vertical-align:top}
tr:nth-child(even) td{background:#FBFCFD}
ul,ol{margin:10px 0;padding-left:26px}
li{margin:5px 0}
hr{border:none;border-top:1px solid var(--line);margin:36px 0}
a{color:var(--accent)}
.toc{background:var(--soft);border:1px solid var(--line);border-radius:12px;padding:20px 26px;margin:30px 0}
.toc .tt{font-weight:700;font-size:13px;letter-spacing:.08em;color:var(--sub);text-transform:uppercase;margin-bottom:8px}
.toc a{text-decoration:none;color:var(--ink)}
.toc .ti{font-size:14px;margin:3px 0}
.toc .l1{font-weight:700;margin-top:9px}
.toc .l2{padding-left:18px}
.foot{margin-top:64px;padding-top:16px;border-top:1px solid var(--line);color:var(--sub);font-size:12.5px}
@media print{
 body{font-size:11.5pt}
 .page{max-width:none;padding:0}
 @page{margin:22mm 18mm}
 %(chapsel)s{break-before:page}
 h2{border-top:none;padding-top:0}
 h1.ch{border-top:none;padding-top:0}
 .toc + h2, .toc + h1.ch{break-before:auto}
 table,pre,blockquote{break-inside:avoid}
 .toc{break-after:page}
 a{color:inherit;text-decoration:none}
}
"""

FONT = {
    "ko": {"bodyfont": "'Pretendard','Malgun Gothic','Apple SD Gothic Neo',sans-serif",
           "headfont": "'Pretendard','Malgun Gothic',sans-serif"},
    "en": {"bodyfont": "Georgia,'Noto Serif',serif",
           "headfont": "'Segoe UI','Helvetica Neue',Arial,sans-serif"},
}


def slug(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[^\w가-힣\- ]", "", s).strip().lower().replace(" ", "-")
    return s or "sec"


def inline(s):
    s = H.escape(s, quote=False)
    # 코드 스팬 보호
    codes = []
    def _c(m):
        codes.append(m.group(1))
        return "\x00%d\x00" % (len(codes) - 1)
    s = re.sub(r"`([^`]+)`", _c, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: "<code>%s</code>" % codes[int(m.group(1))], s)
    return s


def convert(md, lang, accent, chapsel="h2"):
    lines = md.split("\n")
    out, toc = [], []
    i, n = 0, len(lines)
    seen_h1 = False
    first_quote_done = False
    while i < n:
        ln = lines[i]
        # 코드 펜스
        if ln.startswith("```"):
            buf = []
            i += 1
            while i < n and not lines[i].startswith("```"):
                buf.append(H.escape(lines[i], quote=False))
                i += 1
            i += 1
            out.append("<pre><code>%s</code></pre>" % "\n".join(buf))
            continue
        # 표
        if ln.startswith("|"):
            buf = []
            while i < n and lines[i].startswith("|"):
                buf.append(lines[i])
                i += 1
            rows = [[inline(c.strip()) for c in r.strip("|").split("|")] for r in buf]
            if len(rows) >= 2 and re.match(r"^[\s\-:|]+$", buf[1].replace("|", " ")):
                head, body = rows[0], rows[2:]
            else:
                head, body = None, rows
            t = ["<table>"]
            if head:
                t.append("<tr>%s</tr>" % "".join("<th>%s</th>" % c for c in head))
            for r in body:
                t.append("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in r))
            t.append("</table>")
            out.append("".join(t))
            continue
        # 인용
        if ln.startswith(">"):
            buf = []
            while i < n and lines[i].startswith(">"):
                buf.append(inline(lines[i].lstrip("> ").rstrip()))
                i += 1
            cls = "" if first_quote_done else ' class="meta"'
            first_quote_done = True
            out.append("<blockquote%s>%s</blockquote>" % (cls, "".join("<p>%s</p>" % b for b in buf if b)))
            continue
        # 목록
        m_ul = re.match(r"^- (.*)", ln)
        m_ol = re.match(r"^\d+\. (.*)", ln)
        if m_ul or m_ol:
            tag = "ul" if m_ul else "ol"
            pat = r"^- (.*)" if m_ul else r"^\d+\. (.*)"
            buf = []
            while i < n:
                m = re.match(pat, lines[i])
                if not m:
                    break
                buf.append("<li>%s</li>" % inline(m.group(1)))
                i += 1
            out.append("<%s>%s</%s>" % (tag, "".join(buf), tag))
            continue
        # 제목
        m = re.match(r"^(#{1,4}) (.*)", ln)
        if m:
            lv, txt = len(m.group(1)), inline(m.group(2))
            if lv == 1 and not seen_h1:
                seen_h1 = True
                out.append('<div class="cover"><h1>%s</h1>\x01COVER\x01</div>' % txt)
            else:
                sid = slug(m.group(2)) + "-%d" % len(toc)
                hi = lambda t: re.sub(r"^((?:[0-9]+\.)*[0-9]+\.?|부록 [A-Z])(\s*[—-]?\s*)", r'<span class="no">\1</span>\2', t)
                if lv == 1:  # 표지 이후 h1 = 챕터
                    toc.append((sid, txt, 1))
                    out.append('<h1 class="ch" id="%s">%s</h1>' % (sid, hi(txt)))
                elif lv == 2:
                    toc.append((sid, txt, 2))
                    out.append('<h2 id="%s">%s</h2>' % (sid, hi(txt)))
                else:
                    out.append('<h%d id="%s">%s</h%d>' % (lv, sid, txt, lv))
            i += 1
            continue
        if ln.strip() == "---":
            out.append("<hr>")
            i += 1
            continue
        if ln.strip():
            out.append("<p>%s</p>" % inline(ln.strip()))
        i += 1

    body = "\n".join(out)
    # 표지 직후 blockquote(meta)를 표지 안으로 (meta 닫기 + cover 닫기 = </div> 2개)
    if "\x01COVER\x01</div>\n<blockquote" in body:
        body = body.replace("\x01COVER\x01</div>\n<blockquote class=\"meta\">", "<div class=\"meta\">")
        body = body.replace("</blockquote>", "</div></div>", 1)
    else:
        body = body.replace("\x01COVER\x01", "")
    # 목차 삽입 (첫 챕터 제목 앞) — 챕터 h1이 있으면 2단계 목차
    if toc:
        has_ch = any(l == 1 for _, _, l in toc)
        nav = ['<nav class="toc"><div class="tt">%s</div>' % ("차례" if lang == "ko" else "Contents")]
        for sid, t, l in toc:
            cls = "ti" if not has_ch else ("ti l1" if l == 1 else "ti l2")
            nav.append('<div class="%s"><a href="#%s">%s</a></div>' % (cls, sid, re.sub(r"<[^>]+>", "", t)))
        nav.append("</nav>")
        anchor_tag = '<h1 class="ch" ' if has_ch else "<h2 "
        idx = body.find(anchor_tag)
        if idx >= 0:
            body = body[:idx] + "".join(nav) + "\n" + body[idx:]
    css = CSS % dict(accent=accent, chapsel=chapsel, **FONT[lang])
    title = re.search(r"<h1>(.*?)</h1>", body)
    title = re.sub(r"<[^>]+>", "", title.group(1)) if title else "DDOE"
    return ("<!DOCTYPE html><html lang=\"%s\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>%s</title><style>%s</style></head><body><div class=\"page\">%s"
            "<div class=\"foot\">Decision-Driven Ontology Engineering (DDOE) · 원본: %s · "
            "이 HTML은 build_docs.py 빌드 산출물 — 수정은 MD에서</div></div></body></html>"
            % (lang, title, css, body, "docs/*.md"))


if __name__ == "__main__":
    for fname, lang, accent, chapsel in DOCS:
        src = os.path.join(HERE, fname)
        if not os.path.exists(src):
            print("  skip:", fname)
            continue
        with open(src, encoding="utf-8") as f:
            md = f.read()
        html_out = convert(md, lang, accent, chapsel)
        dst = src[:-3] + ".html"
        with open(dst, "w", encoding="utf-8") as f:
            f.write(html_out)
        # 배포 출력(public/docs/)에도 동일 산출 — Vercel 정적 서빙 경로
        pub = os.path.join(HERE, "..", "public", "docs")
        os.makedirs(pub, exist_ok=True)
        with open(os.path.join(pub, os.path.basename(dst)), "w", encoding="utf-8") as f:
            f.write(html_out)
        print("  ✓ %s → docs/ + public/docs/ (%dKB)" % (fname, len(html_out) // 1024))
