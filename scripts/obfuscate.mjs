// SheetFeather batch obfuscator (CSP-safe: no eval / new Function). Deliberately does NOT use eval/new Function.
// Usage: node obfuscate.mjs plan.json
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(here, 'package.json'));
let JavaScriptObfuscator;
try {
  JavaScriptObfuscator = require('javascript-obfuscator');
} catch (e) {
  console.error('javascript-obfuscator not found. Run: cd scripts && npm install');
  console.error(String(e && e.message || e));
  process.exit(2);
}

const planPath = process.argv[2];
if (!planPath) {
  console.error('usage: node obfuscate.mjs <plan.json>');
  process.exit(2);
}
const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));
let failed = 0;
for (const job of plan.jobs) {
  const t0 = Date.now();
  try {
    const src = fs.readFileSync(job.input, 'utf8');
    const res = JavaScriptObfuscator.obfuscate(src, job.options);
    const code = res.getObfuscatedCode();
    fs.writeFileSync(job.output, code, 'utf8');
    const rec = {
      ...job.meta,
      ms: Date.now() - t0,
      inBytes: Buffer.byteLength(src, 'utf8'),
      outBytes: Buffer.byteLength(code, 'utf8'),
    };
    console.log(JSON.stringify(rec));
  } catch (e) {
    failed += 1;
    console.error(JSON.stringify({ ...job.meta, error: String(e && e.stack || e).slice(0, 800) }));
  }
}
if (failed) process.exit(1);
