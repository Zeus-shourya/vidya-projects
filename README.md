# Vidya Projects Pvt. Ltd. — website

Construction company in Sonipat, Haryana. Tagline: *Where Tomorrow Shines*.
Static site, built by a small Python script from `src/` into `docs/` (GitHub Pages serves `docs/`).

## Preview

```powershell
py tools\build.py
powershell -ExecutionPolicy Bypass -File serve.ps1      # http://localhost:4471/
```

(In the Claude desktop app: preview `vidya-projects`.)

## Before going live: must-do

1. **Phone / WhatsApp** — `src/site.json` → `phone`: set `label`, `e164`, `wa` and `"placeholder": false`.
   While it is a placeholder, the number stays out of the structured data and the build prints a warning.
2. **Real projects** — replace the 6 sample entries in `src/projects.json` (see below).
   Samples show a red SAMPLE ribbon, are `noindex`, and are kept out of the sitemap and schema.
3. **Cost estimator rates** — `src/site.json` → `costRates` (₹/sq ft per package, basement uplift, stilt factor).
   The current numbers are indicative 2026 Sonipat market ranges, not the client's own prices: get them confirmed.
4. **Copy sign-off** — service pages, "Why us", FAQs and process copy are drafts written from public information.
   Claims to confirm with the client: own excavators/tippers, free site visit within Sonipat district, approval support,
   photo updates on WhatsApp, the areas served.
5. Optional: `email`, `hours`, `social` (list of `{ "url": ... }`), `ga4Id`, `formEndpoint` in `site.json`.

## Adding a project

Add an object to `projects` in `src/projects.json`:

```json
{
  "slug": "kothi-sector-15-sonipat",
  "title": "Independent Kothi, Sector 15",
  "category": "residential",            // residential | commercial | industrial | infrastructure
  "status": "completed",                // completed | ongoing | upcoming
  "stage": 3,                           // ongoing only: 0 Planning ... 5 Handover
  "location": "Sector 15, Sonipat",
  "year": "2025",
  "area": "4,200 sq ft covered",
  "floors": "Ground + 2",
  "client": "Private homeowner",
  "scope": ["RCC frame", "Finishing"],
  "summary": "One sentence for the card.",
  "description": "Paragraphs, separated by a blank line (\n\n).",
  "highlights": ["..."],
  "photos": ["front.jpg", "living.jpg"], // files in src/assets/img/projects/<slug>/ - first one is the cover
  "featured": true                       // show on the home page (up to 6)
}
```

Photos: landscape JPG/WebP, about 1600 px wide, under ~300 KB each. Without photos the card uses the category illustration.
Then `py tools\build.py`. The project gets its own page at `/projects/<slug>/`, joins the sitemap and the ItemList schema.

## Facts used (all public)

- Legal name: Vidya Projects Private Limited, CIN U74999HR2016PTC057756, incorporated 5 Jan 2016 (MCA data via registry sites).
- Registered office: VCC Farm House, Gali No. 3, near Unique Garden, Murthal Road, Sonipat, Haryana 131001.
- Google Business Profile "VIDYA PROJECTS PVT LTD." — 4.6 from 23 reviews (28 Nov 2026), category Real Estate Builders &
  Construction Company. https://www.google.com/maps?cid=1716608509337545746 — it has no phone, address, hours or website yet.

## SEO

Keyword research (OpenSEO, India, Nov 2026): "construction company in sonipat" 50/mo, "builders in sonipat" 40,
"architect in sonipat" 320, "construction cost per sq ft" 6,600 (national), "construction company near me" 18,100 (national, local pack),
"industrial shed construction" 320, "warehouse construction company" 320. Local volumes are small and the results are mostly
directories (JustDial, Sulekha, Housing, 3ci) plus a few small local sites, so a focused site plus a complete Google Business Profile can win.

Page → keyword map

| Page | Target |
|---|---|
| `/` | construction company in Sonipat, builders in Sonipat |
| `/house-construction-sonipat/` | house / kothi / builder floor construction in Sonipat |
| `/commercial-construction-sonipat/` | commercial construction Sonipat, SCO, showroom |
| `/industrial-construction-sonipat/` | factory / industrial shed / warehouse construction Sonipat, Kundli, Rai, Barhi |
| `/civil-contractor-sonipat/` | civil contractor Sonipat, road construction, earthwork |
| `/turnkey-construction-sonipat/` | turnkey construction Sonipat |
| `/construction-cost-sonipat/` | construction cost in Sonipat, cost per sq ft (estimator) |
| `/areas-we-serve/` | Kundli, Rai, Murthal, Barhi, Kharkhoda, Gohana, Ganaur |

Built in: unique titles/descriptions, canonical, Open Graph + per-page share images, JSON-LD (GeneralContractor with CIN,
address, areaServed, OfferCatalog; Service, FAQPage, BreadcrumbList, ItemList of real projects), `sitemap.xml`, `robots.txt`,
`llms.txt`, web manifest. `py tools\build.py --images` re-renders favicons and share images (needs Chrome).

Off-site (biggest wins for the local pack):
- Google Business Profile: add phone, website, hours, service area (Sonipat district), services, 20+ project photos, weekly posts;
  ask happy clients for reviews.
- Search Console: verify the site and submit `sitemap.xml`.
- Same name/phone/address on JustDial, IndiaMART, Sulekha and Facebook, each linking to the site.

## Publish (GitHub Pages)

Repo `Zeus-shourya/vidya-projects`, Pages source `main` → `/docs`. For a custom domain set `customDomain` in `site.json`
and rebuild (canonicals, sitemap, schema and `CNAME` follow).

## Files

- `tools/build.py` — builder + audit (titles, descriptions, one H1, JSON-LD parse, broken links, missing alts)
- `tools/logo.py` — cuts `tools/logo-source.jpg` (client logo) into transparent PNG/WebP (needs Pillow + numpy)
- `src/partials/hero-art.html`, `src/assets/img/art/*.svg` — the illustrations (sun + road motif from the logo)
