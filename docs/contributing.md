# Contributing

Issues and pull requests are welcome.

## Card

```bash
npm ci
npm test
npm run lint
npm run typecheck
npm run build
node preview/serve.mjs   # http://localhost:8766/preview/
```

Commit the built `custom_components/oven_cook/frontend/oven-cook-card.js` with the source.

## Integration

Needs Linux (or WSL) and Python 3.14.

```bash
pip install -r requirements-test.txt
pytest
```

## Releasing

Raise the version in `package.json` and `custom_components/oven_cook/manifest.json` together. A push to `main`
with a higher version publishes a release once validation passes.

Add a `## <version>` section to `CHANGELOG.md` for it: that text becomes the release notes, which people read in the
update window. Write what changes for someone using it, not which files changed. The release fails without it.
