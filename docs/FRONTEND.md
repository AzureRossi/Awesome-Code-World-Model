# Web frontend maintenance

The project uses static HTML, CSS and JavaScript. The Python build uses Jinja2, PyYAML and JSON Schema. It runs without a persistent backend or an npm build.

## Page responsibilities

- `templates/index.html.j2` generates both `dist/index.html` and `dist/papers.html` as research library entry points.
- `site/app.js` provides the shared parser, autocomplete, filters, sorting, reading paths, list and table display, specialized benchmark and dataset views, detail and comparison actions, query history, display presets and exports.
- `site/style.css` defines shared colors, document layout and base controls. `site/home.css` styles the research library.
- `site/icon.svg`, `site/browse.svg` and `site/banner.svg` provide the library icon, README browsing button and research diagram.
- [The design system](../DESIGN.md) is published as `design.html`.

The library uses bundled fonts and no runtime font requests. Its research diagram embeds the pixel font in the SVG.

## Query and display

Both library entry points accept query parameters, detail links and reading-path IDs. The legacy `matrix` view resolves to the table layout, and `timeline` remains a grouped list. Links with explicit query and view parameters take precedence over local display preferences. The main navigation points to `index.html`.

The display configuration has a version, view, selected field IDs, density and optional default sort. Reading, Datasets and Mechanisms are the built-in presets. Loading a display configuration preserves the active filters; query links are saved independently. Field and version validation keep imported configurations inert.

`public_data:yes` means at least one documented dataset explicitly has public access. `data:yes` means an indexed resource link exists. Structured dataset, conditioning, training and comparison filters match related facts within the same object. An unknown or uncollected technical field cannot establish a positive or negative claim. Legacy date, category, dimension, delivery and resource filters remain supported.

The Dataset view displays individual datasets and their purpose and access where recorded. The Benchmark Atlas displays named evaluation protocols. Comparison retains up to four selected papers across layouts. Sorting uses shared logic, with unknown community counts placed last. Date, title, community and dataset-count distributions operate on the filtered result set.

Community badges display dated repository stars and confirmed Hugging Face paper upvotes. Official code repository ownership determines the preferred GitHub ranking; a labeled associated-repository basis remains available where roles are unresolved. An HF paper link or a legacy editorial badge does not establish a dated daily rank.

## Agent access

The site uses `catalog.js` locally, so both entry points work using `file://`. With JavaScript disabled, the fallback links to the static README and machine-readable records.

The same build publishes `index.json`, `papers.json`, `papers/<id>.json`, `taxonomy.json`, `schema.json` and `llms.txt`. Use the lightweight index for candidate discovery and complete individual records for evidence and linked-object queries. `node scripts/query.cjs 'public_data:yes'` queries the bulk catalog with the browser's own engine. Add `--path ID`, `--ids`, `--format csv` or `--format bibtex` as needed.

`data/site.json` supplies the repository and Pages links by default. Deployment can override the repository with `--repository OWNER/REPO`.

## Verification

```bash
python scripts/build.py --check-data
python scripts/build.py --out dist
python scripts/build.py --check-repo
pytest -v
node --check site/app.js
node --test tests/home.test.cjs
python -m http.server 8000 --directory dist
```

Install `requirements-dev.txt` and Chromium with `python -m playwright install chromium`. The browser suite exercises searches, history, layouts, presets, details, citations, comparison, exports, static resources, the no-script fallback and responsive widths. Set `CWM_TEST_RESULTS` to an external directory when collecting screenshots and local QA reports.
