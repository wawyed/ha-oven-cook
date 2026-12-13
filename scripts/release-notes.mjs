// Prints the CHANGELOG.md section for package.json's version: the text of the release.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

/**
 * @param {string} version
 * @param {string} changelog the text of CHANGELOG.md, with a "## <version>" heading per release
 * @returns {string}
 */
export function releaseNotes(version, changelog) {
  const section = changelog.split(/^## /m).find((part) => part.split(/\r?\n/, 1)[0].trim() === version);
  const notes = section?.slice(section.indexOf('\n') + 1).trim();
  if (!notes) throw new Error(`CHANGELOG.md has no notes for ${version}`);
  return notes;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const file = (name) => readFileSync(new URL(`../${name}`, import.meta.url), 'utf8');
  console.log(releaseNotes(JSON.parse(file('package.json')).version, file('CHANGELOG.md')));
}
