"""Fetch public numbers and redraw the profile SVGs. Needs GITHUB_TOKEN. Standard library only."""
import json
import os
import textwrap
import urllib.request
from datetime import datetime, timezone

USER = "aaronzi"
ORCID = "0009-0001-2476-8415"
ORGS = ("eclipse-basyx", "eclipse-aascw")
FIRST_YEAR = 2022
WIDE, NARROW, CARD, MEDIUM, COMPACT = 840, 400, 418, 296, 196
THIRD, MEDIUM_THIRD, COMPACT_THIRD = 277, 196, 126
SKILLS = {
    "Languages": ("Go", "TypeScript", "Java", "Python", "C#"),
    "Web": ("Vue", "Nuxt", "Vuetify", "Vite", "Electron"),
    "Platform": ("Docker", "Kubernetes", "Helm", "PostgreSQL", "MongoDB", "Spring"),
    "Industry": ("OPC UA", "MQTT", "Modbus", "Siemens S7", "BACnet"),
}
JAVA_IMAGES = (
    "aas-environment", "aas-repository", "submodel-repository", "conceptdescription-repository", "aas-discovery", "aasxfileserver",
    "digitaltwinregistry", "submodel-service", *(f"{r}-registry-{v}" for r in ("aas", "submodel") for v in ("log-mem", "log-mongodb", "kafka-mem", "kafka-mongodb")),
)
# key: industry, name, what they do with BaSyx
USERS = {
    "bmw": ("Automotive", "BMW Group", "Finds Digital Twins in Catena-X with a registry built on BaSyx."),
    "harting": ("Connectors", "HARTING", "Creates, provides and displays the Digital Twins of its products."),
    "festo": ("Automation", "Festo", "Shares Digital Twins of its components in a BaSyx repository."),
    "wago": ("Electrical connections", "WAGO", "Shows the Digital Twins of its products in the BaSyx web UI."),
    "sick": ("Sensors", "SICK", "Controls its internal logistics with BaSyx in several factories."),
    "zf": ("Automotive", "ZF", "Cut commissioning on a prototype line from about 14 days to 10 minutes."),
}
# key: name, name on narrow screens, technology
MAINTAINED = {
    "helm": ("BaSyx Helm charts", "Helm charts", "Helm"),
    "codegen": ("AAS Core code generator", "Code generator", "Python"),
    "meta": ("AAS Core metamodel", "Metamodel", "Python"),
    "core-ts": ("AAS Core for TypeScript", "AAS Core", "TypeScript"),
    "aasx-go": ("AASX for Go", "AASX files", "Go"),
    "aasx-ts": ("AASX for TypeScript", "AASX files", "TypeScript"),
}
# Logo paths from Simple Icons 16.41.0 (CC0), LinkedIn from 13.21.0, email drawn by hand. C# uses the .NET logo, Java the OpenJDK logo.
# star, fork and download are GitHub Octicons (MIT, Copyright GitHub Inc.).
with open("icons.json", encoding="utf-8") as icons:
    ICONS = json.load(icons)

# key: repository, name, description lines, Docker images (None: npm downloads), main technology
REPOS = {
    "studio": ("basyx-studio", "BaSyx Studio", ("Browse, edit and extend Digital Twins,", "in the browser or on the desktop."), lambda n: n == "basyx-studio", "Nuxt"),
    "datalink": ("basyx-datalink", "BaSyx DataLink", ("Connects real devices to their twins", "over industrial protocols."), lambda n: n == "datalink", "Go"),
    "go": ("basyx-go-components", "BaSyx Go Components", ("The standardized AAS servers,", "written in Go."), lambda n: n.endswith("-go"), "Go"),
    "webui": ("basyx-aas-web-ui", "BaSyx AAS Web UI", ("The web app for viewing and managing", "Digital Twins."), lambda n: n == "aas-gui", "Vue"),
    "ts-sdk": ("basyx-typescript-sdk", "BaSyx TypeScript SDK", ("Build your own AAS applications", "in TypeScript."), None, "TypeScript"),
    "java": ("basyx-java-server-sdk", "BaSyx Java Server SDK", ("AAS servers and building blocks", "for Java."), lambda n: n in JAVA_IMAGES, "Java"),
}

# No background colour: the cards stay transparent, so they fit every GitHub theme.
THEMES = {
    "light": dict(line="#d0d7de", ink="#1f2328", dim="#59636e", accent="#257de0", live="#008a17", aas="aas-light"),
    "dark": dict(line="#3d444d", ink="#f0f6fc", dim="#9198a1", accent="#338ced", live="#0aac23", aas="aas-dark"),
}


def get(url, body=None):
    headers = {"User-Agent": "github-profile-readme"}
    if body:
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    request = urllib.request.Request(url, json.dumps(body).encode() if body else None, headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch():
    years = range(FIRST_YEAR, datetime.now(timezone.utc).year + 1)
    merged = f"author:{USER} type:pr is:merged is:public"
    searches = {"merged": merged, "reviewed": f"reviewed-by:{USER} -author:{USER} type:pr is:public"}
    searches |= {f"y{y}": f"{merged} merged:{y}-01-01..{y}-12-31" for y in years}
    searches |= {
        "spec_reviewed": f"reviewed-by:{USER} -author:{USER} type:pr is:public repo:admin-shell-io/aas-specs-api",
        "spec_open": f"author:{USER} type:pr is:open is:public repo:admin-shell-io/aas-specs-api",
    }
    searches |= {f"p{i}": f"{merged} org:{org}" for i, org in enumerate((*ORGS, "admin-shell-io"))}
    query = " ".join(f'{k}: search(query: "{q}", type: ISSUE) {{ issueCount }}' for k, q in searches.items())
    # shortcut: first 100 repositories per organization, paginate when one grows past that
    query += " ".join(
        f' o{i}: organization(login: "{org}") {{ repositories(first: 100, privacy: PUBLIC) {{ totalCount nodes {{ stargazerCount }} }} }}'
        for i, org in enumerate(ORGS)
    )
    query += " ".join(
        f' r{i}: repository(owner: "eclipse-basyx", name: "{repo[0]}") {{ stargazerCount forkCount }}' for i, repo in enumerate(REPOS.values())
    )
    query += f' user(login: "{USER}") {{ contributionsCollection {{ contributionCalendar {{ totalContributions weeks {{ contributionDays {{ contributionCount }} }} }} }} }}'
    result = get("https://api.github.com/graphql", {"query": f"{{ {query} }}"})
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    data = result["data"]
    count = {k: data[k]["issueCount"] for k in searches}
    calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
    # shortcut: first 100 images, paginate when BaSyx publishes more
    images = {i["name"]: i["pull_count"] for i in get("https://hub.docker.com/v2/repositories/eclipsebasyx/?page_size=100")["results"]}
    npm = get("https://api.npmjs.org/downloads/point/last-year/basyx-typescript-sdk")["downloads"]
    works = get(f"https://api.openalex.org/works?filter=author.orcid:{ORCID}&per-page=1")
    stats = {
        "pulls": sum(images.values()),
        "npm": npm,
        "merged": count["merged"],
        "reviewed": count["reviewed"],
        "contributions": calendar["totalContributions"],
        "papers": works["meta"]["count"],
        "years": {str(y): count[f"y{y}"] for y in years},
        "projects": {"BaSyx": count["p0"], "AAS Core": count["p1"], "AAS specs": count["p2"]},
        # The current week is incomplete and would always look like a drop.
        "weeks": [sum(d["contributionCount"] for d in w["contributionDays"]) for w in calendar["weeks"]][:-1][-52:],
        "spec": [count["p2"], count["spec_reviewed"], count["spec_open"]],
        "cards": {
            key: [data[f"r{i}"]["stargazerCount"], data[f"r{i}"]["forkCount"], sum(n for name, n in images.items() if match(name)) if match else npm]
            for i, (key, (_, _, _, match, _)) in enumerate(REPOS.items())
        },
        "stars": [sum(r["stargazerCount"] for r in data[f"o{i}"]["repositories"]["nodes"]) for i in range(len(ORGS))],
        "repos": [data[f"o{i}"]["repositories"]["totalCount"] for i in range(len(ORGS))],
    }
    stats["projects"]["Other"] = stats["merged"] - sum(stats["projects"].values())
    # An empty answer from a source must not overwrite good graphics.
    if not all(stats[k] for k in ("pulls", "npm", "merged", "reviewed", "contributions", "papers")) or not any(stats["weeks"]) or not all(c[2] for c in stats["cards"].values()):
        raise RuntimeError(f"implausible stats: {stats}")
    return stats


def compact(n):
    if n >= 999_500:
        return f"{n / 1e6:.1f}M"
    return f"{n / 1e3:.0f}k" if n >= 10_000 else f"{n:,}"


def text(x, y, content, cls="", anchor="start"):
    return f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{content}</text>'


def tag(x, y, label):
    return f'<rect x="{x}" y="{y - 14}" width="40" height="20" rx="4" class="box"/>' + text(x + 20, y, label, "tag", "middle")


def panel(x, y, w, h):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" class="panel"/>'


def svg(w, height, title, body, t, left=0, right=0):
    """left and right add transparent space, so two cards of 50% width fill a row and still have a gap."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-left} 0 {w + left + right} {height}" width="{w + left + right}" height="{height}" role="img" aria-label="{title}">
<style>
text {{ font: {15 if w == WIDE else 14}px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {t['ink']} }}
.dim {{ fill: {t['dim']} }}
.small {{ font-size: 13px; fill: {t['dim']} }}
.logo {{ fill: {t['ink']} }}
.name {{ font-size: {34 if w == WIDE else 30}px; font-weight: 700 }}
.big {{ font-size: 28px; font-weight: 700 }}
.mid {{ font-size: 20px; font-weight: 700 }}
.user {{ font-size: 17px; font-weight: 700 }}
.b {{ font-weight: 700 }}
.number {{ font-weight: 700; fill: {t['ink']} }}
.mini {{ font-size: 11.5px; fill: {t['dim']} }}
.mini-name {{ font-size: 12.5px; font-weight: 700 }}
.tag {{ font-size: 12px; font-weight: 700; fill: {t['accent']} }}
.box {{ fill: none; stroke: {t['accent']} }}
.panel {{ fill: #818b98; fill-opacity: .12 }}
.rule {{ fill: none; stroke: {t['line']} }}
.bar {{ fill: {t['accent']} }}
.edge {{ fill: none; stroke: {t['accent']}; stroke-width: 2; stroke-linejoin: round }}
.wire {{ stroke-dasharray: 5 4; animation: flow 1.6s linear infinite }}
.live {{ fill: {t['live']}; animation: blink 2.4s ease-in-out infinite }}
@keyframes flow {{ to {{ stroke-dashoffset: -18 }} }}
@keyframes blink {{ 50% {{ opacity: .5 }} }}
@media (prefers-reduced-motion: reduce) {{ .wire, .live {{ animation: none }} }}
</style>
<rect x="1" y="1" width="{w - 2}" height="{height - 2}" rx="12" fill="none" stroke="{t['line']}"/>
{chr(10).join(body)}
</svg>
"""


def icon(x, y, name, size=16, cls="logo"):
    return f'<path class="{cls}" transform="translate({x} {y}) scale({size / 24:.3f})" d="{ICONS[name]}"/>'


def logo(x, y, w, h, name):
    """Official logo file, embedded unmodified."""
    with open(f"logos/{name}.svg", encoding="utf-8") as file:
        source = file.read()
    box = source.split('viewBox="')[1].split('"')[0]
    inner = source[source.index(">", source.index("<svg")) + 1:source.rindex("</svg>")]
    return f'<svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="{box}">{inner}</svg>'


def cube(x, y, cls=""):
    """Isometric cube centred on x, y."""
    return (
        f'<path class="edge {cls}" d="M{x} {y - 44}l38 22v44l-38 22l-38 -22v-44z"/>'
        f'<path class="edge {cls}" d="M{x - 38} {y - 22}l38 22l38 -22M{x} {y}v44"/>'
    )


def link(x, y):
    """Asset, data connection and twin, starting at x and centred on y."""
    return [
        f'<path class="bar" opacity=".18" d="M{x + 38} {y - 44}l38 22v44l-38 22l-38 -22v-44z"/>',
        cube(x + 38, y), cube(x + 228, y, "wire"),
        f'<path class="edge wire" d="M{x + 90} {y - 10}h86"/><path class="edge wire" d="M{x + 176} {y + 10}h-86"/>',
        text(x + 38, y + 68, "asset", "small", "middle"), text(x + 228, y + 68, "twin", "small", "middle"),
        f'<circle class="live" cx="{x + 108}" cy="{y - 36}" r="4"/>', text(x + 119, y - 31, "in sync", "small"),
    ]


def submodel(x, y, name, props, value_x=0):
    out = [tag(x, y, "SM"), text(x + 52, y, name, "b")]
    for i, (prop, value) in enumerate(props):
        row = y + 32 * (i + 1)
        out += [f'<path d="M{x + 20} {row - (37 if i else 26)}V{row - 5}H{x + 30}" class="rule"/>', tag(x + 30, row, "Prop"), text(x + 80, row, prop)]
        if value:
            out.append(text(value_x, row, value, "small", "end"))
    return out


def twin(t, w):
    m = 28 if w == WIDE else 20
    out = [
        logo(m, 24, 45, 30, t["aas"]), text(m + 57, 46, "github.com/aaronzi", "dim"), text(m, 98, "Aaron Zielstorff", "name"),
        text(m, 128, "I build Digital Twins for industry.", "dim"), text(m, 152, "This one is mine.", "dim"),
    ]
    jobs = [("Scientist", "Fraunhofer IESE"), ("SoftwareDeveloper", "mobile only"), ("StandardsContributor", "IDTA")]
    leads = [("EclipseBaSyx", ""), ("EclipseAASCoreWorks", "")]
    if w == WIDE:
        out += link(522, 96) + [f'<path d="M1 186H{w - 1}" class="rule"/>']
        out += submodel(m, 220, "Nameplate", jobs, 416) + submodel(484, 220, "ProjectLead", leads)
        y = 362
    else:
        out += link(67, 226) + [f'<path d="M1 316H{w - 1}" class="rule"/>']
        out += submodel(m, 350, "Nameplate", jobs, w - m) + submodel(m, 486, "ProjectLead", leads)
        y = 590
    out += [tag(m, y, "SM"), text(m + 52, y, "TechnicalData", "b")]
    for group, skills in SKILLS.items():
        y += 36
        left = x = m + 112 if w == WIDE else m
        out.append(text(m, y, group, "small"))
        if w == NARROW:
            y += 28
        for skill in skills:
            has_icon = skill in ICONS
            width = round(len(skill) * 7.8) + (42 if has_icon else 20)
            if x + width > w - m:
                x, y = left, y + 34
            out.append(f'<rect x="{x}" y="{y - 19}" width="{width}" height="28" rx="6" class="panel"/>')
            if has_icon:
                out.append(icon(x + 9, y - 13, skill))
            out.append(text(x + (32 if has_icon else 10), y, skill, "small"))
            x += width + 8
    title = ("Aaron Zielstorff as an Asset Administration Shell. Scientist at Fraunhofer IESE, software developer at mobile only, IDTA standards contributor, "
             "project lead of Eclipse BaSyx and Eclipse AAS Core Works. Works with " + ", ".join(k for group in SKILLS.values() for k in group) + ".")
    return svg(w, y + 30, title, out, t)


def card(t, kicker, name, lines, metrics=(), w=CARD, mark="", left=0, right=0):
    dot = f'<circle class="{"live" if mark else "bar"}" cx="24" cy="27" r="4"/>'
    out = [dot, text(36, 32, kicker, "small"), text(20, 64, name, "mid"), mark]
    out += [text(20, 90 + 20 * i, line, "dim") for i, line in enumerate(lines)]
    y = 90 + 20 * len(lines)
    for i, (value, label) in enumerate(metrics):
        x = 20 + i * (130 if w != WIDE else 200)
        out += [text(x, y + 22, value, "mid"), text(x, y + 42, label, "small")]
    title = f"{name}. {kicker}. {' '.join(lines)} " + ", ".join(f"{v} {l}" for v, l in metrics)
    return svg(w, y + (60 if metrics else 4), title, out, t, left, right)


# Names too long for a COMPACT card
SHORT = {"Connecting brownfield machines": "Brownfield machines"}


def compact_card(t, w, kicker, name, lines, metrics=(), mark="", left=0, right=0):
    """Card for half of a narrow (COMPACT) or middle (MEDIUM) README column."""
    wrapped, reserved = textwrap.wrap(" ".join(lines), (w - 24) // 7), 4 if w == COMPACT else 3
    assert len(wrapped) <= reserved, name
    dot = f'<circle class="{"live" if mark else "bar"}" cx="16" cy="20" r="3.5"/>'
    out = [dot, text(25, 24, kicker, "mini"), text(12, 50, SHORT.get(name, name) if w == COMPACT else name, "mini-name"), mark]
    out += [text(12, 70 + 16 * i, line, "mini") for i, line in enumerate(wrapped)]
    y = 70 + 16 * reserved
    for i, (value, label) in enumerate(metrics):
        if w == COMPACT:
            out += [text(12, y + 8 + 18 * i, label, "mini"), text(w - 12, y + 8 + 18 * i, value, "mini-name", "end")]
        else:
            out += [text(12 + 92 * i, y + 10, value, "mini-name"), text(12 + 92 * i, y + 26, label, "mini")]
    title = f"{name}. {kicker}. {' '.join(lines)} " + ", ".join(f"{v} {l}" for v, l in metrics)
    return svg(w, y + ((56 if w == COMPACT else 38) if metrics else -4), title, out, t, left, right)


def repo_card(t, w, tech, name, lines, stars, forks, downloads, source, left, right):
    """Like GitHub's own repository cards: language, stars, forks and downloads share one line."""
    big = w == CARD
    x, size, cls, char = (20, 16, "small", 7.83) if big else (12, 13, "mini", 6.93)
    if big:
        out = [text(x, 38, name, "mid"), logo(362, 16, 36, 36, "basyx")]
        out += [text(x, 64 + 20 * i, line, "dim") for i, line in enumerate(lines)]
        y = 114
    else:
        wrapped, reserved = textwrap.wrap(" ".join(lines), (w - 24) // 7), 4 if w == COMPACT else 2
        assert len(wrapped) <= reserved, name
        # The longest names need the whole width of a COMPACT card.
        out = [text(x, 26, name, "mini-name"), logo(w - 34, 8, 22, 22, "basyx") if w == MEDIUM else ""]
        out += [text(x, 46 + 16 * i, line, "mini") for i, line in enumerate(wrapped)]
        y = 52 + 16 * reserved
    # shortcut: on COMPACT cards this line runs over at about 1,000 stars, drop the language icon there when a project gets close.
    unit = f" {source}" if big else ""
    for name_, number, word in ((tech, "", "" if w == COMPACT else tech), ("star", f"{stars:,}", ""), ("fork", f"{forks:,}", ""), ("download", compact(downloads), unit)):
        out += [icon(round(x, 1), y - size + 3, name_, size, "bar" if number else "dim"), text(round(x + size + 5, 1), y, f'<tspan class="number">{number}</tspan>{word}' if number else word, cls)]
        x += size + (5 + len(number + word) * char if number or word else 0) + (18 if big else 11)
    title = f"{name}. {tech}. {' '.join(lines)} {stars} stars, {forks} forks, {compact(downloads)} {source}"
    return svg(w, y + 18, title, out, t, left, right)


def user_card(t, w, kicker, name, story, left, right):
    """Three per row."""
    big, narrow = w == THIRD, w == COMPACT_THIRD
    x, step, cls, char = (16, 19, "small", 8) if big else (9 if narrow else 12, 16, "mini", 7)
    wrapped, reserved = textwrap.wrap(story, (w - 2 * x + 4) // char), 6 if narrow else 3
    assert len(wrapped) <= reserved, (name, w, wrapped)
    # The industry does not fit on the narrowest cards.
    out = [] if narrow else [f'<circle class="bar" cx="{x + 4}" cy="{24 if big else 19}" r="3.5"/>', text(x + 14, 28 if big else 23, kicker, cls)]
    y = 24 if narrow else 56 if big else 45
    out.append(text(x, y, name, "user" if big else "mini-name"))
    out += [text(x, y + step + 3 + step * i, line, cls) for i, line in enumerate(wrapped)]
    return svg(w, y + step * reserved + 16, f"{name}. {kicker}. {story}", out, t, left, right)


def mini_card(t, w, name, tech, left, right):
    """One line, three per row."""
    big = w > MEDIUM_THIRD
    x, size = (14, 16) if big else (8, 12)
    out = [icon(x, 18 - size / 2, tech, size), text(x + size + (8 if big else 5), 22, name, "small" if big else "mini")]
    return svg(w, 36, name, out, t, left, right)


def link_card(t, w, name, detail, left=0, right=0):
    big = w == CARD
    size, x = (28, 64) if big else (22, 44)
    out = [
        icon(20 if big else 12, 32 - size / 2, name, size, "bar"), text(x, 29, name, "b" if big else "mini-name"), text(x, 47, detail, "small" if big else "mini"),
    ]
    return svg(w, 64, f"{name}: {detail}", out, t, left, right)


def cards(s, t):
    lead = "Project lead, committer"
    languages = "".join(icon(278 + 21 * i, 19, name) for i, name in enumerate(("C#", "C++", "Go", "Java", "Python", "TypeScript")))

    def idta(w):
        # The IDTA blue is too dark for the dark theme and may not be recoloured, so the logo sits on white.
        return f'<rect x="{w - 116}" y="16" width="96" height="36" rx="6" fill="#ffffff"/>' + logo(w - 108, 23.5, 80, 21, "idta")

    result = {}

    def add(key, kicker, name, lines, metrics=(), mark="", small_mark=()):
        """Cards are added in reading order: left, right, left, right."""
        is_left = len(result) % 6 == 0
        result[key] = card(t, kicker, name, lines, metrics, mark=mark, left=0 if is_left else 4, right=4 if is_left else 0)
        for size, w in (("medium", MEDIUM), ("compact", COMPACT)):
            result[f"{key}-{size}"] = compact_card(
                t, w, kicker.split(",")[0] if mark else kicker, name, lines, metrics, logo(w - 12 - small_mark[1], 10, *small_mark[1:], small_mark[0]) if small_mark else "",
                0 if is_left else 3, 3 if is_left else 0,
            )

    add("basyx", lead, "Eclipse BaSyx", ("Servers, SDKs and user interfaces for", "running Digital Twins based on the AAS."),
        [(s["stars"][0], "stars"), (s["repos"][0], "repositories"), (compact(s["pulls"]), "Docker pulls")], logo(350, 18, 48, 48, "basyx"), ("basyx", 24, 24))
    add("aascw", lead, "Eclipse AAS Core Works", ("Formalizes the AAS metamodel and", "generates matching SDKs from it."),
        [(s["stars"][1], "stars"), (s["repos"][1], "repositories"), (6, "SDK languages")], languages)
    for key, (_, name, lines, images, tech) in REPOS.items():
        is_left = len(result) % 6 == 0
        for size, w, gap in (("", CARD, 4), ("-medium", MEDIUM, 3), ("-compact", COMPACT, 3)):
            result[f"{key}{size}"] = repo_card(t, w, tech, name, lines, *s["cards"][key], "Docker pulls" if images else "npm/yr", 0 if is_left else gap, gap if is_left else 0)
    add("legacy", "ETFA 2023, first author", "Connecting brownfield machines", ("How data from existing equipment gets", "into a Digital Twin, using OPC UA."))
    add("testing", "ICPS 2025, co-author", "Testing the twin", ("A tool that checks automatically if a", "twin follows the standard."))
    add("semantics", "ETFA 2026, co-author", "Giving data a meaning", ("The Semantic Hub: permanent, open", "identifiers for industrial terms."))
    add("bridges", "ICPS 2025, co-author", "Beyond the factory", ("Digital Twins that help monitor", "ageing bridges."))
    spec = list(zip(s["spec"], ("merged PRs", "PRs reviewed", "open PRs")))
    for name, detail in (("Email", "Get in touch"), ("LinkedIn", "Professional profile"), ("ORCID", "List of publications"), ("ResearchGate", "Research profile")):
        is_left = len(result) % 6 == 0
        for size, w, gap in (("", CARD, 4), ("-medium", MEDIUM, 3), ("-compact", COMPACT, 3)):
            result[f"{name.lower()}{size}"] = link_card(t, w, name, detail, 0 if is_left else gap, gap if is_left else 0)
    for i, (key, story) in enumerate(USERS.items()):
        for size, w, gap in (("", THIRD, 5), ("-medium", MEDIUM_THIRD, 4), ("-compact", COMPACT_THIRD, 4)):
            left = gap * (i % 3) / 2
            result[f"{key}{size}"] = user_card(t, w, *story, left, gap - left)
    for i, (key, (name, short, tech)) in enumerate(MAINTAINED.items()):
        for size, w, gap in (("", THIRD, 5), ("-medium", MEDIUM_THIRD, 4), ("-compact", COMPACT_THIRD, 4)):
            left = gap * (i % 3) / 2
            result[f"{key}{size}"] = mini_card(t, w, short if w == COMPACT_THIRD else name, tech, left, gap - left)
    result["spec-wide"] = card(t, "Contributor, IDTA", "AAS API specification", ("The interface that AAS servers and clients from every vendor share.",), spec, WIDE, idta(WIDE))
    result["spec-narrow"] = card(t, "Contributor, IDTA", "AAS API specification", ("The interface that AAS servers and", "clients from every vendor share."), spec, NARROW, idta(NARROW))
    return result


def bars(x, y, w, label_w, heading, rows, last_note=""):
    out = [text(x, y, heading, "b")]
    peak = max(rows.values())
    for i, (label, count) in enumerate(rows.items()):
        top = y + 18 + i * 28
        width = max(6, round(count / peak * (w - label_w - 100)))
        out += [
            text(x, top + 14, label, "dim"),
            f'<path d="M{x + label_w} {top}h{width - 4}q4 0 4 4v10q0 4 -4 4h-{width - 4}z" class="bar"/>',
            text(x + label_w + width + 10, top + 14, f"{count:,}" + (last_note if i == len(rows) - 1 else "")),
        ]
    return out


def trend(x, y, w, weeks):
    """Weekly contributions as a line. The highest week is the only labelled point."""
    top, height, peak = y + 36, 56, max(weeks)
    points = [(round(x + i * w / (len(weeks) - 1), 1), round(top + height - v / peak * height, 1)) for i, v in enumerate(weeks)]
    line = "L".join(f"{px} {py}" for px, py in points)
    px, py = points[weeks.index(peak)]
    # Keep the label inside the card on either side.
    anchor, dx = ("end", -10) if px > x + w / 2 else ("start", 10)
    base = top + height
    return [
        text(x, y, "Contributions per week", "b"),
        f'<path class="bar" opacity=".15" d="M{x} {base}L{line}L{x + w} {base}z"/><path d="M{x} {base}h{w}" class="rule"/><path class="edge" d="M{line}"/>',
        f'<circle cx="{px}" cy="{py}" r="4" class="bar"/>', text(px + dx, py + 5, f"peak {peak:,}", "", anchor),
        text(x, base + 20, "a year ago", "small"), text(x + w, base + 20, "last week", "small", "end"),
    ]


def operational(s, t, w):
    m = 28 if w == WIDE else 20
    columns = 6 if w == WIDE else 3
    step = (w - 2 * m + 8) // columns
    out = [
        tag(m, 42, "SM"), text(m + 52, 42, "OperationalData", "b"),
        f'<circle class="live" cx="{w - m - 114}" cy="37" r="4"/>', text(w - m, 42, "updated daily", "small", "end"),
    ]
    tiles = [
        (compact(s["pulls"]), "Docker pulls", "of BaSyx"), (compact(s["npm"]), "npm downloads", "past year"), (compact(s["merged"]), "merged PRs", "in total"),
        (compact(s["reviewed"]), "reviewed PRs", "in total"), (compact(s["contributions"]), "contributions", "past year"), (compact(s["papers"]), "papers", "published"),
    ]
    for i, (value, label, period) in enumerate(tiles):
        x, y = m + i % columns * step, 64 + i // columns * 92
        out += [panel(x, y, step - 8, 84), text(x + 12, y + 36, value, "big"), text(x + 12, y + 56, label, "mini"), text(x + 12, y + 72, period, "mini")]
    y = 64 + len(tiles) // columns * 92 + 32
    years, by_project = ("Merged PRs per year", s["years"], " so far"), ("Merged PRs by project", s["projects"])
    if w == WIDE:
        out += bars(m, y, 380, 56, *years) + bars(m + 404, y, 380, 96, *by_project)
        y += 18 + max(len(s["years"]), len(s["projects"])) * 28 + 32
    else:
        out += bars(m, y, w - 2 * m, 50, *years)
        y += 18 + len(s["years"]) * 28 + 32
        out += bars(m, y, w - 2 * m, 90, *by_project)
        y += 18 + len(s["projects"]) * 28 + 32
    out += trend(m, y, w - 2 * m, s["weeks"])
    title = ("; ".join(f"{v} {l} {p}" for v, l, p in tiles) + ". Merged pull requests per year: " + ", ".join(f"{k}: {v}" for k, v in s["years"].items())
             + ". By project: " + ", ".join(f"{k}: {v}" for k, v in s["projects"].items()) + f". Busiest week: {max(s['weeks'])} contributions.")
    return svg(w, y + 134, title, out, t)


if __name__ == "__main__":
    assert [compact(n) for n in (55, 1057, 45_839, 999_500, 5_489_949)] == ["55", "1,057", "46k", "1.0M", "5.5M"]
    stats = fetch()
    os.makedirs("assets", exist_ok=True)
    for theme, colors in THEMES.items():
        for size, w in (("wide", WIDE), ("narrow", NARROW)):
            for name, content in (("twin", twin(colors, w)), ("operational-data", operational(stats, colors, w))):
                with open(f"assets/{name}-{size}-{theme}.svg", "w", encoding="utf-8") as file:
                    file.write(content)
        for name, content in cards(stats, colors).items():
            with open(f"assets/card-{name}-{theme}.svg", "w", encoding="utf-8") as file:
                file.write(content)
    print(stats)
