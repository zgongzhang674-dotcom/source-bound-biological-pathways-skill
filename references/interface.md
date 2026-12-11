# Mechanism JSON interface v1

Paths in a spec resolve relative to that spec. Every run snapshots actual sources and normalizes paths so `spec.json` can be replayed from its output folder. Use `examples/pathway.json` as a **synthetic interface example**, never as a hidden-case answer.

Required: `sources`, `nodes`. Include `edges` and `compartments` as needed. Use globally unique IDs starting with a letter and containing only letters, digits, dot, underscore or hyphen. SVG IDs get role prefixes, e.g. `node-kinase`, `edge-feedback`, `label-kinase-line-1`.

- `case_id`: actual input identifier. `title`, `caption`: source-bound scientific context and symbol explanations.
- `canvas`: `[width,height]` SVG viewBox units, default `[1200,850]`. `width_mm`, `height_mm`: physical export dimensions, default 180 × 127.5 mm; keep the same aspect ratio as canvas. `dpi`: default 300; use actual workorder value. `font_size`: viewBox units, default 22. `font_family`: optional installed font. Glyph coverage is checked.
- `sources`: list of `{id,path,version}`. For a CSV/TSV/XLSX/JSON data table optional `sheet`, `delimiter`, `encoding`, `key` use the shared reader. `version` records the actual version or `unspecified`.
- `evidence`: every node, edge and compartment needs a nonempty list of `{source,locator}`; optional short `claim`, `conditions`, `notes`. The helper verifies availability, not biological support.
- `compartments`: `{id,label,box:[left,top,width,height],kind:'region'|'membrane',evidence}`. Optional `parent` validates nesting. Membranes have `orientation:'horizontal'|'vertical'`. Put parents before children so layers draw correctly.
- `nodes`: `{id,label,kind,box,evidence}`. Kinds: protein, gene, rna, complex, family, metabolite, phenotype, process, cell, unknown. Optional `species`, `entity` (stable biological identity across glyph instances), `compartment`, `canonical_id`, `members`, `state`, `data_key`. Do not invent IDs/species/states to satisfy a schema. Labels automatically wrap; enlarge the box if the helper reports overflow. For a receptor set its membrane as `compartment` and span the strip.
- `edges`: `{id,from,to,type,evidence}`. Types: activation, inhibition, binding, association, phosphorylation, dephosphorylation, ubiquitination, recruitment, transport, transcription, translation, production, consumption, catalysis, unknown. Optional `label`, `directness:'direct'|'indirect'|'unspecified'`, `certainty:'supported'|'uncertain'`, `conditions`, `via:[[x,y],...]`, `label_at:[x,y]`. `label` is mandatory when context or target state would otherwise be misleading. The helper adds visible indirect/uncertain prefixes. Self-loops and reciprocal/parallel edges need explicit separate bends. Endpoints are clipped to glyph borders.
- `data_encoding`: optional `{source,key,field,domain:[min,max],colors:[...],label,unit}`. Node `data_key` matches a unique actual table row. Color interpolation is piecewise linear in RGB; use an appropriate perceptual palette and fixed scientifically meaningful domain. `unit` may be empty for dimensionless values. Out-of-range values fail unless `allow_clamp:true` is explicitly supplied and explained in the caption. Missing keys fail unless `missing_policy:'show_na'`; missing numeric cells are not imputed. All values remain in the content map. Node size/edge width have no numerical meaning.
- `legend_y`: optional top baseline; must sit below the whole graph with adequate space. The legend is generated from observed relation types and data encoding. Increase canvas and physical height together if it does not fit.

## Local v1.1 candidate additions

- `style:"publication"` removes redundant kind headers, uses larger secondary text, and draws explicit complex members as individually editable labeled chips. Default `typed` preserves the original style. Neither style is certified SBGN.
- `min_font_pt`: publication-mode physical minimum, default 7 pt. This is a local review threshold, not a journal standard. Match the actual workorder. Do not enlarge a fixed requested width to evade the check; increase text size, shorten only source-supported aliases or split panels.
- Node kind `compound` is available for supplied drugs/xenobiotics; it does not imply cellular metabolism.
- A complex's `members` is a list of source-supported display labels. No molecular geometry, stoichiometry or additional proteins are inferred. `member_colors` optionally maps those exact labels to categorical colors; explain the color meaning in the caption. Do not use this mechanism for quantitative data.
- Node `fill` can encode an explicitly explained category. It cannot coexist with that node's `data_key`; quantitative colors must still come from a real table and shared legend.
- Latin words/identifiers are kept whole. An overlong token or state fails with a request to enlarge the box or use an evidence-supported alias; identifiers are never silently truncated. CJK remains breakable between characters.
- `figure_quality.py` reopens saved SVG and reports actual text sizes and strict-interior crossings between unrelated polyline edges. It does not detect all overlaps, shared-endpoint crossings or biological mistakes. Review the actual output even when it passes.

Commands:

```bash
python /skills/weekly-skill/scripts/pathway.py /app/work/spec.json --out /app/output/mechanism
python /skills/weekly-skill/scripts/audit_pathway.py /app/output/mechanism
python /skills/weekly-skill/scripts/export_svg.py /app/output/mechanism/figure.svg --out /app/output/mechanism --dpi 300
```

`--svg-only` saves editable SVG and records when export dependencies are unavailable; this is partial if exports are required. All failures return exit 2 and a local failure record. Existing partial artifacts are not deleted. Fix the stated issue and rerun. `content-map.json` retains sources, labels, states, endpoints, legend, data values, font information and uncertainty; it is not the final case-specific result.json.

No automatic complex-graph optimization, full SBGN/GPML validator, biochemical truth checker, or universal font substitution is promised. Use native tools or adapt the source for a genuinely unsupported case, retaining evidence and actual rendering.
