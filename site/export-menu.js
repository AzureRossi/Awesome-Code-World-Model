import { displayParams } from './search-ui.js';
import * as queryExports from './export-formats.js';
import { $ } from './dom.js';

function download(content, name, type) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function exportJson(content, name) {
  download(JSON.stringify(content, null, 2) + '\n', name, 'application/json');
}

export function bindExports({ curated_at, module_coverage, papers }, { copy, currentView }) {
  const menu = $('.export-menu'),
    summary = menu.querySelector('summary');
  menu.addEventListener('click', (event) => {
    if (event.target.closest('.export-panel button, .export-panel a')) {
      menu.open = false;
      summary.focus({ preventScroll: true });
    }
  });
  document.addEventListener('pointerdown', (event) => {
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  menu.addEventListener('focusout', (event) => {
    if (menu.open && !menu.contains(event.relatedTarget)) menu.open = false;
  });
  menu.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menu.open) {
      event.preventDefault();
      menu.open = false;
      summary.focus({ preventScroll: true });
    }
  });
  $('#results-share').onclick = () => {
    const { display } = currentView();
    const link = new URL(location.href);
    for (const [key, kind] of Object.entries(displayParams))
      link.searchParams.set(key, display[kind].join(','));
    copy(link.href, 'Link copied.');
  };
  $('#export-bib').onclick = (event) => {
    event.preventDefault();
    download(
      currentView().result.papers.map(queryExports.bibtex).join('\n\n') + '\n',
      'papers.bib',
      'application/x-bibtex',
    );
  };
  $('#export-csv').onclick = (event) => {
    event.preventDefault();
    download(queryExports.csv(currentView().result.papers), 'papers.csv', 'text/csv;charset=utf-8');
  };
  $('#export-json').onclick = () => {
    const { state, text, parsed, result, sort } = currentView();
    const records = result.papers;
    const metadata = {
      entity: 'papers',
      count: records.length,
      paper_count: records.length,
      matched_paper_count: records.length,
      sort,
      layout: state.view,
    };
    if (text) metadata.query = text;
    exportJson(
      {
        curated_at,
        catalog_count: papers.length,
        module_coverage,
        ...queryExports.authorMatches(records, parsed.state),
        selection: metadata,
        missing: 'Absent optional fields have not been collected.',
        papers: records,
      },
      'papers.json',
    );
  };
}
