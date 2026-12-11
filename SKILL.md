---
name: source-bound-biological-pathways
description: Draw or edit biological mechanism and pathway figures from actual scientific sources, preserving entity identities, interaction semantics, compartments, traceable data, editable SVG, and checked PDF/PNG. Use for source-bound mechanism workorders, pathway annotation, or edits to existing scientific figures.
---

# Source-bound biological pathways

Produce the actual requested figures, not a plan, a diagram of this workflow, or a source quotation collage. Read the supplied material and interpret the biology yourself. The bundled scripts draw, preserve and check artifacts; they do not delegate to another model or decide scientific facts. Do not infer a paper's content from a domain label or filename.

## Read the real workorder

1. Read `/input/case.json`, the actual `task.md`, and `environment/resources.yaml` if present. Inspect the real file tree, `artifacts/figure-workorder.json`, primary papers, captions, data tables and editable originals. The case's output contract and requested edits override the examples/defaults here.
2. Preserve `case_id` and **all original `output_contract` fields and nesting**. Save an honest partial `/app/output/result.json` early, then update it with actual paths/checks. Work under `/app/work`; deliver actual artifacts under `/app/output`. Find this skill relative to the loaded SKILL.md, normally `/skills/weekly-skill`.
3. Identify what must be created versus edited, the scientific question, mandatory entities/edges/panels, dimensions, formats, and color/font requirements. Read text **and render relevant PDF pages**, including the cited figure/caption. Use OCR only as needed; mark uncertain transcription. Read actual table cells for numerical content. A source label is not a source.
4. Aim for an editable first artifact within roughly 300 seconds, first exports by 500 seconds, then scientific/visual checks and corrections. The actual budget is 64 model requests / 900 seconds. Do not spend it building optional GUI services or searching for hidden cases. Reuse installed dependencies; run `python <skill>/scripts/pathway.py --help` to check the interface.

## Make the biological meaning explicit

Read [semantic rules](references/semantics.md) before a mechanism task. Build a compact ledger of entities and relations from the original sources, with file/hash, page/figure/table/row locator and supported meaning. For each biological entity distinguish display label from species, gene/protein/RNA/complex/family, molecular state, compartment, and stable ID if actually known. Use separate glyph instances for the same molecule in different compartments; do not confuse them with different genes. Keep unknown identity/localization unresolved.

For each edge record source, target, relation type, conditions, directness and certainty. Binding is not activation; phosphorylation need not activate; increased abundance after an intervention does not prove direct binding or direction of causality. A conditional or indirect claim must remain visibly conditional/indirect. Never add a familiar pathway step absent from the source merely to connect the drawing. Omit unsupported claims and explain omissions, or draw a clearly marked uncertain relationship if the workorder requires it.

Choose a consistent notation. The provided renderer uses **typed mechanism schematics**, not certified SBGN. If strict SBGN is requested, use the appropriate PD/AF language and a real validator/native SBGN tool; do not relabel this simplified output as compliant. A process/reaction view should show substrate, process, product, and regulator separately. For a high-level mechanism, keep modification labels distinct from activation arrows and explain all symbols in the legend.

## Create or edit

### New mechanism/pathway

Choose the form that explains this source: use `bioscene.py` for molecular composition, binding states and spatial cartoons; use `pathway.py` for typed networks or numeric node-color mappings. Use existing native artwork for an edit. Do not force a large network or quantitative model into a molecular cartoon. Read only the relevant [cartoon interface](references/bioscene.md) or [network interface](references/interface.md), then write a source-bound JSON specification. Use deliberate coordinates, upstream-to-downstream ordering and separate routes for feedback/parallel edges. Fix layout errors rather than removing required biology.

Read [paper-figure review](references/paper-figure-review.md). For networks prefer `style:"publication"`; both modes support an explicit physical minimum text size (local default 7 pt, subject to the workorder). Use `compound` for drugs/xenobiotics, not `metabolite` merely to fit the vocabulary. In cartoons compose actual editable members, use motif positions and state markers only when supported, and keep comparable conditions aligned. Curved edges and the separate region layer help explain feedback and localization. Contours are schematic; a bean shape or two lobes do not establish a solved structure or stoichiometry. Do not invent binding, dissociation or localization from spatial proximity. Specialized tissue/organ structures still require adapted native vector authoring and source review.

```bash
python <skill>/scripts/bioscene.py /app/work/scene.json --out /app/output/figure03
python <skill>/scripts/audit_bioscene.py /app/output/figure03
```

The cartoon audit reopens actual saved elements and checks text size, provenance, markers and sampled curve/text conflicts. It does not certify biological truth, molecular geometry, every contour contact or every overlap. Check the real image for detached arrows, apparent binding changes, layered objects and ambiguous state symbols. A compact panel may share molecular machinery across compartments only with an explicit scope note; never remove a required branch or numerical result just to increase density. Keep full source/scope in `caption.md` and a concise visual legend inside the figure. For typed networks:

```bash
python <skill>/scripts/pathway.py /app/work/pathway.json --out /app/output/figure03
python <skill>/scripts/audit_pathway.py /app/output/figure03
python <skill>/scripts/figure_quality.py /app/output/figure03 --min-pt 7
```

The script creates `figure.svg`, real `figure.pdf`/`figure.png`, an actual PDF preview when Poppler is available, source snapshots, a replayable spec, `content-map.json`, `change-record.json` and measured export checks. Nodes, edges, states, labels and legend are separately editable. Numeric node colors are read from a real table and use the same scale as the legend. The helper supports small/medium mechanisms; for unusual layouts or larger networks adapt native SVG while preserving the same source and validation records.

### Existing artwork / source-preserving edits

Start with the **actual original**, not a recreated lookalike. Inspect its rendered appearance and XML/native structure. Preserve its exact original bytes and SHA256. Keep unrelated entities, geometry, layers, definitions, IDs, styles and data. For exact SVG label/style/attribute edits:

```bash
python <skill>/scripts/svg_edit.py /input/original.svg /app/work/edits.json --out /app/output/edited
```

The patch requires a source hash, exact element IDs, expected old values, a reason and source locator. See [editing](references/editing-and-charts.md). It renders both original and edited artifacts and verifies untargeted XML elements. Preserve and update existing evidence maps when scientific meaning changes. This helper does not infer how geometry must change after a longer label: inspect the new image and correct clipping. For an edit outside its supported scope use careful XML/native editing with an equally explicit diff; do not abandon the task just because a helper cannot apply a change.

If the source is PPTX/draw.io/GPML/SBGN, preserve that editable original with appropriate installed tooling, not just an SVG derivative. For a raster-only source, retain it and identify annotations/reconstruction honestly; embedded screenshots do not make the underlying biology editable. Do not claim unchanged objects or human approval without evidence.

### Data charts requested by the actual case

Read [charts](references/editing-and-charts.md). Use `chart.py` for supplied bar, line, scatter, heatmap or precomputed box data. It keeps editable text/vector marks, source rows, values, mapping, uncertainty definitions and real exports. For existing plots, prefer scoped edits to the original. For unsupported plots use available native plotting tools with the same evidence requirements. Preserve units, group identity, scale, replicates and supplied uncertainties; do not invent raw data, derive a new statistical conclusion, recompute p-values, or convert SD into SEM. A source-preserving change must retain original data.

## Inspect and finish the actual artifacts

Mechanical checks are necessary but **do not establish scientific correctness**. Review final saved output in two passes:

- Compare each mandatory entity, state, relationship, sign, direction, condition and localization with the primary evidence and workorder. Check parallel branches/feedback and unresolved contradictions. Reopen actual data cells and compare values, units, groups, legend ranges and error definitions. Record source locators and exceptions.
- View the real exported PNG and PDF-rendered preview, at delivery size and enlarged. Check arrowheads/T-bars, routed endpoints, ambiguous crossings, compartment boundaries, legend consistency, text, font substitution, missing glyphs, cropping and all panels. Correct and re-export. Export reports contain measured pixels, DPI, physical dimensions and PDF fonts; RGB is not CMYK/ICC certification. If Poppler is absent, render the real PDF with another installed renderer and record which one.
- Compare the saved diagram with a relevant actual biological paper figure and caption, preferably the supplied source. Examine entity/state completeness, spatial organization, main result prominence, density, biological glyphs, legend and target-size readability. Record concrete strengths, gaps and changes. Tools/notation comparisons cannot replace this artifact comparison. Do not imply equivalent evidence, blind reviewer ratings or measured superiority from one local example.

Demonstrate editability by changing a label in a **copy**, re-exporting it and checking untouched content; retain the approved final figure. Store a short `review.json` with reviewed source locations, observed visual findings, corrections, actual status and unresolved limits. Agent review is not human confirmation. Preserve useful partial artifacts if any part fails, distinguishing `missing_material`, `uncertain_interpretation`, and `execution_failure`.

Populate `/app/output/result.json` with all original contract fields, real artifact paths, content/evidence map, export checks, sources, uncertainties and change records in the structure the case requests. Check referenced paths exist, reopen JSON, and run:

```bash
python <skill>/scripts/check_contract.py /input/case.json /app/output/result.json --report /app/output/contract-check.json
```

Do not report completion with missing required formats, unexplained scientific contradictions, or unchecked rendering. The example is synthetic and not an official answer. The platform performs the three-case baseline comparison; do not invent gains, benchmark scores, runtime traces, or source versions. See [README](README.md) for installation, replay and limitations and [method sources](references/method-sources.md) for attribution.
