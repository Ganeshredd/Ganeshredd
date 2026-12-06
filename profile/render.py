#!/usr/bin/env python3
"""Render the animated SVG cards for the GitHub profile README.

Pulls live data from the GitHub GraphQL API (GITHUB_TOKEN), caches it in
profile/data.json, redraws every card, and stamps each image link in
README.md with a content hash so GitHub never shows a stale cached card.
Run daily by .github/workflows/profile-cards.yml.
"""
import base64, datetime as dt, hashlib, html, json, math, os, re, urllib.request
from pathlib import Path

USER = "Ganeshredd"
ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
CARDS = ROOT / "cards"
CACHE = ROOT / "data.json"
CARDS.mkdir(exist_ok=True)

# ---------- palette: soft daylight ----------
INK, MUT, DIM = "#1e1b4b", "#55597a", "#8b8fa8"
LINE = "#e4e1f3"
LAV, SKY, MINT, PEACH, ROSE, BUTTER = "#8b5cf6", "#0ea5e9", "#10b981", "#f97316", "#ec4899", "#eab308"
TINT = {LAV: "#f1ecff", SKY: "#e6f6fe", MINT: "#e3f8ef", PEACH: "#fff0e4", ROSE: "#fdebf4", BUTTER: "#fdf6d8"}
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

def esc(t): return html.escape(str(t), quote=True)

# ---------- data ----------
QUERY = """query($login:String!){user(login:$login){
 followers{totalCount}
 repositories(ownerAffiliations:OWNER,privacy:PUBLIC,first:100){totalCount nodes{isFork stargazerCount
   languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
 recent:repositories(ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,first:6,orderBy:{field:PUSHED_AT,direction:DESC}){
   nodes{name description pushedAt primaryLanguage{name color}}}
 contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions
   totalRepositoryContributions contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

def fetch():
    tok = os.environ.get("GITHUB_TOKEN")
    if not tok: return None
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {tok}", "Content-Type": "application/json", "User-Agent": USER})
    u = json.load(urllib.request.urlopen(req, timeout=30))["data"]["user"]
    repos = u["repositories"]["nodes"]
    langs = {}
    for r in repos:
        if r["isFork"]: continue
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]; langs.setdefault(n, [0, e["node"]["color"] or "#888"])[0] += e["size"]
    cc = u["contributionsCollection"]
    days = [[d["date"], d["contributionCount"]] for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    recent = [{"name": r["name"], "desc": r["description"] or "", "pushed": r["pushedAt"],
               "lang": (r["primaryLanguage"] or {}).get("name", ""), "color": (r["primaryLanguage"] or {}).get("color", "#999")}
              for r in u["recent"]["nodes"] if r["name"] != USER]
    return {"followers": u["followers"]["totalCount"], "repos": u["repositories"]["totalCount"],
            "stars": sum(r["stargazerCount"] for r in repos if not r["isFork"]),
            "total": cc["contributionCalendar"]["totalContributions"],
            "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
            "issues": cc["totalIssueContributions"], "newrepos": cc["totalRepositoryContributions"],
            "langs": langs, "days": days, "recent": recent, "updated": dt.date.today().isoformat()}

def load():
    try:
        d = fetch()
        if d: CACHE.write_text(json.dumps(d, indent=1)); return d
    except Exception as e:
        print("API failed, using cache:", e)
    return json.loads(CACHE.read_text())

# ---------- shared pieces ----------
def card(w, h, body, style="", bg=("#ffffff", "#f7f5ff"), blobs=True, r=22):
    blob = (f'<circle cx="{w-60}" cy="30" r="150" fill="{LAV}" opacity=".10" class="drift"/>'
            f'<circle cx="60" cy="{h-10}" r="130" fill="{SKY}" opacity=".10" class="drift" style="animation-delay:-6s"/>'
            f'<circle cx="{w*0.55:.0f}" cy="{h+40}" r="110" fill="{MINT}" opacity=".09" class="drift" style="animation-delay:-11s"/>') if blobs else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<style>text{{font-family:{SANS}}}.m{{font-family:{MONO}}}
.drift{{animation:drift 16s ease-in-out infinite}}@keyframes drift{{50%{{transform:translate(-18px,12px)}}}}
{style}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<defs><linearGradient id="bgg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg[0]}"/><stop offset="1" stop-color="{bg[1]}"/></linearGradient>
<linearGradient id="brand" x1="0" x2="1"><stop offset="0" stop-color="{LAV}"/><stop offset=".55" stop-color="{SKY}"/><stop offset="1" stop-color="{MINT}"/></linearGradient>
<clipPath id="cardclip"><rect width="{w}" height="{h}" rx="{r}"/></clipPath></defs>
<g clip-path="url(#cardclip)"><rect width="{w}" height="{h}" fill="url(#bgg)"/>{blob}</g>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{r}" fill="none" stroke="{LINE}"/>
{body}</svg>'''

def label(x, y, n, t, color=LAV):
    return (f'<rect x="{x}" y="{y-14}" width="26" height="20" rx="6" fill="{TINT.get(color, "#f1ecff")}"/>'
            f'<text x="{x+13}" y="{y}" class="m" font-size="11" font-weight="700" fill="{color}" text-anchor="middle">{n}</text>'
            f'<text x="{x+36}" y="{y}" font-size="15" font-weight="700" fill="{INK}">{esc(t)}</text>')

def save(name, svg): (CARDS / name).write_text(svg)

ICONS = {
 "pin": "M12 2a7 7 0 00-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 00-7-7zm0 9.5A2.5 2.5 0 1112 6a2.5 2.5 0 010 5.5z",
 "cap": "M12 3L1 9l11 6 9-4.9V17h2V9zM5 13.2v4L12 21l7-3.8v-4L12 17z",
 "bolt": "M13 2L4 14h6l-1 8 9-12h-6z",
 "shield": "M12 2l8 3v6c0 5-3.4 9.4-8 11-4.6-1.6-8-6-8-11V5z",
 "lock": "M6 10V8a6 6 0 1112 0v2h1v12H5V10zm2 0h8V8a4 4 0 10-8 0z",
 "mail": "M2 5h20v14H2zM4 7v.5l8 5 8-5V7z",
 "in": "M4 3a2 2 0 110 4 2 2 0 010-4zM2 9h4v12H2zM9 9h4v2c.6-1.1 2-2.3 4.2-2.3 4 0 4.8 2.6 4.8 6V21h-4v-5.6c0-1.4 0-3.1-1.9-3.1s-2.1 1.5-2.1 3V21H9z",
 "gh": "M12 2a10 10 0 00-3.2 19.5c.5.1.7-.2.7-.5v-1.8c-2.8.6-3.4-1.2-3.4-1.2-.5-1.2-1.1-1.5-1.1-1.5-.9-.6.1-.6.1-.6 1 .1 1.5 1 1.5 1 .9 1.5 2.4 1.1 2.9.8.1-.7.4-1.1.6-1.3-2.2-.3-4.6-1.1-4.6-5 0-1.1.4-2 1-2.7-.1-.3-.4-1.3.1-2.7 0 0 .8-.3 2.8 1a9.6 9.6 0 015 0c1.9-1.3 2.7-1 2.7-1 .6 1.4.2 2.4.1 2.7.7.7 1 1.6 1 2.7 0 3.9-2.3 4.7-4.6 4.9.4.3.7.9.7 1.9V21c0 .3.2.6.7.5A10 10 0 0012 2z",
 "web": "M12 2a10 10 0 100 20 10 10 0 000-20zm7.9 9h-3.9a15.7 15.7 0 00-1.4-6.4A8 8 0 0119.9 11zM12 4.1c1 1.6 1.8 4 2 6.9h-4c.2-2.9 1-5.3 2-6.9zM9.4 4.6A15.7 15.7 0 008 11H4.1a8 8 0 015.3-6.4zM4.1 13H8a15.7 15.7 0 001.4 6.4A8 8 0 014.1 13zm7.9 6.9c-1-1.6-1.8-4-2-6.9h4c-.2 2.9-1 5.3-2 6.9zm2.6-.5A15.7 15.7 0 0016 13h3.9a8 8 0 01-5.3 6.4z",
 "doc": "M6 2h9l5 5v15H6zm8 1.5V8h4.5zM8 12h10v2H8zm0 4h10v2H8z",
 "radar": "M12 2a10 10 0 1010 10h-2a8 8 0 11-8-8zm0 4a6 6 0 106 6h-2a4 4 0 11-4-4zm0 4a2 2 0 102 2l7-7-1.4-1.4z",
 "term": "M3 4h18v16H3zm2 2v12h14V6zm2 2l4 4-4 4-1.4-1.4L8.2 12 5.6 9.4zm5 6h5v2h-5z",
 "bug": "M14 4l1.5-2 1.6 1.2L15.8 5A5 5 0 0117 8h3v2h-3v2h3v2h-3a5 5 0 01-10 0H4v-2h3v-2H4V8h3a5 5 0 011.2-3L7 3.2 8.5 2 10 4a5 5 0 014 0z",
 "cloud": "M7 19a5 5 0 01-.6-10A6.5 6.5 0 0119 9.5 4.8 4.8 0 0118.5 19z",
 "py": "M11.9 2c-5 0-4.7 2.2-4.7 2.2v2.3h4.8v.7H5.3S2 6.8 2 11.9s2.9 4.9 2.9 4.9h1.7v-2.4s-.1-2.9 2.8-2.9h4.8s2.7 0 2.7-2.6V4.6S17.3 2 11.9 2zM9.3 3.5a.9.9 0 110 1.8.9.9 0 010-1.8zM12.1 22c5 0 4.7-2.2 4.7-2.2v-2.3H12v-.7h6.7s3.3.4 3.3-4.7-2.9-4.9-2.9-4.9h-1.7v2.4s.1 2.9-2.8 2.9H9.8s-2.7 0-2.7 2.6v4.3S6.7 22 12.1 22zm2.6-1.5a.9.9 0 110-1.8.9.9 0 010 1.8z",
 "spark": "M12 2l2.2 6.8L21 11l-6.8 2.2L12 20l-2.2-6.8L3 11l6.8-2.2z",
}
def icon(name, x, y, s=16, fill=LAV):
    return f'<path transform="translate({x} {y}) scale({s/24})" d="{ICONS[name]}" fill="{fill}"/>'

PHOTO = "data:image/jpeg;base64," + base64.b64encode((ROOT / "portrait.jpg").read_bytes()).decode()

# ---------- 01 header ----------
def header(d):
    W, H, cx, cy, R = 900, 380, 190, 190, 104
    orbit = []
    for i, (n, c) in enumerate([("shield", LAV), ("lock", SKY), ("radar", MINT), ("term", PEACH), ("bug", ROSE), ("cloud", SKY), ("py", BUTTER), ("gh", INK)]):
        a = -math.pi / 2 + i / 8 * 2 * math.pi; x, y = cx + 160 * math.cos(a), cy + 160 * math.sin(a)
        orbit.append(f'<g class="fl" style="animation-delay:-{i*0.8:.1f}s"><circle cx="{x:.1f}" cy="{y:.1f}" r="19" fill="#fff" stroke="{LINE}"/>'
                     f'<circle cx="{x:.1f}" cy="{y:.1f}" r="19" fill="{TINT.get(c, "#f1f1f7")}" opacity=".7"/>{icon(n, x-9, y-9, 18, c)}</g>')
    stats = [(d["followers"], "followers", LAV), (d["repos"], "repositories", SKY), (d["stars"], "stars", BUTTER), (d["total"], "contributions", MINT)]
    st = []
    for i, (v, l, c) in enumerate(stats):
        x = 430 + i * 108
        st.append(f'<rect x="{x}" y="292" width="98" height="58" rx="14" fill="{TINT[c]}"/>'
                  f'<text x="{x+14}" y="322" font-size="22" font-weight="800" fill="{INK}">{v:,}</text>'
                  f'<text x="{x+14}" y="340" font-size="11" fill="{MUT}">{l}</text>')
    info = [("pin", "Tampa, FL · open to relocate", ROSE), ("cap", "Doctorate in Cybersecurity · University of the Cumberlands", LAV),
            ("bolt", "Focus: vulnerability mgmt · threat hunting · automation", PEACH)]
    inf = "".join(f'{icon(n, 430, 200+i*26, 15, c)}<text x="454" y="{212+i*26}" font-size="14" fill="{MUT}">{esc(t)}</text>' for i, (n, t, c) in enumerate(info))
    body = f'''
<defs><clipPath id="pc"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>
<linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{LAV}"/><stop offset=".5" stop-color="{SKY}"/><stop offset="1" stop-color="{MINT}"/></linearGradient></defs>
<circle cx="{cx}" cy="{cy}" r="{R+44}" fill="url(#ring)" opacity=".12" class="pulse"/>
<circle cx="{cx}" cy="{cy}" r="{R+22}" fill="none" stroke="url(#ring)" stroke-width="3" stroke-dasharray="2 10" stroke-linecap="round" class="spin"/>
<circle cx="{cx}" cy="{cy}" r="{R+9}" fill="none" stroke="url(#ring)" stroke-width="4" stroke-dasharray="120 30 50 30" stroke-linecap="round" class="spin2"/>
<circle cx="{cx}" cy="{cy}" r="{R+2}" fill="#fff"/>
<image href="{PHOTO}" xlink:href="{PHOTO}" x="{cx-R}" y="{cy-R}" width="{2*R}" height="{2*R}" clip-path="url(#pc)" preserveAspectRatio="xMidYMid slice"/>
<g transform="translate({cx+22} {cy+86})"><rect width="62" height="24" rx="12" fill="#fff" stroke="{LINE}"/><circle cx="14" cy="12" r="5" fill="{MINT}" class="blink"/><text x="25" y="16" font-size="11" font-weight="700" fill="{INK}">online</text></g>
{''.join(orbit)}
<text x="430" y="70" class="m" font-size="13" fill="{DIM}">hello, I'm</text>
<text x="428" y="114" font-size="38" font-weight="800" fill="{INK}" letter-spacing="-1" textLength="420" lengthAdjust="spacingAndGlyphs">Venkataganesh Reddy</text>
<text x="428" y="154" font-size="38" font-weight="800" fill="url(#brand)" letter-spacing="-1">Annapureddy</text>
<rect x="430" y="168" width="330" height="26" rx="13" fill="{TINT[SKY]}"/>
<text x="444" y="186" font-size="13.5" font-weight="600" fill="#0369a1">Cybersecurity Analyst · Security Researcher <tspan class="caret" fill="{LAV}">✦</tspan></text>
{inf}
{''.join(st)}'''
    style = f""".spin{{transform-origin:{cx}px {cy}px;animation:sp 30s linear infinite}}
.spin2{{transform-origin:{cx}px {cy}px;animation:sp 18s linear infinite reverse}}@keyframes sp{{to{{transform:rotate(360deg)}}}}
.pulse{{transform-origin:{cx}px {cy}px;animation:pu 5s ease-in-out infinite}}@keyframes pu{{50%{{transform:scale(1.05);opacity:.06}}}}
.fl{{animation:fl 6s ease-in-out infinite}}@keyframes fl{{50%{{transform:translateY(-6px)}}}}
.blink{{animation:bl 1.6s ease-in-out infinite}}@keyframes bl{{50%{{opacity:.35}}}}
.caret{{animation:tw 2.4s ease-in-out infinite}}@keyframes tw{{50%{{opacity:.25}}}}"""
    save("01-header.svg", card(W, H, body, style, bg=("#ffffff", "#f3f0ff")))

# ---------- 02 about (chat) ----------
def about():
    W = 900
    msgs = [("l", "Hey! Quick intro?"), ("r", "Hi, I'm Ganesh, a cybersecurity analyst on contract work."),
            ("l", "What do you actually do?"), ("r", "I find what's wrong in systems and prove it with evidence."),
            ("l", "Like what?"), ("r", "Vulnerability scans, threat hunting in Splunk, and automation that cuts audit work 95%."),
            ("l", "Open to new roles?"), ("r", "Yes: vulnerability management, SOC and security engineering.")]
    grads = [(LAV, SKY), (SKY, MINT), (LAV, ROSE), (SKY, LAV)]
    y, out, defs = 98, [], []
    for i, (side, t) in enumerate(msgs):
        w = len(t) * 7.3 + 32
        x = 30 if side == "l" else W - 30 - w
        if side == "l":
            out.append(f'<g class="pop" style="animation-delay:{i*0.35:.2f}s"><rect x="{x}" y="{y}" width="{w:.0f}" height="38" rx="16" fill="#fff" stroke="{LINE}"/>'
                       f'<text x="{x+16}" y="{y+24}" font-size="13.5" fill="{INK}">{esc(t)}</text></g>')
        else:
            g = grads[(i // 2) % 4]; gid = f"b{i}"
            defs.append(f'<linearGradient id="{gid}" x1="0" x2="1"><stop offset="0" stop-color="{g[0]}"/><stop offset="1" stop-color="{g[1]}"/></linearGradient>')
            out.append(f'<g class="pop" style="animation-delay:{i*0.35:.2f}s"><rect x="{x}" y="{y}" width="{w:.0f}" height="38" rx="16" fill="url(#{gid})"/>'
                       f'<text x="{x+16}" y="{y+24}" font-size="13.5" font-weight="600" fill="#fff">{esc(t)}</text></g>')
        y += 48
    H = y + 66
    dots = "".join(f'<circle cx="{52+i*12}" cy="{y+22}" r="4" fill="{c}" class="dot" style="animation-delay:{i*0.2}s"/>' for i, c in enumerate([LAV, SKY, MINT]))
    body = f'''<defs><clipPath id="av"><circle cx="48" cy="40" r="20"/></clipPath>{''.join(defs)}</defs>
<rect x="1" y="1" width="{W-2}" height="78" rx="21" fill="#fff"/><rect x="1" y="60" width="{W-2}" height="19" fill="#fff"/><line x1="1" y1="79" x2="{W-1}" y2="79" stroke="{LINE}"/>
<image href="{PHOTO}" xlink:href="{PHOTO}" x="28" y="20" width="40" height="40" clip-path="url(#av)"/>
<circle cx="64" cy="55" r="6" fill="{MINT}" stroke="#fff" stroke-width="2"/>
<text x="80" y="37" font-size="15" font-weight="700" fill="{INK}">Venkataganesh Reddy</text>
<text x="80" y="57" font-size="12" fill="{MINT}">online · usually replies fast</text>
<rect x="{W-128}" y="26" width="98" height="26" rx="13" fill="{TINT[LAV]}"/><text x="{W-79}" y="43" font-size="11.5" font-weight="700" fill="{LAV}" text-anchor="middle">01 · About me</text>
{''.join(out)}
<rect x="30" y="{y+4}" width="66" height="36" rx="16" fill="#fff" stroke="{LINE}"/>{dots}'''
    style = """.pop{animation:pp 9s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes pp{0%,100%{transform:none}3%{transform:scale(1.03)}6%{transform:none}}
.dot{animation:dt 1.2s ease-in-out infinite}@keyframes dt{50%{opacity:.25;transform:translateY(-3px)}}"""
    save("02-about.svg", card(W, H, body, style, bg=("#fbfaff", "#f0f9ff")))

# ---------- 03 toolkit ----------
STACK = [("Vulnerability management", "radar", LAV, ["Rapid7 InsightVM", "Nessus", "Qualys", "OpenVAS", "NVD", "CVSS", "CIS Benchmarks"]),
         ("Detection & response", "shield", SKY, ["Splunk", "LogRhythm", "EDR/XDR", "SOAR", "ServiceNow", "MITRE ATT&CK"]),
         ("Offensive testing", "bug", ROSE, ["Metasploit", "Burp Suite", "Kali Linux", "OWASP Top 10"]),
         ("Cloud & identity", "cloud", MINT, ["AWS", "Azure", "GCP", "Okta", "Active Directory", "Zero Trust"]),
         ("Automation & frameworks", "term", PEACH, ["Python", "PowerShell", "Ansible", "Bash", "NIST", "ISO 27001", "HIPAA"])]
def stack():
    W, y, out = 900, 74, [label(30, 38, "02", "Toolkit", SKY)]
    for gi, (g, ic, c, items) in enumerate(STACK):
        out.append(f'<circle cx="38" cy="{y-5}" r="11" fill="{TINT[c]}"/>{icon(ic, 30, y-13, 16, c)}<text x="58" y="{y}" font-size="13" font-weight="700" fill="{INK}">{esc(g)}</text>')
        x, yy = 30, y + 12
        for j, t in enumerate(items):
            w = len(t) * 7.5 + 26
            if x + w > W - 30: x, yy = 30, yy + 38
            out.append(f'<g class="chip" style="animation-delay:{(gi*7+j)*0.2:.1f}s"><rect x="{x}" y="{yy}" width="{w:.0f}" height="29" rx="14.5" fill="{TINT[c]}" stroke="{c}" stroke-opacity=".25"/>'
                       f'<text x="{x+w/2:.0f}" y="{yy+19}" font-size="13" fill="{INK}" text-anchor="middle">{esc(t)}</text></g>')
            x += w + 8
        y = yy + 66
    H = y - 18
    style = """.chip{animation:ch 9s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes ch{0%,100%{transform:none}4%{transform:translateY(-2px)}8%{transform:none}}"""
    save("03-stack.svg", card(W, H, "".join(out), style))

# ---------- 04 stats + languages ----------
def stats(d):
    W, H = 440, 270
    rows = [("Total contributions", d["total"], LAV), ("Commits", d["commits"], SKY), ("Pull requests", d["prs"], MINT),
            ("Issues", d["issues"], PEACH), ("Repos created", d["newrepos"], ROSE)]
    mx = max(1, max(v for _, v, _ in rows)); out = [label(28, 40, "03", "GitHub stats", LAV)]
    for i, (l, v, c) in enumerate(rows):
        y = 80 + i * 34; bw = 150 * v / mx
        out.append(f'<text x="28" y="{y}" font-size="13.5" fill="{MUT}">{l}</text><text x="250" y="{y}" font-size="14" font-weight="800" fill="{INK}" text-anchor="end">{v:,}</text>'
                   f'<rect x="262" y="{y-10}" width="150" height="9" rx="4.5" fill="{TINT[c]}"/><rect x="262" y="{y-10}" width="{max(bw,6):.0f}" height="9" rx="4.5" fill="{c}" class="bar" style="animation-delay:{i*0.25}s"/>')
    out.append(f'<text x="28" y="252" class="m" font-size="10" fill="{DIM}">last 12 months · auto-refreshed {d["updated"]}</text>')
    style = """.bar{transform-box:fill-box;transform-origin:left;animation:br 7s ease-in-out infinite}@keyframes br{0%,100%{transform:none}50%{transform:scaleX(.9)}}"""
    save("04-stats.svg", card(W, H, "".join(out), style))

def languages(d):
    W, H = 440, 270
    L = sorted(d["langs"].items(), key=lambda kv: -kv[1][0])[:5]; tot = sum(v[0] for _, v in L) or 1
    cx, cy, r = 110, 152, 60; C = 2 * math.pi * r; off = 0; arcs, leg = [], []
    pal = [LAV, SKY, MINT, PEACH, ROSE]
    for i, (n, (sz, col)) in enumerate(L):
        frac = sz / tot; ln = C * frac
        arcs.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{pal[i]}" stroke-width="20" stroke-dasharray="{max(ln-3,1):.1f} {C:.1f}" stroke-dashoffset="{-off:.1f}" stroke-linecap="round" transform="rotate(-90 {cx} {cy})"/>')
        off += ln; y = 94 + i * 32
        leg.append(f'<circle cx="222" cy="{y-5}" r="6" fill="{pal[i]}"/><text x="236" y="{y}" font-size="13.5" fill="{INK}">{esc(n)}</text><text x="412" y="{y}" class="m" font-size="12" fill="{MUT}" text-anchor="end">{frac*100:.1f}%</text>')
    body = (label(28, 40, "04", "Languages", MINT) + f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#f1f0f8" stroke-width="20"/><g class="rot">{"".join(arcs)}</g>'
            f'<text x="{cx}" y="{cy+2}" font-size="22" font-weight="800" fill="{INK}" text-anchor="middle">{len(d["langs"])}</text><text x="{cx}" y="{cy+20}" font-size="11" fill="{MUT}" text-anchor="middle">languages</text>' + "".join(leg))
    style = f".rot{{transform-origin:{cx}px {cy}px;animation:rt 40s linear infinite}}@keyframes rt{{to{{transform:rotate(360deg)}}}}"
    save("04-languages.svg", card(W, H, body, style))

# ---------- 05 impact ----------
def impact():
    W, H = 900, 236
    items = [("20,662", "public records verified", "Civic311 research", LAV, "radar"), ("95%", "less manual audit work", "Johnson-Lancaster", SKY, "bolt"),
             ("4", "security engagements", "across 3 industries", MINT, "shield"), ("36", "inconsistencies flagged", "evidence-backed", PEACH, "spark")]
    out = [label(30, 40, "05", "Impact", PEACH)]
    for i, (v, t, sub, c, ic) in enumerate(items):
        x = 30 + i * 213.5
        out.append(f'<g class="lift" style="animation-delay:{i*0.6}s"><rect x="{x}" y="62" width="199.5" height="146" rx="18" fill="{TINT[c]}"/>'
                   f'<circle cx="{x+172}" cy="88" r="15" fill="#fff"/>{icon(ic, x+163, 79, 18, c)}'
                   f'<text x="{x+20}" y="128" font-size="36" font-weight="800" fill="{INK}">{v}</text>'
                   f'<text x="{x+20}" y="160" font-size="13.5" fill="{INK}">{esc(t)}</text>'
                   f'<text x="{x+20}" y="184" font-size="11.5" fill="{c}" font-weight="700">{esc(sub)}</text></g>')
    style = ".lift{animation:lf 7s ease-in-out infinite}@keyframes lf{0%,100%{transform:none}8%{transform:translateY(-4px)}16%{transform:none}}"
    save("05-impact.svg", card(W, H, "".join(out), style, bg=("#ffffff", "#fffaf3")))

# ---------- 06 recently shipped (auto) ----------
def ago(iso):
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00")); n = dt.datetime.now(dt.timezone.utc); s = (n - t).total_seconds()
    if s < 3600: return "just now"
    if s < 86400: return f"{int(s//3600)}h ago"
    if s < 86400 * 30: return f"{int(s//86400)}d ago"
    return t.strftime("%b %Y")
def recent(d):
    rec = d.get("recent", [])[:4]
    W = 900; H = 84 + max(1, len(rec)) * 58 + 10
    out = [label(30, 40, "06", "Recently shipped", ROSE), f'<text x="{W-30}" y="40" font-size="11.5" fill="{DIM}" text-anchor="end">updates automatically from GitHub</text>']
    cols = [LAV, SKY, MINT, PEACH]
    for i, r in enumerate(rec):
        y = 66 + i * 58; c = cols[i % 4]
        desc = r["desc"] if len(r["desc"]) < 78 else r["desc"][:75] + "…"
        out.append(f'<g class="row" style="animation-delay:{i*0.5}s"><rect x="30" y="{y}" width="{W-60}" height="48" rx="14" fill="#fff" stroke="{LINE}"/>'
                   f'<rect x="30" y="{y}" width="6" height="48" rx="3" fill="{c}"/>'
                   f'<text x="54" y="{y+21}" font-size="14.5" font-weight="700" fill="{INK}">{esc(r["name"])}</text>'
                   f'<text x="54" y="{y+38}" font-size="12" fill="{MUT}">{esc(desc or "—")}</text>'
                   + (f'<rect x="{W-200}" y="{y+13}" width="{len(r["lang"])*7.5+30:.0f}" height="22" rx="11" fill="{TINT[c]}"/><circle cx="{W-188}" cy="{y+24}" r="4" fill="{r["color"] or c}"/><text x="{W-178}" y="{y+28}" font-size="11" fill="{INK}">{esc(r["lang"])}</text>' if r["lang"] else "")
                   + f'<text x="{W-46}" y="{y+28}" class="m" font-size="11" fill="{DIM}" text-anchor="end">{ago(r["pushed"])}</text></g>')
    style = ".row rect:first-child{animation:rw 8s ease-in-out infinite}@keyframes rw{0%,100%{stroke:#e4e1f3}10%{stroke:#8b5cf6}20%{stroke:#e4e1f3}}"
    save("06-recent.svg", card(W, H, "".join(out), style))

# ---------- 08 repo cards ----------
REPOS = [("civic311", "Research", "#8b5cf6", "Independent municipal data-integrity framework: are 20,662 city service-request closures backed by evidence?", ("#ede9fe", "#ddd6fe")),
         ("clearpath-jobs", "JavaScript", "#f1e05a", "Job-search OS: live postings from 130+ career APIs, an application pipeline and AI-tailored resumes.", ("#e0f2fe", "#bae6fd")),
         ("ganesh_portfolio", "HTML", "#e34c26", "Editorial cybersecurity portfolio: in-page intro video, animated case studies and a web resume.", ("#dcfce7", "#bbf7d0")),
         ("flaskApp", "Python", "#3572A5", "Flask club website with user registration, login sessions and a MySQL backend, ready to deploy.", ("#ffedd5", "#fed7aa"))]
def repos():
    for i, (n, lang, lc, desc, (c1, c2)) in enumerate(REPOS, 1):
        W, H = 440, 176
        words, lines, cur = desc.split(), [], ""
        for w in words:
            if len(cur) + len(w) > 50: lines.append(cur); cur = w
            else: cur = (cur + " " + w).strip()
        lines.append(cur)
        txt = "".join(f'<text x="24" y="{82+j*19}" font-size="13.5" fill="#334155">{esc(l)}</text>' for j, l in enumerate(lines[:3]))
        pw = len(lang) * 7.5 + 30
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H+10}" viewBox="0 0 {W} {H+10}">
<style>text{{font-family:{SANS}}}.m{{font-family:{MONO}}}.b{{animation:b 10s ease-in-out infinite;transform-box:fill-box;transform-origin:center}}@keyframes b{{50%{{transform:translate(-14px,10px) scale(1.12)}}}}
.ar{{animation:ar 2.4s ease-in-out infinite}}@keyframes ar{{50%{{transform:translate(2px,-2px)}}}}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient><clipPath id="c"><rect width="{W}" height="{H}" rx="20"/></clipPath></defs>
<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="url(#g)"/><circle cx="{W-50}" cy="10" r="80" fill="#fff" opacity=".45" class="b"/><circle cx="{W-110}" cy="{H+20}" r="60" fill="#fff" opacity=".3" class="b" style="animation-delay:-5s"/></g>
<path transform="translate(22 24) scale(.85)" d="M6 2h9l5 5v15H6zm8 1.5V8h4.5z" fill="{INK}"/>
<text x="48" y="42" font-size="18" font-weight="800" fill="{INK}">{esc(n)}</text>
<rect x="{58+len(n)*10.4:.0f}" y="27" width="50" height="20" rx="10" fill="#fff" fill-opacity=".7"/><text x="{83+len(n)*10.4:.0f}" y="41" class="m" font-size="10" fill="{INK}" text-anchor="middle">Public</text>
<circle cx="{W-34}" cy="36" r="15" fill="#fff"/><g class="ar"><path d="M{W-39} 41 l10 -10 m-7 0 h7 v7" stroke="{INK}" stroke-width="2.4" fill="none" stroke-linecap="round"/></g>
{txt}
<rect x="20" y="{H-42}" width="{pw:.0f}" height="26" rx="13" fill="#fff" fill-opacity=".85"/><circle cx="34" cy="{H-29}" r="5" fill="{lc}"/><text x="45" y="{H-25}" class="m" font-size="11.5" fill="{INK}">{lang}</text>
</svg>'''
        save(f"08-repo-{i}.svg", svg)

# ---------- 09 links + 10 footer ----------
LINKS = [("mail", "Email", ROSE), ("in", "LinkedIn", "#0a66c2"), ("web", "Portfolio", LAV), ("gh", "GitHub", INK), ("doc", "Resume", MINT)]
def links():
    for i, (ic, t, c) in enumerate(LINKS, 1):
        W, H = 168, 52
        save(f"09-link-{i}-{t.lower()}.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<style>text{{font-family:{SANS}}}.u{{animation:u 3s ease-in-out infinite;transform-box:fill-box;transform-origin:left}}@keyframes u{{0%,100%{{transform:scaleX(.35)}}50%{{transform:scaleX(1)}}}}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="26" fill="#fff" stroke="{LINE}"/><circle cx="31" cy="26" r="16" fill="{c}" fill-opacity=".12"/>{icon(ic, 21, 16, 20, c)}
<text x="58" y="32" font-size="15" font-weight="700" fill="{INK}">{t}</text><rect x="58" y="{H-11}" width="{W-84}" height="3" rx="1.5" fill="{c}" class="u" style="animation-delay:{i*0.3}s"/></svg>''')

def footer():
    W, H = 900, 140
    body = (f'<text x="450" y="66" font-size="26" font-weight="800" fill="{INK}" text-anchor="middle">Find what\'s wrong. <tspan fill="url(#brand)">Prove it with evidence.</tspan></text>'
            f'<text x="450" y="98" font-size="13" fill="{MUT}" text-anchor="middle">Thanks for stopping by ✦ this profile refreshes itself every day</text>'
            + "".join(f'<circle cx="{390+i*30}" cy="120" r="5" fill="{c}" class="d" style="animation-delay:{i*0.25}s"/>' for i, c in enumerate([LAV, SKY, MINT, PEACH])))
    save("10-footer.svg", card(W, H, body, ".d{animation:dd 2s ease-in-out infinite}@keyframes dd{50%{transform:translateY(-5px)}}", bg=("#f5f3ff", "#ecfdf5")))

# ---------- README cache-busting ----------
def stamp_readme():
    p = REPO / "README.md"
    if not p.exists(): return
    s = p.read_text()
    def sub(m):
        f = CARDS / m.group(1)
        if not f.exists(): return m.group(0)
        h = hashlib.sha1(f.read_bytes()).hexdigest()[:8]
        return f'./profile/cards/{m.group(1)}?v={h}'
    s2 = re.sub(r'\./profile/cards/([\w.-]+\.svg)(?:\?v=\w+)?', sub, s)
    if s2 != s: p.write_text(s2)

if __name__ == "__main__":
    d = load()
    for old in ("05-streak.svg", "06-contributions.svg", "07-activity.svg"):
        (CARDS / old).unlink(missing_ok=True)
    header(d); about(); stack(); stats(d); languages(d); impact(); recent(d); repos(); links(); footer()
    stamp_readme()
    print("rendered", len(list(CARDS.glob("*.svg"))), "cards ·", d["total"], "contributions")
