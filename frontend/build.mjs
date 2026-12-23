import {build, transform} from "esbuild";
import {readFile, writeFile} from "node:fs/promises";

const result = await build({
  entryPoints: ["query-editor.js"],
  bundle: true,
  format: "iife",
  globalName: "CWM_QUERY_EDITOR",
  target: "es2022",
  minify: true,
  legalComments: "eof",
  outfile: "../site/query-editor.bundle.js",
  metafile: true,
});
const packages = new Set(Object.keys(result.metafile.inputs)
  .map(path => path.match(/^node_modules\/((?:@[^/]+\/)?[^/]+)\//)?.[1])
  .filter(Boolean));
const notices = await Promise.all([...packages].sort().map(async name => {
  const license = await readFile(`node_modules/${name}/LICENSE`, "utf8");
  return `--- ${name} ---\n\n${license.trim()}\n`;
}));
await writeFile("../site/query-editor.licenses.txt", notices.join("\n"));

// These scripts expose the same APIs to Node (CLI) and the browser. Concatenate
// in browser execution order and minify without rewriting their module format.
for (const [loader, files] of [
  ["js", ["identity.js", "expression.js", "query.js", "query-export.js", "search-ui.js", "views.js", "app.js"]],
  ["css", ["style.css", "home.css"]],
]) {
  const sources = await Promise.all(files.map(file => readFile(`../site/${file}`, "utf8")));
  const {code} = await transform(sources.join("\n"), {loader, target: "es2022", minify: true});
  await writeFile(`../site/browser.bundle.${loader}`, code);
}
