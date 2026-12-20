# Design system

Awesome Code World Model centers on the research library. The structure and reading density draw on [Awesome Interactive World Model](https://easontut.github.io/Awesome-Interactive-World-Model/) and its [README](https://github.com/EasonTuT/Awesome-Interactive-World-Model/). The library uses English research content, preserves the curated taxonomy, and gives readers direct access to original evidence.

## Page structure

The light, centered header presents the brand and research navigation, logo, scope statement, project name with its pink highlight, short introduction, GitHub and overview links, and collection statistics. A subdued dotted background and thin cube, code, orbital and brace illustrations frame the header on screens 1100px and wider.

The sticky search area prioritizes the command search, syntax help, research direction, category and frequently used resource filters. On smaller screens controls wrap or scroll within their own container. Active filters remain visible independently of display preferences.

The default view is a continuous paper list with restrained separators. The configurable table uses the same filtered and sorted papers. A desktop distribution rail follows the active sort and jumps to matching rows. Dataset and benchmark views preserve their specialized row structures. The list ends with a contribution and GitHub invitation. Details, comparisons and citations are accessible from every paper.

The homepage and `papers.html` share one template. The README retains its research map, news, resource markers and two-column category navigation. The map and browsing button use the same navy, white and pink brand palette.

## Color and typography

| Use | Color |
| --- | --- |
| Main text and header accents | `#0F183D` |
| Paper and card backgrounds | `#FFFFFF` |
| Light surface | `#F6F7FB` |
| Dividers | `#DDE2EE` |
| Secondary text | `#5D657C` |
| Primary action, accent and representative marker | `#FF3D8B` |
| Link text on white | `#B31355` |

Pink emphasizes interaction and focus. Navy anchors selected states, modal headers, comparison and the closing invitation. Use blue-gray for category tags, green for documented public releases, amber for partial releases, purple for gated or private resources, and gray for unconfirmed or unavailable information. Every status needs a clear text label. The site has a single light theme.

The library uses bundled Manrope fonts (`site/fonts/`), system sans-serif on document pages and monospace for commands. Desktop display titles range from 36–56px, with paper titles around 17.5px and summaries around 14.5px. Mobile display titles are 32px and paper titles 16px. The content is centered, with unobtrusive borders and rounded corners. A TL;DR preview is limited to a few lines. The original abstract and evidence remain available from paper details.

## Maintenance boundaries

- `templates/index.html.j2` generates `dist/index.html` and `dist/papers.html`.
- `site/app.js` manages shared query logic, rendering, display presets, history, detail, citation, comparison and exports.
- `site/style.css` defines shared color tokens and document styles. `site/home.css` defines the research library layout.
- `site/icon.svg`, `site/banner.svg` and `site/browse.svg` provide branding and the README graphics.
- `templates/README.md.j2` defines the repository guide, with paper entries generated from `data/`.

Build with `python scripts/build.py --out dist`. UI updates preserve source verification dates. Acceptance covers keyboard navigation, legacy query links, display and filtering, details, light theme and 320–1440px layouts.
