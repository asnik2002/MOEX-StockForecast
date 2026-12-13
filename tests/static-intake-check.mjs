import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import vm from 'node:vm';

const appFile = process.env.APP_FILE;
if (!appFile) throw new Error('APP_FILE is required');
const html = readFileSync(appFile, 'utf8');
const expectedScripts = Number(process.env.EXPECTED_SCRIPT_COUNT || 0);
const expectedIds = Number(process.env.EXPECTED_ID_COUNT || 0);
const scriptRe = /<script\\b([^>]*)>([\\s\\S]*?)<\\/script\\s*>/gi;
const scripts = [...html.matchAll(scriptRe)];
if (expectedScripts && scripts.length !== expectedScripts) throw new Error(`Expected ${expectedScripts} script blocks, got ${scripts.length}`);
for (let i = 0; i < scripts.length; i++) {
  const attrs = scripts[i][1], code = scripts[i][2];
  if (/\\bsrc\\s*=\\s*["']https?:/i.test(attrs)) throw new Error('External script dependency found');
  if (/\\btype\\s*=\\s*["'](?:application\\/json|application\\/ld\\+json)/i.test(attrs)) continue;
  new vm.Script(code, { filename: `${appFile}#inline-${i + 1}` });
}
const externalScripts = [...html.matchAll(/<script\\b[^>]*\\bsrc\\s*=\\s*["']([^"']+)/gi)].map(x => x[1]).filter(x => /^https?:|^\\/\\//i.test(x));
const externalStyles = [...html.matchAll(/<link\\b[^>]*\\bhref\\s*=\\s*["']([^"']+)/gi)].map(x => x[1]).filter(x => /^https?:|^\\/\\//i.test(x));
if (externalScripts.length || externalStyles.length) throw new Error(`External assets found: scripts=${externalScripts.length}, styles=${externalStyles.length}`);
const cspTag = html.match(/<meta\\b(?=[^>]*http-equiv\\s*=\\s*["']Content-Security-Policy["'])[^>]*>/i);
if (cspTag) {
  const cspContent = cspTag[0].match(/\\bcontent\\s*=\\s*(["'])(.*?)\\1/i)?.[2] || '';
  const scriptSrc = cspContent.match(/(?:^|;)\\s*script-src\\s+([^;]+)/i)?.[1] || '';
  const allowedHashes = [...scriptSrc.matchAll(/'sha256-([^']+)'/g)].map(x => x[1]);
  if (allowedHashes.length) {
    for (let i = 0; i < scripts.length; i++) {
      if (/\\btype\\s*=\\s*["'](?:application\\/json|application\\/ld\\+json)/i.test(scripts[i][1])) continue;
      const hash = createHash('sha256').update(scripts[i][2], 'utf8').digest('base64');
      if (!allowedHashes.includes(hash)) throw new Error(`Inline script ${i + 1} is not covered by CSP hash`);
    }
    if (/unsafe-inline/i.test(scriptSrc)) throw new Error('script-src contains unsafe-inline');
  }
}
const withoutScripts = html.replace(scriptRe, '');
const tags = [...withoutScripts.matchAll(/<[a-zA-Z][^>]*>/g)].map(x => x[0]);
const ids = [];
for (const tag of tags) { const m = tag.match(/\\bid\\s*=\\s*(["'])(.*?)\\1/i); if (m) ids.push(m[2]); }
const unique = new Set(ids);
if (ids.length !== unique.size) throw new Error(`Duplicate DOM IDs: ${ids.length - unique.size}`);
if (expectedIds && unique.size !== expectedIds) throw new Error(`Expected ${expectedIds} DOM IDs, got ${unique.size}`);
console.log(JSON.stringify({status:'PASS',appFile,scriptBlocks:scripts.length,domIds:unique.size,externalScripts:externalScripts.length,externalStyles:externalStyles.length,cspHashGate:!!cspTag}));
