# Source-bound Biological Pathways v1.3.0

This version focuses on completing the full workorder, nested output-contract validation and exact editing of original SVG labels without IDs. Optional cartoons add source-supported single-pass/seven-pass receptors anchored to membranes, explicit contour ports and visible complex boundaries. Typed networks, data mappings, actual exports and original-source preservation remain available. Local paper figures guide development; no official score improvement or measured Agent gain is asserted.

A native Agent Skill for evidence-grounded biological diagrams and careful edits. The Agent reads actual scientific sources; deterministic Python helpers produce editable SVG and actual PDF/PNG. No external model API, network service, author-specific absolute paths, or hidden-case answers are required.

## Install and invoke

Place this directory in the Agent's skill folder; the contest installs it as `/skills/weekly-skill`. Load `SKILL.md` with the actual workorder. Python 3.10+ and the packages in `requirements.txt` are required. Prefer compatible preinstalled versions; if missing, run `python -m pip install -r <skill>/requirements.txt`. CairoSVG needs Cairo; Linux packages `libcairo2`, `libfontconfig1`, `poppler-utils` and an installed font such as DejaVu Sans/Noto Sans CJK are suitable. On Linux the exporter exposes installed Matplotlib DejaVu font faces to Fontconfig so Latin italics remain real editable text and render correctly. Font registration errors are recorded; CJK/other script typography still needs visual review. Poppler is used only to rasterize the actual PDF for inspection. Check actual platform resources rather than assuming this local setup.

Synthetic example (not official scientific data or an official case answer):

```bash
python scripts/pathway.py examples/pathway.json --out /tmp/bio-example
python scripts/audit_pathway.py /tmp/bio-example
python scripts/pathway.py /tmp/bio-example/spec.json --out /tmp/bio-example-replayed
python scripts/bioscene.py examples/bioscene.json --out /tmp/bio-scene
python scripts/audit_bioscene.py /tmp/bio-scene
```

Illustrative successful console output is `Built 6 entities and 6 relations; source/visual review remains required`. The real run produces `figure.svg`, `figure.pdf`, `figure.png`, `pdf-preview.png` when Poppler is present, source snapshots, normalized spec, evidence/change records and export/audit reports. Open the actual previews and examine every claim. This example deliberately uses invented entities and supplied toy measurements to demonstrate the interface, not to make a biological claim.

For actual input use `/input/case.json`, `task.md`, the real `artifacts/figure-workorder.json`, source PDFs/data/original files. Work under `/app/work`; final deliverables go under `/app/output`. Keep all original result contract fields. Full command/schema details are in [the network interface](references/interface.md), [molecular cartoons](references/bioscene.md), [semantics](references/semantics.md) and [editing/charts](references/editing-and-charts.md).

## Reproducibility and failure handling

`spec.json` plus its `sources/` can replay a new diagram. SVG text and separate entities/relations/layers can be edited in Inkscape or another SVG editor; JSON is an additional replayable source. `svg_edit.py` checks exact source hashes and old values and preserves before/after copies. Runtime source files and binary exports are artifacts, not part of this text-only Skill submission.

Scripts return exit 2 with a specific error for missing sources, ambiguous data keys, unsupported semantics, clipping/overlap, bad compartment/transport assertions, malformed edits or export failures. `--svg-only` preserves partial editable work if export dependencies are unavailable. Do not mark a partial result as completed. The final result must distinguish missing input, uncertain science and execution failure.

Limitations: the system does not infer truth from citation strings, resolve every alias, optimize dense graphs, certify SBGN, convert every native diagram format, or certify CMYK/ICC publication compliance. Its intentional coordinates are chosen by the Agent from evidence. Chart helpers plot provided values; their source map does not replace independent data checks. Font embedding and successful export do not establish visual or scientific quality. Actual-image inspection is mandatory.

Maintenance: network interface 1.x and cartoon interface 1.3; changes should retain example replay, source fingerprints, endpoint/legend consistency, exact-edit preservation, negative tests and target-format inspection. The synthetic examples contain no published-paper answer or hidden test material. Method references and reuse boundaries are in [method-sources](references/method-sources.md).
