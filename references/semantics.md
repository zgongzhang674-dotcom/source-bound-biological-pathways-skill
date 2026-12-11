# Scientific decisions before drawing

Record an evidence ledger with `element_id`, `claim`, `source`, `locator`, `conditions`, `certainty`. A PDF locator is a real page/figure/panel, not the line number of an arbitrary text extraction. Numerical bindings identify sheet/record/column and units. An extraction from a PDF should retain both the extracted table and its upstream paper locator. A hash proves a version, not the truth of a claim.

## Entities

- Keep supplied spelling and species; resolve aliases only with evidence. HGNC guidance is for human genes, not a rule to uppercase every organism's names. Gene/RNA symbols are commonly italicized and protein symbols upright, subject to the actual requested journal convention.
- Distinguish gene, mRNA, protein, molecular state, complex, family and cell type. A family such as ERK is not automatically one member; a complex is not a list of alternative genes. Record members/stoichiometry only if known.
- Separate biological identity (`entity`) from drawing instance (`id`): cytosolic E and nuclear E can share identity and have different glyph IDs. A transport edge should connect the same identity/type in distinct compartments. State transitions can likewise use separate instances when needed.
- Put membrane-bound receptors across the specified membrane strip; do not put them entirely inside the nucleus. Do not infer location merely because another node needs room. If localization is missing, label an unspecified region or omit unsupported location.

## Relationships

| Source claim | Depiction and guard |
|---|---|
| Stimulates/inhibits activity | Arrow / T-bar with endpoint at target; record direction and context. |
| Associates/correlates | Undirected line explicitly labeled association; no invented sign. |
| Binds | Undirected labeled binding line, or an explicit complex-formation process if substrates/products are given. Binding alone is not activation. |
| Phosphorylates/dephosphorylates/ubiquitinates | Labeled directed modification; show known state/site separately. Do not equate phosphorylation with activation or ubiquitination with degradation without evidence. |
| Recruits | Labeled recruitment relation; distinguish from physical transport of the same molecule. |
| Translocates/transports | Same biological identity, different compartment instances, directional arrow across the boundary. A gene expression increase is not transport. |
| Catalyzes a reaction | Catalyst-to-process modulation, not catalyst converted into substrate/product. |
| Produces/consumes | Process-to-product / substrate-to-process; preserve known reaction/stoichiometric meaning. |
| Indirect or unresolved | Explicit label plus dashed line; describe uncertainty in the record. Unknown direction must not be silently replaced with an arrow. |

Conditional findings stay conditional (cell type, stimulus, dose, time, genotype). Opposite effects in different contexts may need separate panels, not one averaged or contradictory edge. A negative result does not prove absence of a mechanism. Knockdown/rescue supports only the inference justified by the experiment; it does not by itself establish direct molecular binding.

## Layout and legend

Place primary flow left-to-right or receptor-to-cytosol-to-nucleus, then branches and feedback lanes. Keep arrows outside unrelated nodes and labels. Crossing lines without a junction marker must not look like a shared reaction; reroute ambiguous intersections. Retain all mandatory content using additional space/panels if needed. A compartment in a schematic is a localization statement; if showing only symbolic grouping, say so.

Use the same convention in the actual graph and legend. The helper's shapes are simple typed glyphs, with kind labels and italic gene/RNA text; it does not claim full SBGN syntax. Colors are either decoration explicitly explained as such or a declared data encoding. Missing values are NA/gray, never zero. Preserve a fixed domain between compared panels; do not silently autoscale every condition. Quantitative line widths or sizes need explicit data bindings and a legend; the bundled renderer keeps these fixed.

After rendering, trace every required path visually and compare with evidence. Mechanical semantic checks cannot determine whether a cited paper really supports the interpretation.
