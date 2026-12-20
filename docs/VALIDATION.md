# Historical validation records

## 2026-11-24 · Literature expansion and restoration of README icons

- The catalog grew from 60 to 170 records, including 109 new papers and the Spoken World project, with 55 named benchmarks or evaluation protocols. All 60 existing IDs were retained. Only WorldStream and 3DCodeVerse had substantive updates to existing records.
- `data/taxonomy.json` matched the accepted version byte for byte, with an unchanged domain vocabulary. The README restored 🌟/✅/❌, news, two-column navigation and category icons.
- The navy, white and bright-pink palette and layout were preserved. The sole CSS change allowed resource links to wrap on narrow screens, addressing overflow at 320px.
- 25 Python tests and seven JavaScript tests passed, along with JavaScript syntax and generated document consistency checks.
- Two real Chromium acceptance suites passed for command search, category filters, five views, history, dialogs, clipboard, comparison, light and dark themes, `file://` and the no-JavaScript fallback. They checked 320/375/390/768/1024/1440px viewports; long documents fit 320/390/1440px without page overflow.
- Code World Model 2.0, Game2Player, CodeReel, Spoken World, PhysOPSD, GTAGym, WorldDraft, Wizard and 3DCodeVerse were searchable.
- Generated HTML local links, resources and anchors were audited, along with new paper authors, abstracts, duplicate IDs/arXiv identifiers, benchmark protocols and release markers.
- Each work remained a single entry in its primary README category. Recent updates allow repeated links. The original test was corrected to exclude recent links for undated projects from the primary-category count.
- See RESEARCH.md and research/2026-11-24/ for evidence scope and Hugging Face access limitations. Independent reproduction and comprehensive full-text review were outside this check. GitHub push and Pages deployment were pending.

## Earlier validation records

These records refer to historical versions. The figures describe those versions. Source verification date: 2026-10-21.

## README and taxonomy revision (2026-10-23)

- The original local README matched `awesome-code-world-model-20261021-v3.zip`. All 58 papers and projects and 21 named protocols were retained.
- The reference repository was retrieved via the GitHub API, with README SHA `a3979dad78ed62a36ccd89d7e1f6547eeb40b856` and banner SHA `b26385858bd3b492351aa75796b748049f1a3fb2`. The revised visual hierarchy, blue-purple/teal palette and research map used an independently drawn SVG.
- The two tracks and nine core research questions remained. Executable verification was narrowed, cross-cutting resource indexes separated, and the addition of `delivery` brought comparison dimensions to eight. See TAXONOMY.md for decisions and uncertainty.
- The README was reduced from 54,469 to 28,940 bytes. Each primary entry appeared once, with links repeated where useful in recent updates and resource indexes. The website retained cross-category filtering.
- 20 unit tests passed, covering entry completeness, anchors, distinction between streaming and interaction, original data and the discovery workflow. Build consistency and JavaScript syntax checks passed.
- All 15 Chromium 140 regression groups passed, including the combined `delivery=streaming` and `interaction=none` filter, restoration of URL state, three expandable sections and navigation anchors. The 390px viewport had no page overflow or JavaScript errors.
- An independent markdown-it CommonMark parse verified 12 third-level research-category headings, explicit anchors and local resources. The local GitHub-style screenshot was an approximate preview.
- Desktop, mobile, research directory and banner previews were saved in ignored `test-results/readme-github-*.png` and `test-results/banner-preview.png`.
- Source verification stayed dated 2026-10-21. A new comprehensive source review and remote publication were pending.

## Refined Benchmark Atlas

- The collection kept its original 44 records and added 14, totaling 58 (36 core, 16 foundations, six adjacent or supporting works), including 53 arXiv papers and five official reports or projects.
- It indexed 21 named benchmarks and protocols in five groups, with three additional resource entry points for code corpora, construction-verification harnesses and streaming systems. It contained 12 research categories, with nine in the two core tracks.
- The README retained the centered entry point, Classic/Open Source legend, news, recent papers and category lists, adding benchmark and infrastructure links. CommonMark parsed 20 third-level headings across research and resource categories.
- `python3 -m unittest discover -s tests -v` passed 18 tests, adding coverage for benchmark-protocol linkage and alias exports without duplicate paper counts.
- `node --check site/app.js` and `python3 scripts/build.py --check` passed. JSON/CSV exports included benchmark names and protocols.
- 15 real Chromium acceptance groups passed, covering all 58 loaded records, benchmarks, alias search, URL state, version differences, data and streaming-component entry points, and filtering, comparisons, citations and local browsing.
- At 390px, the benchmark table scrolled within its container without overflowing the page. The single-column grid minimum-width constraint was corrected.
- Local links in the README, Benchmark Atlas and Taxonomy pages resolved. The new search queries remained available for future daily execution.

## Data and maintenance workflow in the first release

- 44 official records (26 core, 13 foundations, five adjacent or supporting works).
- 41 arXiv papers and three official projects or technical reports, with unconfirmed release dates retained for the latter.
- `python3 -m unittest discover -s tests -v` passed 16 tests.
- Validation covered tracks, dimension vocabularies, cross-categories, unique titles and arXiv IDs, URL types, dates, reading paths and export completeness.
- Discovery tests covered Atom entities, version-suffix deduplication, idempotent reruns, preserved manual rejections, same-name projects from different sources, rate-limit retries and queue preservation during complete source outages.
- `python3 scripts/build.py --check` checked consistency between source records and generated files. `node --check site/app.js` passed.

## Browser acceptance in the first release

Local Chromium 140.0.7339.16 and Playwright were used with desktop 1440×1100 and mobile 390×844 viewports.

- All entries loaded; search and query URL state survived refresh.
- Primary and cross-categories, scope, mechanism combinations, empty states and reset were tested.
- Matrix, timeline and unconfirmed-date filters worked.
- Details showed performance context, sources and citations, with Escape dismissal.
- Comparison supported up to four papers and displayed a limit message.
- Reading paths followed their defined order.
- Mobile filters collapsed with no page overflow.
- The site browsed and filtered directly via `file://` without a backend.
- The browser reported no JavaScript errors.

## Reference layout revision

- The reference README was reread via the GitHub Contents API, with content SHA `c5267acf7fb5499398dc216d9efe98e45f185343`.
- README order aligned with the centered title and website link, badge legend, News & Updates, Recent Paper Updates, Overview, category entries, reading guide and citation.
- Representatives appeared at the top of each category, fully bolded with a rationale. Other entries used month, badge and linked title; cross-category lists included relevant works.
- An independent CommonMark parser confirmed 11 category headings and 18 navigation anchors, ensuring HTML anchors did not consume Markdown headings.
- The website gained three badge filters, news and recent papers, and a Categories view. Real browser tests covered filter results, representative sorting, bold links, mobile layout and earlier interactions.
- New checks verified matching evidence for public-resource badges and rejected event attributes and unsafe URLs in README HTML.

The earlier reproducible script was `tests/browser_smoke.py`, defaulting to `http://127.0.0.1:8000` with `CWM_TEST_URL` for a different port and `CWM_BROWSER_PATH` for Chromium. It required the optional Playwright dependency and corresponding browser. The project itself ran independently. Screenshots and machine-readable reports were saved in ignored `test-results/`.

## Live discovery in the first release

Four arXiv queries for a three-day window returned eight results without reported truncation. Three matched existing records; five cross-domain candidates were rejected after scope review. The original run report was `data/discovery-report.json`, with decisions in `data/inbox.json`. Daily GitHub discovery remained unexecuted in this acceptance run; public API reachability had been tested during research.

## External acceptance pending at the time

- The target GitHub repository was unspecified, so remote push, Pages and scheduled Actions remained pending.
- Independent reproduction of papers and external code, and exhaustive full-text review, were outside the documented checks.
- Scheduled workflows and PR creation required the target repository's Actions, Pages and pull request permissions. The configurations had been provided.
