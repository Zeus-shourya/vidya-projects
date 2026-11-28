"""
Vidya Projects Pvt. Ltd. - static site builder (src/ -> docs/).

    py tools/build.py            build docs/ and run the audit
    py tools/build.py --images   also (re)render favicon PNGs + per-page share images (needs Chrome)

Content
    src/site.json       company facts (phone, address, rating, domain, cost-estimator rates)
    src/projects.json   the project showcase - one object per project, see its "_help"
    src/pages/*.html    one file per page, starting with JSON front matter:
                        <!--page { "path": "about/", "title": "...", "description": "...", ... } -->
    src/partials/*.html shared blocks, included with {{part:name}}

Body placeholders
    {{root}}  relative prefix to the site root        {{icon:name}}  icon from partials/icons.html
    {{wa}}    WhatsApp link (page waText or default)  {{wamsg:text}} WhatsApp link with a custom message
    {{tel}}   tel: number    {{phone}}  display number {{faq}} {{cta}} {{crumbs}} {{related}} {{rating}}
    {{services-cards}} {{projects-featured}} {{projects-grid}} {{project-filters}} {{areas-chips}}
    {{lead-form}} {{cost-config}} {{address}} {{address-lines}} {{cin}} {{founded}} {{gmaps}} {{mapembed}}

Change the domain in src/site.json (customDomain) and rebuild: canonicals, OG, sitemap, JSON-LD and CNAME follow.
"""
import hashlib
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = ROOT / "docs"
TOOLS = ROOT / "tools"

site = json.loads((SRC / "site.json").read_text(encoding="utf-8"))
BASE = ("https://" + site["customDomain"].strip("/") + "/") if site.get("customDomain") else site["baseUrl"].rstrip("/") + "/"
PHONE = site["phone"]
PH_PLACEHOLDER = bool(PHONE.get("placeholder"))

PARTS = {p.stem: p.read_text(encoding="utf-8") for p in (SRC / "partials").glob("*.html")}

DATA = json.loads((SRC / "projects.json").read_text(encoding="utf-8"))
CATS = dict(DATA["categories"])
STAGES = DATA["stages"]
PROJECTS = [p for p in DATA["projects"] if not (p.get("sample") and site.get("hideSampleProjects"))]
REAL_PROJECTS = [p for p in PROJECTS if not p.get("sample")]
STATUS_LABEL = {"completed": "Completed", "ongoing": "Ongoing", "upcoming": "Upcoming"}

SERVICES = [
    # path, name, menu blurb, icon, schema serviceType, card copy
    ("house-construction-sonipat/", "House Construction", "Kothis, homes and builder floors", "home", "Residential construction",
     "Independent kothis, family homes and builder floors, built from foundation to finishing with clear, stage-wise billing."),
    ("commercial-construction-sonipat/", "Commercial Construction", "Shops, SCOs, offices and showrooms", "building", "Commercial construction",
     "Shop-cum-offices, showrooms, schools, clinics and office buildings planned around footfall, parking and fire safety."),
    ("industrial-construction-sonipat/", "Factory & Warehouse", "Sheds, factories and warehouses", "factory", "Industrial construction",
     "Factory sheds, PEB structures, warehouses and industrial flooring for units in Kundli, Rai, Barhi and Kharkhoda."),
    ("civil-contractor-sonipat/", "Civil & Infrastructure", "Roads, earthwork and site development", "road", "Civil engineering and infrastructure works",
     "Earthwork, internal roads, drains, boundary walls and site development, with our own machines and tippers."),
    ("turnkey-construction-sonipat/", "Turnkey Construction", "Design to keys, one contract", "key", "Turnkey construction",
     "One contract from drawings and approvals to handover: one point of contact, one price, one team responsible."),
]
SVC_BY_PATH = {s[0]: s for s in SERVICES}


def esc(s):
    return html.escape(str(s), quote=True)


def icon(name, cls="ic"):
    c = f' class="{cls}"' if cls else ""
    return f'<svg{c} aria-hidden="true"><use href="#i-{name}"/></svg>'


def wa_link(text=None):
    return "https://wa.me/" + PHONE["wa"] + "?text=" + urllib.parse.quote(text or site["waText"])


def rel_prefix(path):
    return "../" * path.count("/")


def og_slug(path):
    if path in ("", "404.html"):
        return "home"
    if path.startswith("projects/") and path != "projects/":
        return "projects"
    return path.strip("/").replace("/", "-")


def money(n):
    return f"{n:,}"


# ---------------------------------------------------------------------------
# blocks generated from data

def services_menu(root):
    return "\n".join(
        f'<a href="{root}{p}"{{{{cur:{p}}}}}><span class="ic-tile">{icon(ic)}</span><span><b>{esc(n)}</b><small>{esc(b)}</small></span></a>'
        for p, n, b, ic, *_ in SERVICES
    )


def services_foot(root):
    return "".join(f'<li><a href="{root}{p}">{esc(n)}</a></li>' for p, n, *_ in SERVICES)


def services_cards(root):
    cards = []
    for i, (path, name, blurb, ic, _, copy) in enumerate(SERVICES):
        cards.append(
            f'<a class="svc-card rv" style="--d:{i % 3 * 0.07:.2f}s" href="{root}{path}">'
            f'<span class="ic-tile ic-tile--lg">{icon(ic)}</span>'
            f'<h3>{esc(name)}</h3><p>{esc(copy)}</p>'
            f'<span class="link-arrow">Learn more {icon("arrow")}</span></a>'
        )
    cards.append(
        f'<a class="svc-card svc-card--cta rv" style="--d:.14s" href="{root}construction-cost-sonipat/">'
        f'<span class="ic-tile ic-tile--lg">{icon("calc")}</span>'
        f'<h3>What will it cost?</h3><p>Try our construction cost estimator for Sonipat and send the result to us on WhatsApp for an exact quote.</p>'
        f'<span class="link-arrow">Open the estimator {icon("arrow")}</span></a>'
    )
    return "\n".join(cards)


def related(root, current):
    out = []
    for path, name, blurb, ic, *_ in SERVICES:
        if path == current:
            continue
        out.append(f'<a class="rel-card rv" href="{root}{path}"><span class="ic-tile">{icon(ic)}</span><span><b>{esc(name)}</b><small>{esc(blurb)}</small></span>{icon("arrow", "ic rel-arrow")}</a>')
    return (
        '<section class="section section--tight" aria-labelledby="rel-title"><div class="wrap">'
        '<div class="section-head section-head--left"><p class="eyebrow">More from Vidya Projects</p>'
        '<h2 id="rel-title">Other construction services in Sonipat</h2></div>'
        f'<div class="rel-grid">{"".join(out)}</div></div></section>'
    )


def rating_badge(cls=""):
    g = site["google"]
    stars = "".join(icon("star", "ic star") for _ in range(5))
    return (f'<a class="gbadge {cls}" href="{esc(g["reviewUrl"])}" target="_blank" rel="noopener">'
            f'<span class="gbadge-g" aria-hidden="true">G</span><span class="gbadge-txt"><span class="stars">{stars}</span>'
            f'<span><b>{esc(g["rating"])}</b> on Google &middot; {g["reviews"]} reviews</span></span></a>')


def project_cover(root, p, i, eager=False, cls="pc-cover"):
    if p.get("photos"):
        src = f'{root}assets/img/projects/{p["slug"]}/{p["photos"][0]}'
        load = 'fetchpriority="high"' if eager else 'loading="lazy"'
        return (f'<div class="{cls}"><img src="{src}" alt="{esc(p["title"])}, {esc(p["location"])} - {esc(CATS[p["category"]].lower())} project by Vidya Projects" '
                f'width="800" height="600" {load} decoding="async"></div>')
    return (f'<div class="{cls} art art--{p["category"]} hue-{i % 4}">'
            f'<img src="{root}assets/img/art/{p["category"]}.svg" alt="" width="400" height="300" decoding="async"{"" if eager else " loading=\"lazy\""}></div>')


def status_badge(p):
    s = p["status"]
    return f'<span class="badge badge--{s}">{icon("dot", "ic dot")}{STATUS_LABEL[s]}</span>'


def project_card(root, p, i):
    sample = '<span class="ribbon">Sample</span>' if p.get("sample") else ""
    meta = " &middot; ".join(esc(x) for x in (p.get("year"), p.get("area")) if x)
    return (
        f'<a class="pcard rv" style="--d:{i % 3 * 0.07:.2f}s" href="{root}projects/{p["slug"]}/" data-cat="{p["category"]}" data-status="{p["status"]}">'
        f'{project_cover(root, p, i)}{sample}'
        f'<div class="pc-tags"><span class="badge badge--cat">{esc(CATS[p["category"]])}</span>{status_badge(p)}</div>'
        f'<div class="pc-body"><h3>{esc(p["title"])}</h3>'
        f'<p class="pc-loc">{icon("pin")}{esc(p["location"])}</p>'
        f'<p class="pc-sum">{esc(p["summary"])}</p>'
        f'<p class="pc-meta">{meta}</p></div></a>'
    )


def projects_featured(root):
    feat = [p for p in PROJECTS if p.get("featured")][:6] or PROJECTS[:6]
    if not feat:
        return '<p class="empty">New projects are being added. Ask us on WhatsApp for photos of recent work.</p>'
    return "\n".join(project_card(root, p, i) for i, p in enumerate(feat))


def projects_by_cat(root, cats):
    items = [p for p in PROJECTS if p["category"] in cats][:3]
    if not items:
        return ('<p class="empty">Project photos for this category are being added. '
                f'<a href="{root}projects/">See all projects</a> or ask us on WhatsApp for recent work.</p>')
    return "\n".join(project_card(root, p, i) for i, p in enumerate(items))


def rate_text(pkg):
    lo, hi = site["costRates"][pkg]
    return f"₹{money(lo)}–{money(hi)}"


def example_total(sqft=4050):
    lo, hi = site["costRates"]["standard"]
    return f"₹{sqft * lo / 1e5:.0f} lakh – ₹{sqft * hi / 1e5:.0f} lakh"


def example_range(sqft_lo, sqft_hi):
    lo, hi = site["costRates"]["standard"]
    return f"₹{sqft_lo * lo / 1e5:.0f} to ₹{sqft_hi * hi / 1e5:.0f} lakh"


def projects_grid(root):
    if not PROJECTS:
        return '<p class="empty">New projects are being added. Ask us on WhatsApp for photos of recent work.</p>'
    return "\n".join(project_card(root, p, i) for i, p in enumerate(PROJECTS))


def project_filters():
    used = [c for c in CATS if any(p["category"] == c for p in PROJECTS)]
    btn = lambda key, label, n, group: (f'<button type="button" class="chip" data-{group}="{key}" aria-pressed="{"true" if key == "all" else "false"}">'
                                        f'{esc(label)} <span>{n}</span></button>')
    cats = btn("all", "All projects", len(PROJECTS), "cat") + "".join(btn(c, CATS[c], sum(p["category"] == c for p in PROJECTS), "cat") for c in used)
    sts = [s for s in STATUS_LABEL if any(p["status"] == s for p in PROJECTS)]
    status = btn("all", "Any status", len(PROJECTS), "status") + "".join(btn(s, STATUS_LABEL[s], sum(p["status"] == s for p in PROJECTS), "status") for s in sts)
    return (f'<div class="filters" role="group" aria-label="Filter by type">{cats}</div>'
            f'<div class="filters filters--status" role="group" aria-label="Filter by status">{status}</div>')


def areas_chips():
    return ("".join(f'<li>{icon("pin")}{esc(a)}</li>' for a, _ in site["areas"])
            + f'<li class="is-india">{icon("spark")}Anywhere in India</li>')


def areas_cards():
    return "".join(
        f'<article class="area-card rv" style="--d:{i % 4 * 0.06:.2f}s"><span class="ic-tile">{icon("pin")}</span>'
        f'<h3>Construction in {esc(a)}</h3><p>{esc(d)}</p></article>'
        for i, (a, d) in enumerate(site["areas"])
    ) + (f'<article class="area-card area-card--india rv"><span class="ic-tile">{icon("spark")}</span>'
         '<h3>Anywhere in India</h3><p>Homes, commercial buildings, factories and infrastructure in other cities and states. '
         'Send your location and drawings for a quote.</p></article>')


def address_inline():
    a = site["address"]
    return f'{a["street"]}, {a["locality"]}, {a["region"]} {a["postal"]}'


def address_lines():
    a = site["address"]
    return f'{esc(a["street"])},<br>{esc(a["locality"])}, {esc(a["region"])} {esc(a["postal"])}'


def map_embed():
    q = urllib.parse.quote(site["address"]["mapQuery"])
    return (f'<iframe class="map" title="Map: {esc(site["address"]["mapQuery"])}" loading="lazy" referrerpolicy="no-referrer-when-downgrade" '
            f'src="https://maps.google.com/maps?q={q}&amp;z=14&amp;output=embed"></iframe>')


def cost_config():
    cfg = dict(site["costRates"])
    cfg["wa"] = PHONE["wa"]
    return f'<script type="application/json" id="cost-config">{json.dumps(cfg)}</script>'


def faq_block(fm):
    items = fm.get("faq") or []
    if not items:
        return ""
    title = fm.get("faqTitle", "Questions people ask before they build")
    rows = []
    for q, a in items:
        paras = "".join(f"<p>{p}</p>" for p in a.split("\n\n"))
        rows.append(f'<details class="rv"><summary>{q}<span class="pm" aria-hidden="true"></span></summary><div class="ans">{paras}</div></details>')
    return (
        '<section class="section" id="faq" aria-labelledby="faq-title"><div class="wrap wrap--narrow">'
        '<div class="section-head"><p class="eyebrow">FAQ</p>'
        f'<h2 id="faq-title">{title}</h2></div>'
        f'<div class="faq">{"".join(rows)}</div></div></section>'
    )


def crumbs(root, fm):
    if not fm["path"] or fm["path"] == "404.html":
        return ""
    trail = [f'<a href="{root}">Home</a>']
    for name, p in fm.get("parents", []):
        trail.append(f'<a href="{root}{p}">{esc(name)}</a>')
    trail.append(f'<span aria-current="page">{esc(fm["crumb"])}</span>')
    return '<nav class="crumbs" aria-label="Breadcrumb">' + icon("chev-r").join(trail) + "</nav>"


# ---------------------------------------------------------------------------
# project detail pages (generated from projects.json)

def project_page(p, i):
    path = f'projects/{p["slug"]}/'
    cat = CATS[p["category"]]
    title = f'{p["title"]} in {p["location"]} | Vidya Projects'
    if len(title) > 60:
        title = f'{p["title"]}, {p["location"]} | Vidya Projects'
    if len(title) > 60:
        title = f'{p["title"]} | Vidya Projects'
    desc = f'{cat} project by Vidya Projects in {p["location"]}: {p["summary"]}'
    if len(desc) > 158:
        desc = desc[:155].rsplit(" ", 1)[0] + "..."
    fm = {
        "path": path, "kind": "project", "title": title, "description": desc, "crumb": p["title"],
        "parents": [("Projects", "projects/")], "noindex": bool(p.get("sample")), "project": p,
        "waText": f'Hi Vidya Projects! I saw the "{p["title"]}" project on your website. I am planning a similar {cat.lower()} project in Sonipat.',
        "h1": p["title"],
    }
    facts = [("Type", cat), ("Location", p["location"]), ("Status", STATUS_LABEL[p["status"]]),
             ("Year", p.get("year")), ("Size", p.get("area")), ("Floors", p.get("floors")), ("Client", p.get("client"))]
    facts_html = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in facts if v)
    scope = "".join(f"<li>{icon('check')}<span>{esc(s)}</span></li>" for s in p.get("scope", []))
    hl = "".join(f"<li>{icon('spark')}<span>{esc(s)}</span></li>" for s in p.get("highlights", []))
    paras = "".join(f"<p>{esc(x)}</p>" for x in p.get("description", "").split("\n\n") if x)
    stage_html = ""
    if p["status"] == "ongoing" and "stage" in p:
        st = int(p["stage"])
        steps = "".join(
            f'<li class="{"done" if k < st else "now" if k == st else ""}"><span class="st-dot">{icon("check") if k < st else k + 1}</span><span class="st-name">{esc(n)}</span></li>'
            for k, n in enumerate(STAGES))
        pct = round(st / (len(STAGES) - 1) * 100)
        stage_html = (f'<section class="stage-card rv" aria-labelledby="stage-title"><h2 id="stage-title">Construction progress</h2>'
                      f'<p class="muted">Current stage: <b>{esc(STAGES[st])}</b></p>'
                      f'<div class="stage-bar" role="progressbar" aria-valuenow="{pct}" aria-valuemin="0" aria-valuemax="100"><span style="width:{pct}%"></span></div>'
                      f'<ol class="stages">{steps}</ol></section>')
    gallery = ""
    if len(p.get("photos", [])) > 1:
        gallery = '<section class="gallery-sec"><h2>Photo gallery</h2><div class="gallery">' + "".join(
            f'<a href="{{{{root}}}}assets/img/projects/{p["slug"]}/{ph}" data-lightbox="{p["slug"]}">'
            f'<img src="{{{{root}}}}assets/img/projects/{p["slug"]}/{ph}" alt="{esc(p["title"])} - photo {k + 1}" loading="lazy" decoding="async" width="600" height="450"></a>'
            for k, ph in enumerate(p["photos"])) + "</div></section>"
    sample_note = ""
    if p.get("sample"):
        sample_note = ('<div class="sample-note" role="note">' + icon("info") +
                       '<p><b>Sample project.</b> This entry shows how a project appears on the website. '
                       'Replace it with a real Vidya Projects project in <code>src/projects.json</code>.</p></div>')
    similar = [q for q in PROJECTS if q is not p and q["category"] == p["category"]][:3]
    if len(similar) < 3:
        similar += [q for q in PROJECTS if q is not p and q not in similar][: 3 - len(similar)]
    similar_html = "".join(project_card("{{root}}", q, k) for k, q in enumerate(similar))
    svc = {"residential": "house-construction-sonipat/", "commercial": "commercial-construction-sonipat/",
           "industrial": "industrial-construction-sonipat/", "infrastructure": "civil-contractor-sonipat/"}[p["category"]]
    body = f"""
<section class="page-hero page-hero--project">
  <div class="wrap">
    {{{{crumbs}}}}
    {sample_note}
    <div class="proj-head">
      <div>
        <div class="pc-tags pc-tags--static"><span class="badge badge--cat">{esc(cat)}</span>{status_badge(p)}</div>
        <h1>{esc(p["title"])}</h1>
        <p class="lead">{esc(p["summary"])}</p>
        <p class="pc-loc pc-loc--lg">{icon("pin")}{esc(p["location"])}</p>
      </div>
      <div class="proj-cover">{project_cover("{{root}}", p, i, eager=True, cls="pc-cover pc-cover--lg")}</div>
    </div>
  </div>
</section>
<section class="section section--tight">
  <div class="wrap proj-layout">
    <div class="proj-main">
      {stage_html}
      <section class="prose rv"><h2>About this project</h2>{paras}</section>
      {f'<section class="rv"><h2>Scope of work</h2><ul class="ticks ticks--2">{scope}</ul></section>' if scope else ""}
      {f'<section class="rv"><h2>Highlights</h2><ul class="ticks ticks--spark">{hl}</ul></section>' if hl else ""}
      {gallery}
    </div>
    <aside class="proj-side">
      <div class="facts-card rv"><h2>Project facts</h2><dl class="facts">{facts_html}</dl></div>
      <div class="side-cta rv">
        <p class="side-cta-k">Planning something similar?</p>
        <p>Share your plot size and location. We'll suggest a plan and an estimate.</p>
        <a class="btn btn--sun btn--block" href="{{{{wa}}}}" target="_blank" rel="noopener" data-track="whatsapp">{icon("wa")} Discuss on WhatsApp</a>
        <a class="btn btn--ghost btn--block" href="{{{{root}}}}{svc}">{esc(SVC_BY_PATH[svc][1])} in Sonipat</a>
      </div>
    </aside>
  </div>
</section>
<section class="section section--sky section--tight">
  <div class="wrap">
    <div class="section-head section-head--row"><div><p class="eyebrow">More work</p><h2>Similar projects</h2></div>
      <a class="btn btn--ghost" href="{{{{root}}}}projects/">All projects {icon("arrow")}</a></div>
    <div class="proj-grid">{similar_html}</div>
  </div>
</section>
{{{{cta}}}}
"""
    return fm, body


# ---------------------------------------------------------------------------
# JSON-LD

def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def area_nodes():
    return ([{"@type": "City", "name": "Sonipat"}]
            + [{"@type": "Place", "name": a + ", Sonipat district, Haryana"} for a, _ in site["areas"][1:]]
            + [{"@type": "AdministrativeArea", "name": "Sonipat district, Haryana"}, {"@type": "Country", "name": "India"}])


def business_node():
    a = site["address"]
    node = {
        "@type": ["GeneralContractor", "HomeAndConstructionBusiness"],
        "@id": BASE + "#business",
        "name": site["name"],
        "legalName": site["legalName"],
        "alternateName": [site["short"], "Vidya Projects Sonipat"],
        "description": "Vidya Projects Pvt. Ltd. is a construction company with its office in Sonipat, Haryana, taking projects across India. It builds houses and builder floors, "
                       "commercial buildings, factories and warehouses, and civil infrastructure such as roads and site development, "
                       "including turnkey construction.",
        "slogan": site["tagline"],
        "url": BASE,
        "logo": {"@type": "ImageObject", "url": BASE + "assets/img/logo.png", "width": 855, "height": 556},
        "image": BASE + "assets/img/og/home.jpg",
        "foundingDate": site["foundingDate"],
        "identifier": {"@type": "PropertyValue", "propertyID": "CIN", "value": site["cin"]},
        "address": {"@type": "PostalAddress", "streetAddress": a["street"], "addressLocality": a["locality"],
                    "addressRegion": a["region"], "postalCode": a["postal"], "addressCountry": a["country"]},
        "hasMap": site["google"]["url"],
        "areaServed": area_nodes(),
        "sameAs": [site["google"]["url"]] + [s["url"] for s in site.get("social", [])],
        "knowsAbout": ["Residential construction", "House construction", "Builder floors", "Commercial construction",
                       "Industrial construction", "Factory sheds", "Warehouse construction", "PEB structures",
                       "Civil engineering", "Road construction", "Earthwork", "Site development", "Turnkey construction"],
        "hasOfferCatalog": {
            "@type": "OfferCatalog", "name": "Construction services in Sonipat",
            "itemListElement": [{"@type": "Offer", "itemOffered": {"@type": "Service", "name": n + " in Sonipat", "serviceType": st, "url": BASE + p}}
                                for p, n, _, _, st, _ in SERVICES],
        },
    }
    if not PH_PLACEHOLDER:
        node["telephone"] = PHONE["e164"]
        node["contactPoint"] = [{"@type": "ContactPoint", "telephone": PHONE["e164"], "contactType": "sales",
                                 "areaServed": "IN", "availableLanguage": ["en", "hi"]}]
    if site.get("email"):
        node["email"] = site["email"]
    return node


def jsonld(fm, url):
    graph = [business_node(), {
        "@type": "WebSite", "@id": BASE + "#website", "url": BASE, "name": site["name"],
        "alternateName": site["short"], "inLanguage": "en-IN", "publisher": {"@id": BASE + "#business"},
    }]
    page_type = {"about": "AboutPage", "contact": "ContactPage", "projects": "CollectionPage", "areas": "CollectionPage", "services": "CollectionPage"}.get(fm["kind"], "WebPage")
    page = {
        "@type": page_type, "@id": url + "#webpage", "url": url, "name": fm["title"],
        "description": fm["description"], "inLanguage": "en-IN",
        "isPartOf": {"@id": BASE + "#website"}, "about": {"@id": BASE + "#business"},
        "primaryImageOfPage": {"@type": "ImageObject", "url": BASE + "assets/img/og/" + og_slug(fm["path"]) + ".jpg"},
    }
    if fm["path"]:
        trail = [("Home", BASE)] + [(n, BASE + p) for n, p in fm.get("parents", [])] + [(fm["crumb"], url)]
        graph.append({"@type": "BreadcrumbList", "@id": url + "#breadcrumb",
                      "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(trail, 1)]})
        page["breadcrumb"] = {"@id": url + "#breadcrumb"}
    graph.append(page)
    if fm["kind"] == "service":
        svc = SVC_BY_PATH[fm["path"]]
        graph.append({"@type": "Service", "@id": url + "#service", "name": strip_tags(fm["h1"]), "serviceType": svc[4],
                      "description": fm["description"], "url": url, "provider": {"@id": BASE + "#business"}, "areaServed": area_nodes()})
        page["mainEntity"] = {"@id": url + "#service"}
    if fm["kind"] == "projects" and REAL_PROJECTS:
        graph.append({"@type": "ItemList", "@id": url + "#projects", "name": "Construction projects by Vidya Projects",
                      "numberOfItems": len(REAL_PROJECTS),
                      "itemListElement": [{"@type": "ListItem", "position": i, "url": BASE + f"projects/{p['slug']}/", "name": p["title"]}
                                          for i, p in enumerate(REAL_PROJECTS, 1)]})
        page["mainEntity"] = {"@id": url + "#projects"}
    if fm["kind"] == "project" and not fm["project"].get("sample"):
        p = fm["project"]
        work = {"@type": "CreativeWork", "@id": url + "#project", "name": p["title"], "description": p["summary"],
                "genre": CATS[p["category"]] + " construction", "creator": {"@id": BASE + "#business"},
                "locationCreated": {"@type": "Place", "name": p["location"]}}
        if p.get("year"):
            work["dateCreated"] = p["year"]
        if p.get("photos"):
            work["image"] = [BASE + f"assets/img/projects/{p['slug']}/{ph}" for ph in p["photos"]]
        graph.append(work)
        page["mainEntity"] = {"@id": url + "#project"}
    if fm.get("faq"):
        graph.append({"@type": "FAQPage", "@id": url + "#faq",
                      "mainEntity": [{"@type": "Question", "name": strip_tags(q),
                                      "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a.replace("\n\n", " "))}} for q, a in fm["faq"]]})
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------------------
# render

def asset_hash(rel):
    return hashlib.md5((SRC / rel).read_bytes()).hexdigest()[:8]


def expand(text, fm, root):
    for _ in range(3):
        text = re.sub(r"\{\{part:([\w-]+)\}\}", lambda m: PARTS[m.group(1)], text)
    reps = {
        "{{faq}}": faq_block(fm),
        "{{cta}}": PARTS["cta"],
        "{{crumbs}}": crumbs(root, fm),
        "{{related}}": related(root, fm["path"]),
        "{{rating}}": rating_badge(),
        "{{rating-light}}": rating_badge("gbadge--light"),
        "{{services-cards}}": services_cards(root),
        "{{services-menu}}": services_menu(root),
        "{{services-foot}}": services_foot(root),
        "{{projects-featured}}": projects_featured(root),
        "{{projects-grid}}": projects_grid(root),
        "{{project-filters}}": project_filters(),
        "{{project-count}}": str(len(PROJECTS)),
        "{{areas-chips}}": areas_chips(),
        "{{areas-cards}}": areas_cards(),
        "{{lead-form}}": PARTS["lead-form"],
        "{{cost-config}}": cost_config(),
        "{{address}}": esc(address_inline()),
        "{{address-lines}}": address_lines(),
        "{{address-label}}": esc(site["address"]["label"]),
        "{{cin}}": site["cin"],
        "{{founded}}": site["foundingYear"],
        "{{legal}}": esc(site["legalName"]),
        "{{gmaps}}": esc(site["google"]["url"]),
        "{{mapembed}}": map_embed(),
        "{{rate-basic}}": rate_text("basic"),
        "{{rate-standard}}": rate_text("standard"),
        "{{rate-premium}}": rate_text("premium"),
        "{{rates-updated}}": esc(site["costRates"]["updated"]),
        "{{example-total}}": example_total(),
        "{{example-100}}": example_range(2000, 2250),
        "{{google-rating}}": esc(site["google"]["rating"]),
        "{{google-reviews}}": str(site["google"]["reviews"]),
        "{{form-endpoint}}": esc(site.get("formEndpoint", "")),
        "{{year}}": site["lastmod"][:4],
    }
    for _ in range(3):
        for k, v in reps.items():
            text = text.replace(k, v)
        text = re.sub(r"\{\{part:([\w-]+)\}\}", lambda m: PARTS[m.group(1)], text)
        text = re.sub(r"\{\{projects-cat:([\w,-]+)\}\}", lambda m: projects_by_cat(root, m.group(1).split(",")), text)
    text = text.replace("{{root}}", root)
    text = re.sub(r"\{\{icon:([\w-]+)\}\}", lambda m: icon(m.group(1)), text)
    text = text.replace("{{wa}}", esc(wa_link(fm.get("waText"))))
    text = re.sub(r"\{\{wamsg:([^}]*)\}\}", lambda m: esc(wa_link(html.unescape(m.group(1)))), text)
    text = text.replace("{{wanum}}", PHONE["wa"])
    text = text.replace("{{tel}}", PHONE["e164"]).replace("{{phone}}", PHONE["label"])
    text = re.sub(r"\{\{cur:([^}]*)\}\}", lambda m: ' aria-current="page"' if m.group(1) == fm["path"] else "", text)
    return text


def head(fm, url, root):
    title, desc = fm["title"], fm["description"]
    robots = "noindex, follow" if fm.get("noindex") else "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"
    p = fm.get("project")
    if p and p.get("photos"):
        og = BASE + f'assets/img/projects/{p["slug"]}/{p["photos"][0]}'
    else:
        og = BASE + "assets/img/og/" + og_slug(fm["path"]) + ".jpg"
    og_alt = fm.get("ogAlt", strip_tags(fm["h1"]) + " - Vidya Projects Pvt. Ltd., Sonipat")
    css_v, js_v = asset_hash("assets/css/style.css"), asset_hash("assets/js/site.js")
    ga = ""
    if site.get("ga4Id"):
        g = site["ga4Id"]
        ga = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={g}"></script>\n'
              f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag('js',new Date());gtag('config','{g}');</script>\n")
    canonical = "" if fm.get("noindex") else f'<link rel="canonical" href="{url}">\n'
    return f"""<!doctype html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
{ga}<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{canonical}<meta name="robots" content="{robots}">
<meta name="theme-color" content="{site['themeColor']}">
<meta name="author" content="{esc(site['name'])}">
<meta name="geo.region" content="IN-HR">
<meta name="geo.placename" content="Sonipat, Haryana">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(site['name'])}">
<meta property="og:title" content="{esc(fm.get('ogTitle', title))}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(og_alt)}">
<meta property="og:locale" content="en_IN">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(fm.get('ogTitle', title))}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{og}">
<link rel="icon" href="{root}assets/img/favicon.svg" type="image/svg+xml">
<link rel="icon" href="{root}assets/img/icon-192.png" sizes="192x192" type="image/png">
<link rel="apple-touch-icon" href="{root}assets/img/apple-touch-icon.png">
<link rel="manifest" href="{root}site.webmanifest">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,400..800;1,400..600&family=Unbounded:wght@500..800&display=swap">
<link rel="preload" as="image" href="{root}assets/img/logo-h.webp" type="image/webp">
<link rel="stylesheet" href="{root}assets/css/style.css?v={css_v}">
<script>document.documentElement.classList.add('js')</script>
<script type="application/ld+json">
{jsonld(fm, url)}
</script>
</head>
"""


def parse_page(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"\s*<!--page\s*(\{.*?\})\s*-->", raw, re.S)
    if not m:
        raise SystemExit(f"{path.name}: missing <!--page {{...}} --> front matter")
    fm = json.loads(m.group(1))
    fm.setdefault("kind", "page")
    body = raw[m.end():]
    h = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
    fm["h1"] = re.sub(r"\s+", " ", strip_tags(h.group(1))) if h else fm["title"]
    return fm, body


def render(fm, body):
    path = fm["path"]
    url = BASE + path
    if path == "404.html":
        root = "/" + BASE.split("/", 3)[3] if BASE.count("/") > 3 else "/"
    else:
        root = rel_prefix(path)
    page = head(fm, url, root)
    page += f'<body class="page-{fm["kind"]}">\n<a class="skip" href="#main">Skip to content</a>\n'
    page += PARTS["icons"] + PARTS["header"] + f'<main id="main">\n{body}\n</main>\n' + PARTS["footer"] + PARTS["floating"]
    page += f'<script src="{root}assets/js/site.js?v={asset_hash("assets/js/site.js")}" defer></script>\n</body>\n</html>\n'
    return expand(page, fm, root)


# ---------------------------------------------------------------------------
# site files

def write(rel, text):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def site_files(pages):
    idx = [fm for fm, _ in pages if not fm.get("noindex")]
    urls = "".join(
        f"  <url><loc>{BASE + fm['path']}</loc><lastmod>{site['lastmod']}</lastmod>"
        f"<changefreq>{'weekly' if fm['path'] in ('', 'projects/') else 'monthly'}</changefreq><priority>{fm.get('priority', '0.8')}</priority></url>\n"
        for fm in idx)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n")
    write(".nojekyll", "")
    if site.get("customDomain"):
        write("CNAME", site["customDomain"].strip("/") + "\n")
    manifest = {
        "name": site["name"], "short_name": site["short"], "start_url": "./", "display": "standalone",
        "background_color": "#ffffff", "theme_color": site["themeColor"],
        "icons": [{"src": "assets/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "assets/img/icon-512.png", "sizes": "512x512", "type": "image/png"}],
    }
    write("site.webmanifest", json.dumps(manifest, indent=1))
    a = site["address"]
    lines = [
        f"# {site['name']}", "",
        f"> {site['legalName']} is a construction company in Sonipat, Haryana, India (tagline: \"{site['tagline']}\"). "
        "It builds houses, kothis and builder floors, commercial buildings (shops, SCOs, offices, showrooms), factories, sheds and warehouses, "
        "and civil infrastructure such as earthwork, internal roads, drains and site development, and offers turnkey construction.", "",
        f"- Incorporated: {site['foundingDate']} (CIN {site['cin']})",
        f"- {a['label']}: {address_inline()}",
        f"- Google rating: {site['google']['rating']} from {site['google']['reviews']} reviews ({site['google']['url']})",
        f"- Office in Sonipat, Haryana; takes construction projects across India. Close to home: {', '.join(x for x, _ in site['areas'])} (Sonipat district).",
        "- Anyone can request a quote (WhatsApp, phone or the website form) for a project anywhere in India.",
    ]
    if not PH_PLACEHOLDER:
        lines.append(f"- Phone / WhatsApp: +91 {PHONE['label']}")
    lines += ["", "## Pages", ""] + [f"- [{fm['title']}]({BASE + fm['path']}): {fm['description']}" for fm in idx]
    write("llms.txt", "\n".join(lines) + "\n")


def copy_assets():
    dst = OUT / "assets"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(SRC / "assets", dst)


# ---------------------------------------------------------------------------
# audit

def audit(pages):
    problems = []
    for fm, _ in pages:
        rel = fm["path"] + ("index.html" if not fm["path"].endswith(".html") else "")
        f = OUT / rel
        t = f.read_text(encoding="utf-8")
        name = rel
        if "{{" in t:
            problems.append(f"{name}: unreplaced placeholder {re.search(r'{{[^}]*}}', t).group(0)}")
        if len(re.findall(r"<h1[\s>]", t)) != 1:
            problems.append(f"{name}: expected exactly one <h1>")
        title = re.search(r"<title>(.*?)</title>", t).group(1)
        desc = re.search(r'<meta name="description" content="(.*?)">', t).group(1)
        if not fm.get("noindex"):
            if len(html.unescape(title)) > 62:
                problems.append(f"{name}: title {len(html.unescape(title))} chars")
            dl = len(html.unescape(desc))
            if not 115 <= dl <= 160:
                problems.append(f"{name}: description {dl} chars")
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
            try:
                json.loads(block)
            except Exception as e:  # noqa
                problems.append(f"{name}: JSON-LD invalid: {e}")
        ids = re.findall(r'\sid="([^"]+)"', t)
        dup = {i for i in ids if ids.count(i) > 1}
        if dup:
            problems.append(f"{name}: duplicate ids {sorted(dup)}")
        if fm["path"] != "404.html":
            for href in re.findall(r'(?:href|src)="([^"#]+)', t):
                if re.match(r"(https?:|mailto:|tel:|data:|//)", href):
                    continue
                target = (f.parent / urllib.parse.unquote(href.split("?")[0])).resolve()
                if target.is_dir():
                    target = target / "index.html"
                if not target.exists():
                    problems.append(f"{name}: broken link {href}")
        for ref in re.findall(r'<use href="#([^"]+)"', t):
            if f'id="{ref}"' not in t:
                problems.append(f"{name}: missing icon #{ref}")
        for img in re.findall(r"<img\b[^>]*>", t):
            if " alt=" not in img:
                problems.append(f"{name}: img without alt {img[:80]}")
    return problems


# ---------------------------------------------------------------------------
# images (favicons + share cards) via headless Chrome

CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def chrome_shot(html_path, png_path, w, h):
    chrome = next((p for p in CHROME_PATHS if pathlib.Path(p).exists()), None)
    if not chrome:
        raise SystemExit("Chrome/Edge not found")
    prof = TOOLS / ".cache" / "chrome-profile"
    args = [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", "--allow-file-access-from-files",
            "--force-device-scale-factor=1", f"--user-data-dir={prof}", f"--window-size={w},{h}",
            "--virtual-time-budget=8000", f"--screenshot={png_path}", pathlib.Path(html_path).resolve().as_uri()]
    if pathlib.Path(png_path).exists():
        pathlib.Path(png_path).unlink()
    subprocess.run(args, check=False, capture_output=True, timeout=120)
    if not pathlib.Path(png_path).exists():
        raise SystemExit(f"screenshot failed: {html_path}")


def png_to(src, dst, w, h, fmt="jpg", quality=84):
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / "resize.ps1"),
                    "-In", str(src), "-Out", str(dst), "-W", str(w), "-H", str(h), "-Format", fmt, "-Quality", str(quality)], check=True)


def make_images(pages):
    cache = TOOLS / ".cache"
    cache.mkdir(exist_ok=True)
    img = SRC / "assets" / "img"
    (img / "og").mkdir(parents=True, exist_ok=True)
    asset_uri = (SRC / "assets").resolve().as_uri()
    icon_html = (TOOLS / "icon-template.html").read_text(encoding="utf-8").replace("{{assets}}", asset_uri)
    p = cache / "icon.html"
    p.write_text(icon_html, encoding="utf-8")
    chrome_shot(p, cache / "icon.png", 512, 512)
    shutil.copy(cache / "icon.png", img / "icon-512.png")
    png_to(cache / "icon.png", img / "icon-192.png", 192, 192, "png")
    png_to(cache / "icon.png", img / "apple-touch-icon.png", 180, 180, "png")
    tpl = (TOOLS / "og-template.html").read_text(encoding="utf-8").replace("{{assets}}", asset_uri)
    tpl = tpl.replace("{{hero-art}}", PARTS["hero-art"])
    done = set()
    for fm, _ in pages:
        slug = og_slug(fm["path"])
        if fm.get("noindex") and slug != "projects" or slug in done:
            continue
        done.add(slug)
        headline = fm.get("ogHeadline") or esc(fm["h1"])
        kicker = fm.get("ogKicker", "Construction company in Sonipat")
        h = tpl.replace("{{headline}}", headline).replace("{{kicker}}", esc(kicker))
        hp = cache / f"og-{slug}.html"
        hp.write_text(h, encoding="utf-8")
        chrome_shot(hp, cache / f"og-{slug}.png", 1200, 630)
        png_to(cache / f"og-{slug}.png", img / "og" / f"{slug}.jpg", 1200, 630, "jpg", 86)
        print("og:", slug)


# ---------------------------------------------------------------------------

def main():
    pages = [parse_page(p) for p in sorted((SRC / "pages").glob("*.html"))]
    pages += [project_page(p, i) for i, p in enumerate(PROJECTS)]
    if "--images" in sys.argv:
        make_images(pages)
    if OUT.exists():
        for child in OUT.iterdir():
            if child.name == "CNAME" or (child.name.startswith("google") and child.name.endswith(".html")):
                continue  # keep CNAME + Search Console verification file
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    OUT.mkdir(exist_ok=True)
    copy_assets()
    for fm, body in pages:
        rel = fm["path"] + ("index.html" if not fm["path"].endswith(".html") else "")
        write(rel, render(fm, body))
    site_files(pages)
    problems = audit(pages)
    print(f"built {len(pages)} pages -> {OUT}  (base {BASE})")
    warnings = []
    if PH_PLACEHOLDER:
        warnings.append("phone in src/site.json is a PLACEHOLDER - set the real number and \"placeholder\": false before going live")
    samples = [p["slug"] for p in PROJECTS if p.get("sample")]
    if samples:
        warnings.append(f"{len(samples)} sample projects are shown (noindex) - replace them with real projects")
    for w in warnings:
        print("WARNING:", w)
    if problems:
        print("AUDIT ISSUES:")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("audit: OK")


if __name__ == "__main__":
    main()
