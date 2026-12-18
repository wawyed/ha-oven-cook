# Oven Cook

A Home Assistant integration (`custom_components/oven_cook/`, Python) that follows an oven's power use through preheat and cooking stages, with its own Lovelace card (TypeScript and Lit in `src/`, built to `custom_components/oven_cook/frontend/oven-cook-card.js`, served by the integration).

@docs/contributing.md

## Before you finish a change

- Card: `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`; commit the source with the rebuilt card file.
- Integration: `pytest` (Linux or WSL, Python 3.14, `pip install -r requirements-test.txt`). Data stored by an earlier version must still load after an upgrade: test with the old stored shape.
- Do not raise the version unless asked. When raised, `package.json` and `custom_components/oven_cook/manifest.json` change together (`tests/card/release.test.ts` checks this) and `CHANGELOG.md` gets a `## <version>` section.

## Behaviour to keep

- Plans are stored joined with plus (`10+10`), never commas.
- The preheat notification has no `tag`.

## Writing

- User-facing text (CHANGELOG, README, docs, notifications, card wording) is for people cooking: plain words, what changes for them.
- Examples use invented data, never a real house.
