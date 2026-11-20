# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

TSConstructor2 is a browser-only, univariate time-series class construction and experimentation tool. Users select source samples and intervals, build an ordered recipe of edits/components, vary that recipe along controlled axes, and export generated candidates with their provenance. It is implemented in JavaScript with Vue 3 and Vite; there is no backend and no TypeScript or lint script.

Runtime: Node.js 18+ (Node.js 20 recommended). Data is served statically from `public/data/`; do not open `index.html` directly.

## Setup and development

```bash
npm ci
npm run dev                 # http://localhost:5174
npm run dev -- --port 5175  # alternate port
npm run build
npm run preview
```

Useful browser entry points:

- `?ds=wafer`, `?ds=ecg`, or `?ds=nppad` selects the dataset.
- `?seed=1` builds the complete Wafer demonstration after loading; without it, the workspace starts empty.
- `window.__t2` exposes the store API for controlled browser walkthroughs.

Data URLs are root-relative (`/data/...`). A GitHub Pages subpath deployment requires both Vite `base` configuration and corresponding data-path changes.

## Tests and validation

Run the complete Node test suite (15 tests at the time of writing):

```bash
node --test scripts/
```

Run individual suites or one named test:

```bash
npm run test:structures
npm run test:structure-matching
node --test scripts/nppad-data.test.mjs
node --test scripts/nppad-store.test.mjs
node --test --test-name-pattern="平台检测可被适配为统一实例" scripts/structure-adapter.test.mjs
```

Validate the packaged NPPAD construction data and held-out isolation:

```bash
python3 scripts/nppad/validation.py --root public/data/nppad
```

## Offline evaluation

These are end-to-end evaluations over the full Wafer test set, not fast unit tests:

```bash
npm run test:wafer
npm run test:wafer -- --train scripts/wafer_test/<export>.json
npm run test:wafer:suite
```

The default Wafer run reports both full-training and normal-class-only results. Custom mode trains on the original non-rare samples plus all exported candidates, excluding the original rare-class samples; all modes test on all 6,164 `Wafer_TEST` rows. The suite runs every JSON export in `scripts/wafer_test/`. The 1NN metric is Euclidean distance on raw values, without normalization or resampling.

NPPAD preprocessing and held-out evaluation require the original external NPPAD dataset, which is not included here:

```bash
python3 scripts/nppad/preprocess.py --data-root <NPPAD_ROOT> --out public/data/nppad
python3 scripts/nppad/validation.py --root public/data/nppad
python3 scripts/nppad/evaluate-heldout.py \
  --candidate <export.json> --data-root <NPPAD_ROOT> \
  --out artifacts/nppad-heldout-eval.json
```

Run held-out evaluation only after freezing the recipe/candidates; its results must not feed back into construction.

## Architecture and data flow

### Entry, session state, and UI

`src/main.js` loads the selected dataset, optionally seeds the demo, and mounts `App.vue`. `src/store.js` is the central session model and public action API; components call it rather than maintaining independent task state. `src/ui.js` contains only transient display state (phase, dialogs, drawers), separate from construction state.

The UI has a left exploration/review column and a persistent right editing/generation column. `App.vue` composes the panels; it does not contain the engine logic. Changing the target is a session boundary that clears refs, recipe, regions, candidates, and undo history. NPPAD variable switching instead preserves sample/ref/target identities but clears value-dependent edits, candidates, and undo history; request tokens prevent stale data or embedding results from replacing the current variable.

Large sample arrays and indexes (`rawValues`, `sampleIndex`, caches) live outside Vue's reactive proxy in `store.js`. Use `valuesOf`, `sampleOf`, and related accessors instead of moving these arrays into reactive state.

### Dataset adapters

`src/data/datasets.js` registers Wafer, ECG5000, and NPPAD. The common dataset shape is `{ length, samples, classes }`, with samples containing stable IDs, classes, and equally long `values` arrays.

- `src/data/loader.js` parses UCR text (`class value...`) and requires at least two classes.
- `src/data/nppad/` loads the manifest, variable dictionary, and only the selected variable JSON. Its adapter permits the single `LOCA` class, validates the time/value contract, and adds variable/severity/time metadata.
- NPPAD currently exposes P and TAVG as independent 301-point univariate workspaces on the 0–3000 second, 10-second grid. Do not concatenate variables or silently interpolate/resample them.

### Recipe execution and generation

The main path is:

```text
adapters → store.dataset + non-reactive raw values
  → target + refs (base/segment/texture) + regions + ordered steps
  → resolveStepTargets → runRecipe
  → instantiateSteps per candidate seed → runRecipe + optional residual injection
  → candidates/batches → JSON export
```

`src/engine/recipe.js` supports `component`, `deform`, `warp`, `erase`, `shift`, `scale`, `transplant`, and `texture` steps. `runRecipe` returns final values plus per-step `stages` and per-point `contribs`; failed operations retain the previous values and record a failed stage rather than silently changing semantics. Generation varies source, donor, parameter, position, and width according to each step's `vary` flags and the session axes. Candidates retain their instantiated steps, seeds, source IDs, and difference tags for reproducibility and provenance.

All random behavior uses the `mulberry32` seed chain in `engine/ops.js`. Preserve deterministic output for identical inputs/settings/seeds. Recipe, variation, and detector spec-version constants document serialized or behavioral contracts; update the relevant version when changing those contracts, especially detector rules/default parameters.

### Structure targets

`engine/structures.js` is the dataset-independent geometric detector. `structureAdapter.js` applies sensitivity presets and normalizes detector output into editable instances. `structureMatching.js` resolves region, named-structure, and custom-template targets before recipe execution, so `applyStep` only handles numeric operations.

Named/custom matching can fail or be ambiguous. In that case the step remains failed and keeps prior values; do not silently fall back to absolute coordinates. Steps sharing a target also share accumulated shift offset, allowing later operations to follow an earlier shift.

### Embeddings

PCA runs on the main thread. t-SNE/UMAP run in `workers/embed.worker.js` after PCA pre-reduction, keeping computation off the UI thread. `makeKnnTransform` projects new/working points into the frozen session basis; changing methods explicitly recomputes or reuses a cached basis. Preserve the request-sequence guards when changing asynchronous loading or projection code.

## Data and research invariants

- The browser exposes UCR **TRAIN** data only. `Wafer_TEST.txt` is exclusively for offline evaluation; never add it to the dataset registry or construction UI.
- NPPAD construction data contains only severities 1–44 and 56–100 (89 samples). Held-out severities 45–55 must never enter `public/data/nppad`, browser state, or construction decisions.
- NPPAD severity is metadata, not a class label. Target severity 50 is a researcher-defined construction goal, not a candidate's certified simulated severity. Preserve source severities, variable/unit/time mapping, and preprocessing version in exports.
- Preserve original NPPAD units and values; do not apply hidden z-scoring or merge Dose data into the Operation adapter.
- Distinguish measured data facts, researcher interpretation, and actual expert feedback in research documents. Do not claim expert validation or completed case studies without corresponding evidence.

## Documentation authority

`docs/system-comprehensive-guide.md` is the canonical current system overview. NPPAD implementation details are governed by `docs/research/nppad-data-contract.md` and the related research/case-study documents. Files under `docs/archive/` and old review/meeting documents are historical context, not current requirements.
