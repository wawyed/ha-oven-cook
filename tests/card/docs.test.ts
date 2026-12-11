import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { parse } from 'yaml';
import { validate } from '../../src/config';

const read = (f: string) => readFileSync(f, 'utf8');
const DOCS = [
  'index',
  'installation',
  'configuration',
  'notifications',
  'actions',
  'examples',
  'contributing',
];
const files = ['README.md', ...DOCS.map((d) => `docs/${d}.md`)];

describe('documentation', () => {
  it('card examples are valid', () => {
    const examples = files.flatMap((file) =>
      [...read(file).matchAll(/```yaml\r?\n([\s\S]*?)```/g)]
        .map((m) => m[1])
        .filter((yaml) => yaml.includes('type: custom:oven-cook-card')),
    );
    expect(examples.length).toBeGreaterThanOrEqual(2);
    for (const yaml of examples) expect(() => validate(parse(yaml))).not.toThrow();
  });
  it('documents every setup field and action', () => {
    const strings = JSON.parse(read('custom_components/oven_cook/strings.json'));
    const configuration = read('docs/configuration.md');
    for (const label of Object.values(strings.config.step.user.data)) expect(configuration).toContain(label);
    const actions = read('docs/actions.md');
    for (const name of Object.keys(parse(read('custom_components/oven_cook/services.yaml'))))
      expect(actions).toContain(`oven_cook.${name}`);
  });
  it('the README says what it cannot be relied on for', () => {
    const readme = read('README.md');
    expect(readme).toContain("Don't rely on this to tell you the oven is off or that food is cooked");
    expect(readme).toMatch(/iPhone.*untested/);
    const links = [...readme.matchAll(/!\[[^\]]*\]\(([^)]+)\)/g)].map((m) => m[1]);
    expect(links.length).toBeGreaterThan(0);
    for (const link of links) expect(link).toMatch(/^https:\/\//);
  });
  it('nothing from the author’s house is in the repository', () => {
    const house = new RegExp(
      ['solar-generation', 's928', 'wawy3', '@gmail', 'C:[\\\\/]Users'].join('|'),
      'i',
    );
    const tracked = execFileSync('git', ['ls-files', '--cached', '--others', '--exclude-standard'], {
      encoding: 'utf8',
    })
      .split('\n')
      .filter(
        (f) => f && !/\.(png|jpg)$/.test(f) && f !== 'tests/card/docs.test.ts' && f !== 'package-lock.json',
      );
    expect(tracked.filter((f) => house.test(read(f)))).toEqual([]);
  });
});
