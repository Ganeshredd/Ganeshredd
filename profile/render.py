#!/usr/bin/env python3
"""Render animated SVG cards for the GitHub profile README.

Pulls live data from the GitHub GraphQL API (GITHUB_TOKEN) and caches it in
profile/data.json, so a failed API call never breaks the cards.
Run daily by .github/workflows/profile-cards.yml.
"""
import base64, datetime as dt, html, json, math, os, urllib.request
from pathlib import Path

USER = "Ganeshredd"
ROOT = Path(__file__).resolve().parent
CARDS = ROOT / "cards"
CACHE = ROOT / "data.json"
CARDS.mkdir(exist_ok=True)

# ---------- palette ----------
BG, BG2, LINE = "#0b0f16", "#111824", "#1f2a3a"
RED, RED2, PINK = "#ff2d3d", "#ff6b75", "#ffb3b9"
INK, MUT, DIM = "#eef2f7", "#9aa6b5", "#5d6a7b"
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
HEAT = ["#161d29", "#5c1119", "#9b1726", "#e11d30", "#ff5a66"]

def esc(t): return html.escape(str(t), quote=True)

# ---------- data ----------
QUERY = """query($login:String!){user(login:$login){
 followers{totalCount}
 repositories(ownerAffiliations:OWNER,privacy:PUBLIC,first:100){totalCount nodes{isFork stargazerCount
   languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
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
    return {"followers": u["followers"]["totalCount"], "repos": u["repositories"]["totalCount"],
            "stars": sum(r["stargazerCount"] for r in repos if not r["isFork"]),
            "total": cc["contributionCalendar"]["totalContributions"],
            "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
            "issues": cc["totalIssueContributions"], "newrepos": cc["totalRepositoryContributions"],
            "langs": langs, "days": days, "updated": dt.date.today().isoformat()}

def load():
    try:
        d = fetch()
        if d: CACHE.write_text(json.dumps(d, indent=1)); return d
    except Exception as e:
        print("API failed, using cache:", e)
    return json.loads(CACHE.read_text())

def streaks(days):
    cur = best = run = 0
    for _, c in days:
        run = run + 1 if c else 0; best = max(best, run)
    for i, (_, c) in enumerate(reversed(days)):
        if c: cur += 1
        elif i == 0: continue          # today not counted yet
        else: break
    return cur, best, sum(1 for _, c in days if c)

# ---------- helpers ----------
def card(w, h, body, style="", r=18):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<style>text{{font-family:{SANS}}} .m{{font-family:{MONO}}} {style}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<defs><linearGradient id="bgg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{BG2}"/><stop offset="1" stop-color="{BG}"/></linearGradient>
<radialGradient id="glow" cx="1" cy="0" r="1"><stop offset="0" stop-color="{RED}" stop-opacity=".22"/><stop offset=".6" stop-color="{RED}" stop-opacity="0"/></radialGradient>
<pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0H0V28" fill="none" stroke="#ffffff" stroke-opacity=".035"/></pattern></defs>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{r}" fill="url(#bgg)" stroke="{LINE}"/>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{r}" fill="url(#grid)"/>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{r}" fill="url(#glow)"/>
{body}</svg>'''

def label(x, y, n, t):
    return (f'<text x="{x}" y="{y}" class="m" font-size="12" letter-spacing="3" fill="{RED}">///</text>'
            f'<text x="{x+40}" y="{y}" class="m" font-size="12" letter-spacing="3" fill="{MUT}">{n} · {esc(t.upper())}</text>')

def save(name, svg): (CARDS / name).write_text(svg)

ICONS = {  # 24x24 single-path glyphs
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
 "fire": "M13 2s1 3-1 6-4 4-4 8a6 6 0 0012 0c0-3-2-5-2-5s0 3-2 3c0 0 2-4-3-12z",
 "radar": "M12 2a10 10 0 1010 10h-2a8 8 0 11-8-8zm0 4a6 6 0 106 6h-2a4 4 0 11-4-4zm0 4a2 2 0 102 2l7-7-1.4-1.4z",
 "term": "M3 4h18v16H3zm2 2v12h14V6zm2 2l4 4-4 4-1.4-1.4L8.2 12 5.6 9.4zm5 6h5v2h-5z",
 "bug": "M14 4l1.5-2 1.6 1.2L15.8 5A5 5 0 0117 8h3v2h-3v2h3v2h-3a5 5 0 01-10 0H4v-2h3v-2H4V8h3a5 5 0 011.2-3L7 3.2 8.5 2 10 4a5 5 0 014 0z",
 "cloud": "M7 19a5 5 0 01-.6-10A6.5 6.5 0 0119 9.5 4.8 4.8 0 0118.5 19z",
 "py": "M11.9 2c-5 0-4.7 2.2-4.7 2.2v2.3h4.8v.7H5.3S2 6.8 2 11.9s2.9 4.9 2.9 4.9h1.7v-2.4s-.1-2.9 2.8-2.9h4.8s2.7 0 2.7-2.6V4.6S17.3 2 11.9 2zM9.3 3.5a.9.9 0 110 1.8.9.9 0 010-1.8zM12.1 22c5 0 4.7-2.2 4.7-2.2v-2.3H12v-.7h6.7s3.3.4 3.3-4.7-2.9-4.9-2.9-4.9h-1.7v2.4s.1 2.9-2.8 2.9H9.8s-2.7 0-2.7 2.6v4.3S6.7 22 12.1 22zm2.6-1.5a.9.9 0 110-1.8.9.9 0 010 1.8z",
}
def icon(name, x, y, s=16, fill=RED):
    k = s / 24
    return f'<path transform="translate({x} {y}) scale({k})" d="{ICONS[name]}" fill="{fill}"/>'

PHOTO = "data:image/jpeg;base64," + base64.b64encode((ROOT / "portrait.jpg").read_bytes()).decode()

# ---------- 01 header ----------
def header(d):
    W, H, cx, cy, R = 900, 380, 190, 190, 104
    segs = []
    for i in range(48):
        a = i / 48 * 2 * math.pi; r1, r2 = R + 18, R + (32 if i % 6 == 0 else 26)
        col = [RED, RED2, "#ff8a3d", "#5c1119"][(i * 7) % 4] if i % 3 else "#2a1a22"
        segs.append(f'<line x1="{cx+r1*math.cos(a):.1f}" y1="{cy+r1*math.sin(a):.1f}" x2="{cx+r2*math.cos(a):.1f}" y2="{cy+r2*math.sin(a):.1f}" stroke="{col}" stroke-width="4" stroke-linecap="round"/>')
    orbit = []
    for i, n in enumerate(["shield", "lock", "radar", "term", "bug", "cloud", "py", "gh"]):
        a = -math.pi / 2 + i / 8 * 2 * math.pi; x, y = cx + 158 * math.cos(a), cy + 158 * math.sin(a)
        orbit.append(f'<g class="fl" style="animation-delay:-{i*0.7:.1f}s"><circle cx="{x:.1f}" cy="{y:.1f}" r="17" fill="#121a26" stroke="#2c3a4c"/>{icon(n, x-9, y-9, 18, PINK if i%2 else RED)}</g>')
    stats = [(d["followers"], "followers"), (d["repos"], "repositories"), (d["stars"], "stars"), (d["total"], "contributions")]
    sx, st = 430, []
    for v, l in stats:
        st.append(f'<text x="{sx}" y="318" font-size="30" font-weight="800" fill="{INK}" font-style="italic">{v:,}</text><text x="{sx}" y="340" class="m" font-size="10.5" letter-spacing="1" fill="{DIM}">{l}</text>')
        sx += 108
    info = [("pin", "Tampa, FL · open to relocate"), ("cap", "Doctorate in Cybersecurity · University of the Cumberlands"),
            ("bolt", "Focus: Vulnerability mgmt · Threat hunting · Automation")]
    inf = "".join(f'{icon(n, 430, 196+i*26, 15)}<text x="454" y="208+{i*26}" font-size="14" fill="#c5cdd8">{esc(t)}</text>'.replace(f'y="208+{i*26}"', f'y="{208+i*26}"') for i, (n, t) in enumerate(info))
    body = f'''
<defs><clipPath id="pc"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>
<radialGradient id="halo"><stop offset=".55" stop-color="{RED}" stop-opacity=".35"/><stop offset="1" stop-color="{RED}" stop-opacity="0"/></radialGradient>
<linearGradient id="nm" x1="0" x2="1"><stop offset="0" stop-color="{RED}"/><stop offset=".5" stop-color="{PINK}"/><stop offset="1" stop-color="{RED}"/></linearGradient></defs>
<circle cx="{cx}" cy="{cy}" r="{R+60}" fill="url(#halo)" class="pulse"/>
<g class="spin">{''.join(segs)}</g>
<circle cx="{cx}" cy="{cy}" r="{R+8}" fill="none" stroke="{RED}" stroke-width="2" stroke-dasharray="60 14 6 14" class="spin2"/>
<image href="{PHOTO}" xlink:href="{PHOTO}" x="{cx-R}" y="{cy-R}" width="{2*R}" height="{2*R}" clip-path="url(#pc)" preserveAspectRatio="xMidYMid slice"/>
<g clip-path="url(#pc)"><rect x="{cx-R}" y="{cy-R}" width="{2*R}" height="3" fill="{RED}" opacity=".7" class="scan"/></g>
<circle cx="{cx+74}" cy="{cy+74}" r="13" fill="{BG}" stroke="{RED}" stroke-width="2"/><circle cx="{cx+74}" cy="{cy+74}" r="5" fill="#33e07a" class="blink"/>
{''.join(orbit)}
<text x="430" y="78" class="m" font-size="13" fill="{MUT}">~/github <tspan fill="{RED}">$</tspan> whoami</text>
<text x="428" y="122" font-size="36" font-weight="800" font-style="italic" fill="{INK}" letter-spacing="-1" textLength="420" lengthAdjust="spacingAndGlyphs">VENKATAGANESH REDDY</text>
<text x="428" y="162" font-size="36" font-weight="800" font-style="italic" fill="url(#nm)" letter-spacing="-1">ANNAPUREDDY</text>
<text x="430" y="184" class="m" font-size="15" fill="#ffd166">Cybersecurity Analyst · Security Researcher<tspan class="caret" fill="{RED}"> ▍</tspan></text>
{inf}
<line x1="430" y1="282" x2="860" y2="282" stroke="{LINE}"/>
{''.join(st)}'''
    style = f""".spin{{transform-origin:{cx}px {cy}px;animation:sp 26s linear infinite}}
.spin2{{transform-origin:{cx}px {cy}px;animation:sp 14s linear infinite reverse}}
@keyframes sp{{to{{transform:rotate(360deg)}}}}
.pulse{{transform-origin:{cx}px {cy}px;animation:pu 4s ease-in-out infinite}}@keyframes pu{{50%{{transform:scale(1.06);opacity:.7}}}}
.fl{{animation:fl 5s ease-in-out infinite}}@keyframes fl{{50%{{transform:translateY(-5px)}}}}
.scan{{animation:sc 3.5s linear infinite}}@keyframes sc{{from{{transform:translateY(0)}}to{{transform:translateY({2*R}px)}}}}
.blink{{animation:bl 1.6s ease-in-out infinite}}@keyframes bl{{50%{{opacity:.3}}}}
.caret{{animation:bl 1.1s steps(1) infinite}}"""
    save("01-header.svg", card(W, H, body, style))

# ---------- 02 about (chat) ----------
def about():
    W = 900; msgs = [("l", "Hey! Quick intro?"), ("r", "Hi, I'm Ganesh, a cybersecurity analyst on contract work."),
        ("l", "What do you actually do?"), ("r", "I find what's wrong in systems and prove it with evidence."),
        ("l", "Like what?"), ("r", "Vulnerability scans, threat hunting in Splunk, and automation that cuts audit work 95%."),
        ("l", "Open to new roles?"), ("r", "Yes: vulnerability management, SOC and security engineering.")]
    y, out = 104, []
    for i, (side, t) in enumerate(msgs):
        w = len(t) * 7.4 + 30
        x = 30 if side == "l" else W - 30 - w
        fill, col = ("#1a2230", "#e3e8ef") if side == "l" else (RED if i % 4 == 1 else "#7a1520", "#fff")
        tail = (f'<path d="M{x+6} {y+34} l-8 6 l14 -4z" fill="{fill}"/>' if side == "l"
                else f'<path d="M{x+w-6} {y+34} l8 6 l-14 -4z" fill="{fill}"/>')
        out.append(f'<g class="pop" style="animation-delay:{i*0.35:.2f}s">{tail}<rect x="{x}" y="{y}" width="{w:.0f}" height="38" rx="14" fill="{fill}"/>'
                   f'<text x="{x+15}" y="{y+24}" font-size="13.5" font-weight="{600 if side=="r" else 500}" fill="{col}">{esc(t)}</text></g>')
        y += 48
    H = y + 70
    dots = "".join(f'<circle cx="{52+i*12}" cy="{y+22}" r="4" fill="{MUT}" class="dot" style="animation-delay:{i*0.2}s"/>' for i in range(3))
    body = f'''<defs><clipPath id="av"><circle cx="46" cy="38" r="18"/></clipPath></defs>
<rect x="1" y="1" width="{W-2}" height="74" rx="17" fill="#0e141e"/><rect x="1" y="60" width="{W-2}" height="15" fill="#0e141e"/>
<line x1="1" y1="75" x2="{W-1}" y2="75" stroke="{LINE}"/>
<image href="{PHOTO}" xlink:href="{PHOTO}" x="28" y="20" width="36" height="36" clip-path="url(#av)"/>
<circle cx="60" cy="52" r="5" fill="#33e07a" stroke="#0e141e" stroke-width="2"/>
<text x="78" y="36" font-size="15" font-weight="700" fill="{INK}">Venkataganesh Reddy</text>
<text x="78" y="55" class="m" font-size="11" fill="#7ee2a0">online · monitoring alerts</text>
<text x="{W-30}" y="44" class="m" font-size="11" letter-spacing="2" fill="{DIM}" text-anchor="end">01 · ABOUT ME</text>
{''.join(out)}
<rect x="30" y="{y+4}" width="66" height="36" rx="14" fill="#1a2230"/>{dots}'''
    style = """.pop{animation:pp 9s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes pp{0%,100%{transform:none}3%{transform:scale(1.03)}6%{transform:none}}
.dot{animation:dt 1.2s ease-in-out infinite}@keyframes dt{50%{opacity:.2;transform:translateY(-3px)}}"""
    save("02-about.svg", card(W, H, body, style))

# ---------- 03 toolkit ----------
STACK = [("Vulnerability management", "radar", ["Rapid7 InsightVM", "Nessus", "Qualys", "OpenVAS", "NVD", "CVSS", "CIS Benchmarks"]),
         ("Detection & response", "shield", ["Splunk", "LogRhythm", "EDR/XDR", "SOAR", "ServiceNow", "MITRE ATT&CK"]),
         ("Offensive testing", "bug", ["Metasploit", "Burp Suite", "Kali Linux", "OWASP Top 10"]),
         ("Cloud & identity", "cloud", ["AWS", "Azure", "GCP", "Okta", "Active Directory", "Zero Trust"]),
         ("Automation & frameworks", "term", ["Python", "PowerShell", "Ansible", "Bash", "NIST", "ISO 27001", "HIPAA"])]
def stack():
    W, y, out = 900, 70, []
    for gi, (g, ic, items) in enumerate(STACK):
        out.append(f'{icon(ic, 30, y-14, 16)}<text x="54" y="{y}" class="m" font-size="11.5" letter-spacing="2" fill="{MUT}">{esc(g.upper())}</text>')
        x, yy = 30, y + 14
        for j, t in enumerate(items):
            w = len(t) * 7.6 + 26
            if x + w > W - 30: x, yy = 30, yy + 38
            out.append(f'<g class="chip" style="animation-delay:{(gi*7+j)*0.18:.2f}s"><rect x="{x}" y="{yy}" width="{w:.0f}" height="28" rx="8" fill="#101826" stroke="#2a3a4e"/>'
                       f'<circle cx="{x+12}" cy="{yy+14}" r="3" fill="{RED}"/><text x="{x+21}" y="{yy+18.5}" font-size="13" fill="#dfe4ea">{esc(t)}</text></g>')
            x += w + 8
        y = yy + 64
    H = y - 18
    style = """.chip rect{animation:ch 8s ease-in-out infinite}@keyframes ch{0%,100%{stroke:#2a3a4e}4%{stroke:#ff2d3d}10%{stroke:#2a3a4e}}"""
    save("03-stack.svg", card(W, H, label(30, 36, "02", "Toolkit") + "".join(out), style))

# ---------- 04 stats + languages ----------
def stats(d):
    W, H = 440, 270
    rows = [("Total contributions", d["total"]), ("Commits", d["commits"]), ("Pull requests", d["prs"]),
            ("Issues", d["issues"]), ("Repos created", d["newrepos"])]
    mx = max(1, max(v for _, v in rows)); out = []
    for i, (l, v) in enumerate(rows):
        y = 78 + i * 36; bw = 150 * v / mx
        out.append(f'<text x="28" y="{y}" font-size="13.5" fill="#c5cdd8">{l}</text><text x="250" y="{y}" font-size="14" font-weight="700" fill="{INK}" text-anchor="end">{v:,}</text>'
                   f'<rect x="262" y="{y-10}" width="150" height="8" rx="4" fill="#182131"/><rect x="262" y="{y-10}" width="{max(bw,4):.0f}" height="8" rx="4" fill="url(#bar)" class="bar" style="animation-delay:{i*0.2}s"/>')
    body = f'<defs><linearGradient id="bar" x1="0" x2="1"><stop offset="0" stop-color="#9b1726"/><stop offset="1" stop-color="{RED2}"/></linearGradient></defs>' + label(28, 36, "03", "GitHub stats") + "".join(out) + f'<text x="28" y="252" class="m" font-size="10" fill="{DIM}">last 12 months · refreshed {d["updated"]}</text>'
    style = """.bar{transform-box:fill-box;transform-origin:left;animation:br 6s ease-in-out infinite}@keyframes br{0%,100%{transform:none}50%{transform:scaleX(.92)}}"""
    save("04-stats.svg", card(W, H, body, style))

def languages(d):
    W, H = 440, 270
    L = sorted(d["langs"].items(), key=lambda kv: -kv[1][0])[:5]; tot = sum(v[0] for _, v in L) or 1
    cx, cy, r = 110, 150, 62; C = 2 * math.pi * r; off = 0; arcs, leg = [], []
    pal = [RED, "#ff8a3d", "#ffd166", PINK, "#7a8aa0"]
    for i, (n, (sz, col)) in enumerate(L):
        frac = sz / tot; ln = C * frac
        arcs.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{pal[i]}" stroke-width="18" stroke-dasharray="{max(ln-2,1):.1f} {C:.1f}" stroke-dashoffset="{-off:.1f}" transform="rotate(-90 {cx} {cy})"/>')
        off += ln
        y = 92 + i * 32
        leg.append(f'<rect x="216" y="{y-11}" width="12" height="12" rx="3" fill="{pal[i]}"/><text x="238" y="{y}" font-size="13.5" fill="#dfe4ea">{esc(n)}</text><text x="412" y="{y}" class="m" font-size="12.5" fill="{MUT}" text-anchor="end">{frac*100:.1f}%</text>')
    body = label(28, 36, "04", "Languages") + f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#182131" stroke-width="18"/><g class="rot">{"".join(arcs)}</g><text x="{cx}" y="{cy+5}" font-size="13" font-weight="700" fill="{INK}" text-anchor="middle">{len(d["langs"])} langs</text>' + "".join(leg)
    style = f".rot{{transform-origin:{cx}px {cy}px;animation:rt 30s linear infinite}}@keyframes rt{{to{{transform:rotate(360deg)}}}}"
    save("04-languages.svg", card(W, H, body, style))

# ---------- 05 streak ----------
def streak(d):
    W, H = 900, 200; cur, best, active = streaks(d["days"])
    cols = [(f'{d["total"]:,}', "Total contributions", "last 12 months", "radar"), (str(cur), "Current streak", "days in a row", "fire"), (str(best), "Longest streak", f"{active} active days", "bolt")]
    out = []
    for i, (v, t, s, ic) in enumerate(cols):
        x = 150 + i * 300
        if i: out.append(f'<line x1="{x-150}" y1="40" x2="{x-150}" y2="{H-40}" stroke="{LINE}"/>')
        hl = i == 1
        out.append(f'<circle cx="{x}" cy="78" r="38" fill="none" stroke="{RED if hl else "#2a3a4e"}" stroke-width="{4 if hl else 2}" {"class=\"ring\"" if hl else ""}/>'
                   f'{icon(ic, x-11, 24, 22, "#ff8a3d" if hl else RED)}'
                   f'<text x="{x}" y="90" font-size="30" font-weight="800" fill="{INK}" text-anchor="middle" font-style="italic">{v}</text>'
                   f'<text x="{x}" y="146" font-size="15" font-weight="700" fill="{RED2 if hl else INK}" text-anchor="middle">{t}</text>'
                   f'<text x="{x}" y="166" class="m" font-size="11" fill="{DIM}" text-anchor="middle">{s}</text>')
    style = ".ring{stroke-dasharray:200 40;transform-origin:450px 78px;animation:rg 6s linear infinite}@keyframes rg{to{transform:rotate(360deg)}}"
    save("05-streak.svg", card(W, H, "".join(out), style))

# ---------- 06 contribution radar ----------
def contributions(d):
    W, H = 900, 250; days = d["days"]; S, G = 12, 3; X0, Y0 = 50, 64
    first = dt.date.fromisoformat(days[0][0]); pad = (first.weekday() + 1) % 7
    mx = max([c for _, c in days] + [1]); cells, months, seen = [], [], set()
    for i, (ds, c) in enumerate(days):
        k = i + pad; wk, dy = divmod(k, 7); x, y = X0 + wk * (S + G), Y0 + dy * (S + G)
        lvl = 0 if c == 0 else min(4, 1 + int(3 * c / mx + .5))
        cls = f' class="hot" style="animation-delay:{wk*0.11:.2f}s"' if c else ""
        cells.append(f'<rect x="{x}" y="{y}" width="{S}" height="{S}" rx="3" fill="{HEAT[lvl]}"{cls}><title>{ds}: {c}</title></rect>')
        dd = dt.date.fromisoformat(ds)
        if dd.day <= 7 and dy == 0 and (dd.year, dd.month) not in seen:
            seen.add((dd.year, dd.month)); months.append(f'<text x="{x}" y="{Y0-10}" class="m" font-size="10" fill="{DIM}">{dd.strftime("%b")}</text>')
    wks = (len(days) + pad + 6) // 7; gx1 = X0 + wks * (S + G)
    wd = "".join(f'<text x="{X0-10}" y="{Y0+r*(S+G)+10}" class="m" font-size="9.5" fill="{DIM}" text-anchor="end">{n}</text>' for r, n in [(1, "Mon"), (3, "Wed"), (5, "Fri")])
    leg = "".join(f'<rect x="{770+i*15}" y="{H-36}" width="11" height="11" rx="2" fill="{c}"/>' for i, c in enumerate(HEAT))
    body = (label(30, 34, "05", "Contribution radar") + f'<text x="{W-30}" y="34" class="m" font-size="11" fill="{MUT}" text-anchor="end">{d["total"]:,} contributions in the last year</text>'
        + "".join(months) + wd + "".join(cells)
        + f'<defs><linearGradient id="sw" x1="0" x2="1"><stop offset="0" stop-color="{RED}" stop-opacity="0"/><stop offset="1" stop-color="{RED}" stop-opacity=".35"/></linearGradient></defs>'
        + f'<g class="sweep"><rect x="{X0-60}" y="{Y0-4}" width="60" height="{7*(S+G)+4}" fill="url(#sw)"/><rect x="{X0-2}" y="{Y0-4}" width="2" height="{7*(S+G)+4}" fill="{RED}"/></g>'
        + f'<text x="30" y="{H-26}" class="m" font-size="10.5" fill="{DIM}">the scanner sweeps the year; every lit cell is a day of shipped work</text>'
        + f'<text x="740" y="{H-26}" class="m" font-size="10" fill="{DIM}" text-anchor="end">Less</text>{leg}<text x="852" y="{H-26}" class="m" font-size="10" fill="{DIM}">More</text>')
    dur = wks * 0.11
    style = f""".sweep{{animation:swp {dur:.1f}s linear infinite}}@keyframes swp{{from{{transform:translateX(0)}}to{{transform:translateX({gx1-X0+60}px)}}}}
.hot{{animation:hot {dur:.1f}s linear infinite}}@keyframes hot{{0%{{fill:#fff;filter:drop-shadow(0 0 4px {RED})}}6%,100%{{filter:none}}}}"""
    save("06-contributions.svg", card(W, H, body, style))

# ---------- 07 activity (60 days) ----------
def activity(d):
    W, H = 900, 260; last = d["days"][-60:]; mx = max([c for _, c in last] + [4])
    X0, X1, Y0, Y1 = 50, 870, 62, 200; n = len(last)
    pts = [(X0 + i * (X1 - X0) / (n - 1), Y1 - (Y1 - Y0) * c / mx) for i, (_, c) in enumerate(last)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    grid = "".join(f'<line x1="{X0}" y1="{Y1-(Y1-Y0)*f}" x2="{X1}" y2="{Y1-(Y1-Y0)*f}" stroke="#ffffff" stroke-opacity=".06" stroke-dasharray="3 5"/><text x="{X1+6}" y="{Y1-(Y1-Y0)*f+4}" class="m" font-size="9.5" fill="{DIM}">{round(mx*f)}</text>' for f in (.25, .5, .75, 1))
    ticks = "".join(f'<text x="{pts[i][0]:.0f}" y="{Y1+22}" class="m" font-size="10" fill="{DIM}" text-anchor="middle">{dt.date.fromisoformat(last[i][0]).strftime("%d %b")}</text>' for i in range(0, n, 10))
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{BG}" stroke="{RED2}" stroke-width="2" class="pk"><title>{last[i][0]}: {last[i][1]}</title></circle>' for i, (x, y) in enumerate(pts) if last[i][1])
    L = 3000
    body = (label(30, 34, "06", "Activity · last 60 days")
        + f'<defs><linearGradient id="ar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{RED}" stop-opacity=".45"/><stop offset="1" stop-color="{RED}" stop-opacity="0"/></linearGradient></defs>'
        + grid + f'<line x1="{X0}" y1="{Y1}" x2="{X1}" y2="{Y1}" stroke="{LINE}"/>'
        + f'<polygon points="{X0},{Y1} {line} {X1},{Y1}" fill="url(#ar)"/>'
        + f'<polyline points="{line}" fill="none" stroke="{RED}" stroke-width="2.5" stroke-linejoin="round" class="ln"/>' + dots + ticks)
    style = f""".ln{{stroke-dasharray:{L};animation:ln 8s ease-in-out infinite}}@keyframes ln{{0%{{stroke-dashoffset:0}}45%{{stroke-dashoffset:-{L}}}45.01%{{stroke-dashoffset:{L}}}90%,100%{{stroke-dashoffset:0}}}}
.pk{{animation:pk 2s ease-in-out infinite}}@keyframes pk{{50%{{stroke-width:4}}}}"""
    save("07-activity.svg", card(W, H, body, style))


# ---------- 05 impact ----------
def impact():
    W, H = 900, 230
    items = [("20,662", "public records verified", "Civic311 research"), ("95%", "less manual audit work", "Johnson-Lancaster"),
             ("4", "security engagements", "3 industries"), ("36", "inconsistencies flagged", "evidence-backed")]
    out = [label(30, 36, "05", "Impact")]
    for i, (v, t, sub) in enumerate(items):
        x = 30 + i * 213.5
        out.append(f'<g class="imp" style="animation-delay:{i*0.5}s"><rect x="{x}" y="60" width="199.5" height="140" rx="14" fill="#101826" stroke="#24303f"/>'
                   f'<rect x="{x}" y="60" width="4" height="140" rx="2" fill="{RED}"/>'
                   f'<text x="{x+22}" y="112" font-size="38" font-weight="800" font-style="italic" fill="{INK}">{v}</text>'
                   f'<text x="{x+22}" y="146" font-size="13.5" fill="#dfe4ea">{esc(t)}</text>'
                   f'<text x="{x+22}" y="172" class="m" font-size="10.5" letter-spacing="1" fill="{DIM}">{esc(sub.upper())}</text></g>')
    style = ".imp rect:first-child{animation:ip 6s ease-in-out infinite}@keyframes ip{0%,100%{stroke:#24303f}10%{stroke:#ff2d3d}25%{stroke:#24303f}}"
    save("05-impact.svg", card(W, H, "".join(out), style))

# ---------- 08 repo cards ----------
REPOS = [("civic311", "Research", "#ff2d3d", "Independent municipal data-integrity framework: are 20,662 city service-request closures backed by evidence?", ("#ff6b75", "#ff9aa2")),
         ("clearpath-jobs", "JavaScript", "#f1e05a", "Job-search OS: live postings from 130+ career APIs, an application pipeline and AI-tailored resumes.", ("#ffb15c", "#ffd59a")),
         ("ganesh_portfolio", "HTML", "#e34c26", "Editorial cybersecurity portfolio: in-page intro video, animated case studies and a web resume.", ("#7fdcc0", "#bff0de")),
         ("flaskApp", "Python", "#3572A5", "Flask club website with user registration, login sessions and a MySQL backend, ready to deploy.", ("#c9a7ff", "#e6d7ff"))]
def repos():
    for i, (n, lang, lc, desc, (c1, c2)) in enumerate(REPOS, 1):
        W, H = 440, 176
        words, lines, cur = desc.split(), [], ""
        for w in words:
            if len(cur) + len(w) > 50: lines.append(cur); cur = w
            else: cur = (cur + " " + w).strip()
        lines.append(cur)
        txt = "".join(f'<text x="24" y="{82+j*19}" font-size="13.5" fill="#2a1d22">{esc(l)}</text>' for j, l in enumerate(lines[:3]))
        pw = len(lang) * 7.5 + 30
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H+10}" viewBox="0 0 {W} {H+10}">
<style>text{{font-family:{SANS}}}.m{{font-family:{MONO}}}.b{{animation:b 9s ease-in-out infinite;transform-box:fill-box;transform-origin:center}}@keyframes b{{50%{{transform:translate(-14px,10px) scale(1.12)}}}}
.ar{{animation:ar 2.4s ease-in-out infinite}}@keyframes ar{{50%{{transform:translate(2px,-2px)}}}}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient><clipPath id="c"><rect width="{W}" height="{H}" rx="18"/></clipPath></defs>
<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="url(#g)"/><circle cx="{W-50}" cy="10" r="80" fill="#fff" opacity=".18" class="b"/><circle cx="{W-110}" cy="{H+20}" r="60" fill="#000" opacity=".06" class="b" style="animation-delay:-4s"/></g>
<path transform="translate(22 24) scale(.85)" d="M6 2h9l5 5v15H6zm8 1.5V8h4.5z" fill="#1d1418"/>
<text x="48" y="42" font-size="18" font-weight="800" fill="#1d1418">{esc(n)}</text>
<rect x="{58+len(n)*10.4:.0f}" y="27" width="50" height="20" rx="10" fill="none" stroke="#1d1418" stroke-opacity=".45"/><text x="{83+len(n)*10.4:.0f}" y="41" class="m" font-size="10" fill="#1d1418" text-anchor="middle">Public</text>
<circle cx="{W-34}" cy="36" r="15" fill="#1d1418"/><g class="ar"><path d="M{W-39} {41} l10 -10 m-7 0 h7 v7" stroke="{c1}" stroke-width="2.4" fill="none" stroke-linecap="round"/></g>
{txt}
<rect x="20" y="{H-42}" width="{pw:.0f}" height="26" rx="13" fill="#1d1418"/><circle cx="34" cy="{H-29}" r="5" fill="{lc}"/><text x="45" y="{H-25}" class="m" font-size="11.5" fill="#fff">{lang}</text>
</svg>'''
        save(f"08-repo-{i}.svg", svg)

# ---------- 09 links + footer ----------
LINKS = [("mail", "Email", RED), ("in", "LinkedIn", "#0a66c2"), ("web", "Portfolio", "#ff8a3d"), ("gh", "GitHub", "#e6edf3"), ("doc", "Resume", "#33e07a")]
def links():
    for i, (ic, t, c) in enumerate(LINKS, 1):
        W, H = 168, 52
        save(f"09-link-{i}-{t.lower()}.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<style>text{{font-family:{SANS}}}.u{{animation:u 3s ease-in-out infinite;transform-box:fill-box;transform-origin:left}}@keyframes u{{0%,100%{{transform:scaleX(.35)}}50%{{transform:scaleX(1)}}}}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="12" fill="{BG2}" stroke="{LINE}"/>{icon(ic, 20, 15, 22, c)}
<text x="54" y="32" font-size="15" font-weight="700" fill="{INK}">{t}</text><rect x="14" y="{H-5}" width="{W-28}" height="3" rx="1.5" fill="{c}" class="u" style="animation-delay:{i*0.3}s"/></svg>''')

def footer():
    W, H = 900, 130
    body = (f'<text x="450" y="60" font-size="26" font-weight="800" font-style="italic" fill="{INK}" text-anchor="middle">Find what\'s wrong. <tspan fill="{RED}">Prove it with evidence.</tspan></text>'
            f'<text x="450" y="92" class="m" font-size="12" letter-spacing="2" fill="{DIM}" text-anchor="middle">THANKS FOR STOPPING BY · GANESH&lt;/&gt;</text>'
            f'<rect x="300" y="108" width="300" height="2" rx="1" fill="{RED}" class="ft"/>')
    save("10-footer.svg", card(W, H, body, ".ft{transform-box:fill-box;transform-origin:center;animation:ft 4s ease-in-out infinite}@keyframes ft{50%{transform:scaleX(.3)}}"))

if __name__ == "__main__":
    d = load()
    for old in ('05-streak.svg', '06-contributions.svg', '07-activity.svg'):
        (CARDS / old).unlink(missing_ok=True)
    header(d); about(); stack(); stats(d); languages(d); impact(); repos(); links(); footer()
    print("rendered", len(list(CARDS.glob("*.svg"))), "cards ·", d["total"], "contributions")
