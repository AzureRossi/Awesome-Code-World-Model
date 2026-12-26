import { icons } from './icons.js';
import { build } from 'esbuild';
import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const root = import.meta.dirname;
const output = resolve(root, process.env.CWM_PREVIEW_DIR || '../site');
const result = await build({
  absWorkingDir: root,
  entryPoints: ['../site/app.js'],
  bundle: true,
  format: 'iife',
  target: 'es2022',
  minify: true,
  legalComments: 'eof',
  outfile: `${output}/browser.bundle.js`,
  metafile: true,
});
const packages = new Set(
  Object.keys(result.metafile.inputs)
    .map((path) => path.match(/^node_modules\/((?:@[^/]+\/)?[^/]+)\//)?.[1])
    .filter(Boolean),
);
const notices = await Promise.all(
  [...packages].sort().map(async (name) => {
    const license = await readFile(`${root}/node_modules/${name}/LICENSE`, 'utf8');
    return `--- ${name} ---\n\n${license.trim()}\n`;
  }),
);
await writeFile(`${output}/query-editor.licenses.txt`, notices.join('\n'));

// Keep repeated paper icons out of the document tree.
const glyphs = Object.entries(icons).map(([name, paths]) => {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${paths}</svg>`;
  const selector = name === 'selected' ? '.compare-toggle[aria-pressed=true]' : `[data-icon="${name}"]`;
  return `${selector}::before{--glyph:url("data:image/svg+xml,${encodeURIComponent(svg)}")}`;
}).join('\n');
const css = await readFile(root + '/../site/style.css', 'utf8');
await build({
  absWorkingDir: root,
  stdin: { contents: css + '\n' + glyphs, loader: 'css' },
  target: 'es2022',
  minify: true,
  outfile: `${output}/browser.bundle.css`,
});
