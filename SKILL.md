---
name: source-bound-biological-pathways
description: Create and edit biological mechanism/pathway figures from supplied papers, workorders, data and original artwork. Preserve biological identities, relation semantics, compartment placement, data mappings, editable sources and real SVG/PDF/PNG exports.
---

# Source-bound biological pathways

Deliver the requested scientific figures and edited originals. Use actual source files as evidence; filenames, domain labels and familiar pathway knowledge cannot substitute for reading them. The scripts below are optional drawing/editing helpers, not scientific interpreters or a mandatory figure format.

## Read and cover the complete workorder

Read `/input/case.json`, its `task.md`, the real file tree, `artifacts/figure-workorder.json` when present, and `environment/resources.yaml`. Identify **every requested deliverable**, source/edit target, required entity/relationship/panel, data mapping, dimensions and export format. Preserve the input `case_id` and every original `output_contract` field and nesting.

Inspect actual source text, relevant PDF figure pages and captions, table cells and editable originals. Distinguish a requested reconstruction from an edit that must preserve existing artwork. Create a short deliverables checklist linked to source locations; an attractive mechanism panel does not complete a separate chart or editing task.

Work in `/app/work`; save outputs and `result.json` under `/app/output`. Locate helpers relative to this SKILL.md (usually `/skills/weekly-skill`). Save an honest partial result early. With 900 seconds / 64 requests, obtain usable drafts of **all required artifacts before optional embellishment**; leave time for actual rendering and correction. Reuse installed tools. If a helper cannot represent a valid source requirement, adapt native SVG/plotting/XML rather than changing the biology or abandoning the artifact.

## Keep scientific meaning explicit

For a mechanism, read [semantic rules](references/semantics.md). Build a compact content map: each entity has identity, kind (gene/protein/RNA/complex/family/etc.), state, compartment, source file/hash and page/figure/row; each relation has endpoints, type, direction, condition, certainty and source locator. List complex members. Reused labels do not establish identical entities. Transport connects instances of the same entity in different compartments.

Binding is not activation; modification is not automatically activation; association is not a demonstrated direct mechanism. Keep uncertain/indirect claims visibly qualified. Do not add an unstated step, loss of binding, complex dissociation or numerical value to make a tidy picture. If sources conflict, preserve the supported scope and record the conflict. Missing material, unresolved interpretation and execution failure are distinct statuses/limits.

Use source-supported biological structure where it explains the mechanism: membranes and receptors, molecular members, modification sites, binding states, nuclear entry. Contours are schematic, not atomic models or measured stoichiometry. Align comparable conditions and retain required branches/feedback. Explain shapes, arrows and color mappings; categorical color must not imply quantitative change.

## Choose the relevant authoring route

Read only the route needed for the current artifact. The supplied notation is a typed schematic, not certified SBGN. If another editable format or strict notation is required, use appropriate installed tooling and preserve that source format.

| Need | Helper and focused reference |
|---|---|
| Molecular composition, states, compartments, spatial mechanism | `bioscene.py`; [cartoon schema](references/bioscene.md) |
| Typed pathway/network, branches/feedback, numeric node colors | `pathway.py`; [network schema](references/interface.md) |
| Existing SVG label/style/attribute edit | `svg_edit.py`; [editing](references/editing-and-charts.md) |
| Supplied bar/line/scatter/heatmap/precomputed box data | `chart.py`; [charts](references/editing-and-charts.md) |

For a new figure, write a source-bound spec using the appropriate synthetic example as an **interface example only**. Helpers produce editable SVG, real PDF/PNG, portable spec, source snapshots, content map and export records. Commands:

```bash
python <skill>/scripts/bioscene.py /app/work/scene.json --out /app/output/mechanism
python <skill>/scripts/audit_bioscene.py /app/output/mechanism
# Or, for a network:
python <skill>/scripts/pathway.py /app/work/pathway.json --out /app/output/pathway
python <skill>/scripts/audit_pathway.py /app/output/pathway
```

Helpers use physical font checks (default 7 pt, adapt to the workorder). Correct crowded geometry and route edges clearly; do not drop required content to pass a check. For numerical mappings, retain original values, units, groups, replicates, uncertainties and scale/legend correspondence. Do not invent statistics or convert SD to SEM.

For an existing SVG, inspect the original rendering and structure, preserve its bytes/hash, and edit only the requested targets. Labels may have no IDs:

```bash
python <skill>/scripts/svg_edit.py /input/original.svg --inspect
python <skill>/scripts/svg_edit.py /input/original.svg /app/work/edits.json --out /app/output/edited
```

The patch uses a source hash, exact ID **or unique XPath**, expected old value, reason and source locator. It preserves untargeted XML and renders before/after. For geometry/layout changes outside helper scope, carefully edit the native source and retain a scoped diff. Keep PPTX/draw.io/GPML/SBGN originals editable when requested; a screenshot or SVG derivative alone is insufficient. A raster annotation/reconstruction must be identified honestly.

## Review the actual deliverables and finish

Use [figure review](references/paper-figure-review.md) as needed for spatial/visual design. Compare the final saved diagram with the relevant source figure/caption, when supplied; another mechanism's appearance cannot justify changing the source claims. Inspect the **actual PNG and rendered PDF** at target size and enlarged: biological placement/contact, relation direction and markers, modifications, parallel branches, labels, legend/data, font substitution, clipping, crossings and full content coverage. Correct and re-export. An automated audit checks mechanics, not scientific truth.

Reopen source/map/data to verify key values and relations. For editing tasks, inspect the real before/after diff and confirm the original and unrelated content are preserved. Editable sources must retain separate text and vector objects; when an editability demonstration is requested, change a label in a copy and re-export. Record actual review observations, corrections, source locators and unresolved limits in a concise `review.json`; agent review is not human confirmation.

Fill `result.json` in the original contract structure with real artifact paths, evidence/content maps, export checks, status and exceptions. Verify referenced files exist and every requested artifact has its required formats. Then run:

```bash
python <skill>/scripts/check_contract.py /input/case.json /app/output/result.json --report /app/output/contract-check.json
```

The contract checker verifies fields/schema only. Do not claim completion when artifacts are missing, science is contradictory or rendering was not inspected. Retain useful partial files on failure. Report measured export facts only (RGB is not CMYK certification). Do not fabricate benchmark gains, official traces or human approval. Installation, examples and limitations: [README](README.md); attribution: [method sources](references/method-sources.md).
