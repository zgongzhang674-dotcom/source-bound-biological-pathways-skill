# Source-preserving edits and source-bound charts

## SVG patch

Read and render the real input first. Calculate its SHA256 and inspect actual IDs. A text operation targets a **leaf text/tspan**. For generated diagrams this is e.g. `label-receptor-line-1`, not its parent `label-receptor`. Preserve original text/whitespace in the old-value precondition.

```json
{
  "source_sha256": "ACTUAL_SHA256_FROM_ORIGINAL_FILE",
  "operations": [
    {"id":"label-receptor-line-1","op":"text","old":"Receptor R","new":"R receptor","reason":"Requested label wording","source_locator":"workorder edit 1"}
  ]
}
```

This JSON is a template, not an actual edit or result. `attribute` operations use `attribute`, `old`, `new`; `style` operations use `property`, `old`, `new`. Use `old:null` for a genuinely absent attribute/property. The helper refuses stale hashes/values and duplicate IDs. It retains `original.svg`, exact patch, before/after exports and changed element paths. It does not verify arbitrary CSS filters, `<use>` appearance, biological meaning, or label fit. For CSS inheritance inspect the actual computed appearance; an attribute can be overridden by a style rule. Geometry changes require updated source maps and explicit data checks. Re-render the final result and retain the original source's old map separately.

When actual labels have no IDs, run `svg_edit.py original.svg --inspect`. It reports the source hash and each existing leaf label's exact XPath, text and attributes without modifying the file. Use `"xpath":"THE_REPORTED_PATH"` instead of `id` in an operation (exactly one selector). If the path uses namespace prefixes, copy the inspection's `namespaces` mapping into the patch. The XPath must resolve to exactly one existing element. The same source-hash/old-value preconditions and untargeted-element checks apply; do not add IDs or rebuild artwork merely to edit one label.

For native Office/draw.io/SBGN/GPML originals, use available native tooling and preserve original package/graph relationships. Render the actual final document. Raster reconstruction must be described as reconstruction, with approximations, not a fully editable original.

## Charts from actual supplied values

```bash
python <skill>/scripts/chart.py /app/work/chart.json --out /app/output/chart
```

Spec top level: `sources:[{id,path,...}]`, `panels:[...]`, optional `width_mm`, `height_mm`, `dpi`, `font_size`, `font_family`, `columns`, `title`. Sources use CSV/TSV, XLSX with explicit sheet when ambiguous, or a JSON array of row objects. Actual sources are snapshotted. PDF-extracted tables need upstream paper/page/table/cell references in `upstream_evidence`.

Each panel has `id`, `kind`, `source`, `x` and `y` field names, `xlabel`, `ylabel` including actual units, and optional `title`, `group`, `colors` mapping category to color, `order` for categorical x, `ylim`, `yscale`. No automatic aggregation or statistical inference occurs. Data values are not inferred from images when a table exists.

- `bar`: one supplied value per category/group; zero baseline, no logarithmic bars. Duplicate category/group values require explicit scientific aggregation outside this helper or a different plot; never overlap replicates.
- `line`: unique numeric x per group in source order; `sort_x:true` only when ordering x is scientifically justified. No silent interpolation. Series have distinct markers and colors.
- `scatter`: each supplied row becomes a point.
- `heatmap`: x/y categorical fields and `value`; `domain:[min,max]`, `cmap` and `color_label`. Duplicate or missing cells fail instead of inventing data. Cells remain vector paths; the colorbar must be checked too.
- `box`: x categorical and field names `q1`, `med`, `q3`, `whislo`, `whishi` for supplied summaries. No invented fliers; explicitly say when raw observations/outliers were unavailable. Requires one supplied summary per category.

For bar/line/scatter, `error` supplies a symmetric magnitude, or `error_low`/`error_high` supply actual interval endpoints. Include `error_definition` from the source. Preserve SD/SEM/CI and n exactly as specified; no new significance tests or labels. For uncommon chart forms, adapt native plotting rather than forcing the data into a wrong supported kind.

Review every source row/value and SVG mark; successful plotting is not a data audit. The generic chart content map preserves raw rows and numeric encodings. It has no universal geometry auditor. Compare axes, error extents, legend colors, category order, labels, missingness and supplied significance against the original data. All source and preview requirements from SKILL.md apply.
