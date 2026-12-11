# Method sources and attribution

Consulted 2026-12-11. This package implements original small Python helpers and reuses this project's own source/export/edit utilities. It does not vendor code or artwork from the following biological tools.

| Source | Borrowed idea and boundary |
|---|---|
| [SBGN PD Level 1 Version 2.0](https://sbgn.github.io/downloads/specifications/pd_level1_version2.pdf) | Distinguish entities, molecular states, processes and regulation; consistent arrowheads and geometry rules. Our output is a labeled mechanism schematic, not certified SBGN or SBGN-ML. |
| [Newt tutorial](https://newteditor.org/tutorials.html) and [source](https://github.com/iVis-at-Bilkent/newt) | Compartment-aware diagrams, semantic checking and preservation of editable structure. We do not implement its full graph optimization, GUI or PD validator. |
| [GPML2021 documentation](https://pathvisio.org/documentation/Whats-New-GPML2021.html) | Stable element identity, molecular state, per-element citation/evidence references. Our sidecar JSON is not GPML and does not claim lossless GPML conversion. |
| [Escher, King et al. 2015](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1004321) | Source-bound data overlays, reusable SVG and map data. We do not infer fluxes or copy metabolic models. |
| [HGNC guidelines](https://www.genenames.org/about/guidelines/) and [FAQ](https://www.genenames.org/help/faq/) | Species-aware names, stable IDs when known, distinction between genes/RNAs and protein labels. Use the appropriate organism/journal convention. |
| [PaperVizAgent / PaperBanana](https://github.com/dwzhu-pku/PaperBanana) | Source/intent planning followed by actual-image critique. Its README and critic implementation were inspected in a local research checkout. No API or multi-agent inference pipeline is used; this task requires native reasoning rather than model-delegating helpers. No quantitative comparison is claimed. |

Runtime libraries retain their own licenses: Python, Matplotlib, NumPy, CairoSVG, lxml, Pillow, FontTools, pypdf, openpyxl and jsonschema; Poppler is optional for actual PDF rasterization. Install them through their normal distributions. No icons/fonts/biological artwork are bundled. The extra contribution is a compact source-to-entity/edge record combined with typed relationship rendering, a shared legend, reproducible actual-data colors, saved-SVG auditing and preconditioned source-preserving edits.

Public literature/tools are design references, not proof of this Skill's quality gain. Local tests are synthetic engineering checks. Platform fixed cases and native baseline/Skill comparisons determine official performance.

Additional visual-design reference, consulted 2026-12-12: [Nature conceptual-figure author guide](https://www.nature.com/documents/Nature_scientific_illustration_author_guide.pdf), especially the actual before/after chromosome-rearrangement illustration and symbol-definition examples on page 2. Applied principles are visual hierarchy, removing redundant marks, defining arrow meanings, and checking the saved figure rather than treating an export as sufficient. No Nature artwork, palette file or unpublished benchmark answer is bundled. Local Nrf2 and Wnt paper redraws are development evidence outside the Skill package, not runtime solutions.
