import { build } from "esbuild";
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const res = await build({
  entryPoints: [path.join(import.meta.dirname, "app.ts")],
  bundle: true,
  minify: true,
  format: "esm",
  write: false,
  target: ["es2022"],
});

const js = res.outputFiles[0].text;
const tpl = fs.readFileSync(path.join(import.meta.dirname, "template.html"), "utf8");
const outHtml = tpl.replace("/*__INLINE_BUNDLE__*/", () => js);

const distDir = path.join(root, "dist");
fs.mkdirSync(distDir, { recursive: true });
const outPath = path.join(distDir, "app.html");
fs.writeFileSync(outPath, outHtml, "utf8");
console.log(`[BUILD] Bundled single-file MCP App -> ${outPath} (${(outHtml.length / 1024).toFixed(1)} KB, zero external scripts)`);
