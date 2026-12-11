// Prints "true" when package.json's version is higher than every v* release tag, else "false".
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const parse = (v) => /^v?(\d+)\.(\d+)\.(\d+)$/.exec(v)?.slice(1).map(Number);

const compare = (a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2];

/**
 * @param {string} version
 * @param {string[]} tags tags like v1.2.3; others are ignored
 * @returns {boolean}
 */
export function isNewer(version, tags) {
  const mine = parse(version);
  if (!mine) throw new Error(`not a version: ${version}`);
  return tags
    .map(parse)
    .filter(Boolean)
    .every((tag) => compare(mine, tag) > 0);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { version } = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'));
  const tags = execFileSync('git', ['tag'], { encoding: 'utf8' }).split(/\r?\n/);
  console.log(isNewer(version, tags));
}
