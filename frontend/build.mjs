import { build } from 'esbuild';
import { readFile, writeFile } from 'node:fs/promises';

const root = import.meta.dirname;
const result = await build({
  absWorkingDir: root,
  entryPoints: ['../site/app.js'],
  bundle: true,
  format: 'iife',
  target: 'es2022',
  minify: true,
  legalComments: 'eof',
  outfile: '../site/browser.bundle.js',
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
await writeFile(`${root}/../site/query-editor.licenses.txt`, notices.join('\n'));

await build({
  absWorkingDir: root,
  stdin: { contents: await readFile(root + '/../site/style.css', 'utf8'), loader: 'css' },
  target: 'es2022',
  minify: true,
  outfile: '../site/browser.bundle.css',
});
