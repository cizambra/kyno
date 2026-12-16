# Maintaining the Kyno website

Netlify is the primary website at https://kyno.epicureandigital.com/.
GitHub Pages serves a separate legacy artifact generated from the committed
`site/` directory by `site-src/build-pages.py`. Changes under `site/`
deploy automatically after they merge into `main` through
`.github/workflows/pages.yml`. Each existing HTML route redirects directly to
its matching custom-domain page, with query parameters and fragments preserved
when JavaScript runs. The immediate HTML refresh and visible link also work
without JavaScript, but cannot reliably preserve those URL components.
The redirect pages do not load analytics; the destination retains its existing
tracking. Static assets, JSON exports and the legacy sitemap remain available.

Netlify serves a separate export of the same directory. Run
`python site-src/build-netlify.py` to write `netlify-site/`; preview it using
`python -m http.server --directory netlify-site 8000`. Netlify builds with
`CONTEXT=production` are indexable; other contexts emit a path-wide noindex
header. The default Netlify hostname shares the production build and is not
isolated by this header.

The homepage introduces Kyno and provides the quick start. `site/how-it-works/`
explains direction and the agency model; `site/demo/` replays a recorded
support workflow; `site/faq/` covers integration questions.
Keep these pages linked through navigation on desktop and mobile. Older homepage
question fragments (`/#faq-*`) redirect to the corresponding FAQ answer.

## Legacy redirect and recovery

Generate and inspect both Pages modes locally:

```bash
python site-src/build-pages.py
python -m http.server --directory pages-site 8000
# Restore the full website into the separate artifact (no deployment):
python site-src/build-pages.py --mode fallback
```

The Pages workflow verifies the Netlify destination and matching sitemap before
publishing redirects, then compares the published legacy artifact to the build.
If Netlify is unavailable, manually run **Deploy site to Pages** on `main`
with mode `fallback` to restore the original full site without depending on
Netlify. This restores an independent site at the old address, not automatic
failover. A later qualifying push or manual run in `redirect` mode will
restore the redirect artifact after the destination checks pass.
Do not disable GitHub Pages or change DNS as part of this workflow.
The canonical sitemap is the custom-domain sitemap; keep the old sitemap
available during migration for legacy URL discovery.

The static HTML redirect response is HTTP 200, not an HTTP 301. Keep all
legacy pages crawlable so search engines can follow the immediate refresh.

## Preview before merging

From the repository root:

```bash
python -m http.server --directory site 8000
```

Open `http://localhost:8000/`, `/how-it-works/`, `/faq/`, and `/demo/`. Check desktop and mobile widths, keyboard
navigation, both copy buttons, pause/resume, and reduced-motion behavior.
The canonical URLs deliberately identify the public website.

The constitution page is generated from `constitution.yaml` and
`site-src/constitution.html`. Preserve its ledger version and date when
rebuilding; see `build-constitution.py` for the command.

## Keeping integration questions useful

The FAQ page (`site/faq/index.html`) helps visitors decide
whether Kyno fits their workflow. Keep detailed setup and troubleshooting in
`docs/`, and link each practical answer to the relevant guide.

- Write questions in a developer's words. Start each answer with the direct
  response, then explain the conditions and limits.
- Put fit and setup decisions before deeper limitations. Keep answers short
  enough to scan, using descriptive links for additional detail.
- Define product terms where they first appear. Keep question headings and
  their fragment IDs stable so people can share individual answers.
- Check commands against the current CLI. State local or remote prerequisites
  before the command; a configured profile does not make a command remote.
- When behavior changes, review related answers against the release's docs and
  implementation. Distinguish connection setup from direction-read fallback,
  and direction delivery from agent behavior.
- Use incoming GitHub questions and first-use feedback to revise coverage and
  ordering. Keep an obvious route to ask a question the page does not answer.
- Check the section on narrow screens and with keyboard navigation. Answers
  must remain readable without JavaScript, and code blocks must scroll within
  the page width.

## Search discovery after deployment

1. Verify the URL-prefix property `https://kyno.epicureandigital.com/` in
   [Google Search Console](https://search.google.com/search-console/).
   Follow its ownership-verification instructions; keep verification files
   or metadata committed if that method requires them.
2. Submit `https://kyno.epicureandigital.com/sitemap.xml` through the Sitemaps
   report. Check that all listed pages return HTTP 200 and identify the
   same URLs with their canonical links.
3. Inspect the homepage with URL Inspection and request indexing. Check the
   indexing report after Google has crawled the pages. Submission does not
   guarantee indexing or rankings.

Before switching discovery links, run `python site-src/verify-website.py
https://kyno.epicureandigital.com/` from a network with public DNS and TLS.
For redirects, verify the legacy Pages artifact independently with
`python site-src/verify-website.py https://cizambra.github.io/kyno/
--redirect-artifact pages-site`. Retain its Search Console property; no
ownership, sitemap submission, or indexing changes are part of this patch.
Check the LaunchNest listing and badge separately: the badge currently measures
the old hostname, not the new custom domain.

The legacy GitHub Pages site is hosted under `/kyno/`. Crawlers read `robots.txt` only from the
host root, `https://cizambra.github.io/robots.txt`; putting one in this
project's `site/` directory would not control crawling. Any host-wide rules
belong to that root website.

When adding a public HTML page, add its canonical URL to `site/sitemap.xml`.
Do not include JSON exports, assets, fragment URLs, or duplicate `index.html`
URLs. If the public hostname changes, update canonicals, the sitemap, and
social metadata together. Keep the constitution's canonical URL in its
source template as well as its generated output.

The homepage includes `SoftwareSourceCode` metadata identifying the actual
repository, package, runtime, version, and licensing overview. Keep it
consistent with the visible release content. Share previews use
`site/assets/social-preview.png`.

References: [Google's sitemap guide](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap),
[requesting a recrawl](https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl),
and [robots.txt location rules](https://developers.google.com/crawling/docs/robots-txt/create-robots-txt).

## Maintaining the recorded demo

The page is committed HTML, styled by the shared site stylesheet and
`site/demo/walkthrough.css`. Its local script shows one event at a time;
without JavaScript all eight steps remain readable in order. Keep every actor,
input, result, and response in order when updating it. The public
`recording.json` preserves exact model message text and output content with
version attribution. The ticket view is illustrative; do not describe it as a
live support-platform integration.

The recording came from the existing LangGraph customer-support graph with a
revised repeated-delay scenario and v2 direction, both in the JSON. Responses
came from fresh Codex agents through a temporary bridge; the provider model ID
and native API response are unavailable. Never replace recorded responses with
expected answers, publish credentials or private workspace paths, or claim
this single execution proves alignment or improved outcomes.

Before merging, test Back, Next, restart, keyboard navigation, the mobile step
picker, and the page with JavaScript disabled. Check widths from 320px upwards,
including the homepage navigation after adding a new link.

## Publishing integration documentation

`docs/` remains the Markdown source for integration guides. Run
`python site-src/build-docs.py` after editing the documentation index, CrewAI,
LangGraph, or the README quick start and limits. The renderer writes the
committed `site/docs/` pages using `site-src/docs.html`. It uses
`markdown-it-py`, already a Kyno dependency. Published guides link to each
other; other repository documents retain their GitHub links and anchors.

Preview `/docs/`, `/docs/quick-start/`, `/docs/crewai/`, and `/docs/langgraph/`
at desktop and mobile widths, including long code blocks and tables.
Run the site checks and verify the generated files are current before merging.
