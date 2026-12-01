来源：<https://github.com/yang1266566556/prototypes/blob/main/skills/r-academic-plots/references/style-guide.md>

本文件是上述公开技能的风格说明副本，供本仓库出图时对照。不包含私人书稿、示例数据或本机路径。

# Style Guide

## Default visual language

- Background: white for PNG and transparent when requested for vector assembly.
- Typeface: `Arial` when available; otherwise the device `sans` family.
- Base size: 8-9 pt for single-column figures, 9-10 pt for wider figures.
- Axis and legend text: black or near-black, regular weight.
- Panel grid: absent by default; retain faint major grid lines only when numeric comparison benefits.
- Axes: thin black lines; remove ticks on heatmaps and other tile-based displays.
- Facets: unframed or lightly framed; use colored strips only when they encode a real grouping.
- Legend: right for tall figures, bottom for wide figures. Use a short data-unit title, not a sentence.

## Paired text variants

### Clean manuscript version

Do not add any of the following:

- main title or subtitle;
- caption, source line, or method note inside the graphic;
- prose explaining what the viewer should notice;
- decorative labels copied from a book example;
- redundant text such as `Figure`, `Heatmap`, or `Correlation analysis`;
- cell values in a dense heatmap.

The manuscript supplies the figure caption. The graphic supplies only the encodings needed to read the data.

### Annotated review version

Allow only factual context that remains useful outside the manuscript:

- a short descriptive title;
- a subtitle containing sample count, feature count, transformation, cohort, or time window;
- a single concise caption that explains the color or statistical encoding;
- a necessary threshold, reference line, or significance key.

Do not add interpretation that is not directly established by the plotted data. Use the same mapping, scales, ordering, and palette as the clean version. Add vertical canvas space rather than shrinking the data panel.

## Palettes

| Preset | Data role | Character |
| --- | --- | --- |
| `cassatt` | Continuous magnitude | Muted rose to blue-violet; closest to recurring book heatmaps |
| `hiroshige` | Continuous magnitude | Warm orange through pale yellow to deep blue |
| `rdbu` | Signed change, z-score, correlation | Blue-white-red diverging; always center on 0 or another meaningful reference |
| `bluegreen` | Nonnegative magnitude | Quiet sequential blue-green, color-vision friendly |
| `okabe-ito` | Discrete groups | Eight-category color-vision-friendly palette |

Use the definitions in `scripts/academic_plot_helpers.R` so colors do not drift between sessions.

## Export sizes

| Use | Width | Height | Notes |
| --- | ---: | ---: | --- |
| Single column | 85 mm | 60-100 mm | Prefer 8 pt base text |
| Double column | 178 mm | 90-140 mm | Prefer 9 pt base text |
| Wide expression heatmap | 178 mm | data-dependent | Calculate height from row count |
| Square correlation matrix | 120-150 mm | same as width | Use `coord_fixed()` |

Export PNG at 300 dpi for drafts and 600 dpi for final raster delivery. Prefer PDF for editable journal figures. Use `ragg::agg_png` when installed.

## Final visual check

Confirm that labels do not overlap, legends fit, colors have an interpretable order, no forbidden text remains in the clean version, annotated text is concise and factual, no cell is clipped, and both versions stay readable at intended publication width.
