import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { isNewer } from '../../scripts/version-check.mjs';

const read = (f: string) => readFileSync(f, 'utf8');
const workflow = (name: string) => read(`.github/workflows/${name}.yml`);

describe('release', () => {
  it('has one version', () => {
    expect(JSON.parse(read('custom_components/oven_cook/manifest.json')).version).toBe(
      JSON.parse(read('package.json')).version,
    );
  });
  it('only a higher version is new', () => {
    expect(isNewer('1.0.1', ['v1.0.0', 'x'])).toBe(true);
    expect(isNewer('1.0.0', ['v1.0.0'])).toBe(false);
  });
  it('starts only after the validation of a push to main has passed, on that commit', () => {
    const release = workflow('release');
    expect(release).toContain(`workflows: [${/^name: (.+)$/m.exec(workflow('validate'))![1].trim()}]`);
    expect(release).not.toMatch(/^ {2}push:/m);
    expect(release).toContain("github.event.workflow_run.conclusion == 'success'");
    expect(release).toContain("github.event.workflow_run.event == 'push'");
    expect(release).toContain('ref: ${{ github.event.workflow_run.head_sha || github.sha }}');
    expect(release).toContain('target_commitish: ${{ github.event.workflow_run.head_sha || github.sha }}');
  });
  it('validates as an integration', () => {
    expect(workflow('validate')).toContain('category: integration');
    expect(workflow('validate')).toContain('home-assistant/actions/hassfest');
  });
});
