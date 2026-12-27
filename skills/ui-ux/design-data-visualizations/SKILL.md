---
name: design-data-visualizations
description: Choose and refine charts for product interfaces and reports, matching form to question, setting honest axes, labelling directly and keeping them readable without colour. Use when a chart misleads or needs explaining, when a pie has twelve slices, when a line chart exaggerates a change, or when series are indistinguishable. Not for page composition; see design-dashboards-for-decisions. Not for research figures; see visualize-scientific-data.
license: MIT
metadata:
  subcategory: components
  technologies: svg, any
  stage: design
  level: mid
  environment: any
  tools: charting library, browser devtools
  outputs: chart specification, accessible alternative, rendered captures
  related: design-dashboards-for-decisions, visualize-scientific-data, build-accessible-color-system, write-accessible-names-and-alt-text, design-data-tables
  version: '1.0'
  provenance: original
---

# Design data visualizations

End state: the title states the finding, the chart makes it visible without a legend hunt, and the same facts are available as text or a table.

## Decisions

| Question | Form | Switch when |
|---|---|---|
| Which is bigger? | Horizontal bars, sorted | Over 20 items: top 10 plus "other", or a table |
| How did it change? | Line | Fewer than 5 points: bars or a sentence |
| Before against after, many items | Slope or dumbbell chart | Exact values matter: table with a delta column |
| Share of a whole | One stacked bar, or a pie of 2-3 slices | Shares are close or changing: grouped bars |
| How is it distributed? | Histogram, box plot | Under 30 values: draw every dot |
| Are two things related? | Scatter | Heavy overlap: transparency, hexbin |
| Many series over time | Small multiples with a shared scale | One series is the story: highlight it and grey the rest |

## Workflow

1. **Write the sentence the chart should prove.** Use it as the title: "Referral overtook paid search in June", not "Signups by channel".
2. **Choose from the table**, then sketch with real data, including its gaps and outliers.
3. **Set the axes deliberately.** Bars start at zero because length carries the value. Lines may start elsewhere if the range is visible in the labels. Use a log scale for growth rates or data that spans over two orders of magnitude, and say so.
4. **Label directly** at line ends or on bars; keep a legend only when labels would collide.
5. **Use colour for one purpose.** Up to about six categorical hues, ordered data in one hue by lightness, diverging only when there is a meaningful midpoint.
6. **Add the reference that gives meaning**: target line, launch date, normal range.
7. **Remove** heavy gridlines, frames, redundant tick labels, shadows, 3D.
8. **Provide the alternative**: a one-sentence summary as the accessible name and a data table beneath or behind a toggle.

## Pitfalls

- **Library defaults decide your baseline.** Chart.js line charts fit the data range unless `beginAtZero` is set, whereas its bar charts start at zero. Changing chart type can therefore change the apparent size of the effect. Set the domain explicitly.
- **Missing data drawn as zero, or bridged by a line.** Break the line, and mark the gap.
- **Dual y-axes** invent crossings that depend only on scaling. Use two stacked panels that share the x-axis.
- **Smoothed curves overshoot**, showing values that never occurred, including negatives. Use straight segments or a monotone interpolation.
- **Stacked areas** let you read only the bottom band and the total. Others inherit the wobble beneath them.
- **Area or bubble encoding by radius** exaggerates quadratically. Scale the area.
- **Cumulative charts always rise.** They hide a stall; show the rate.
- **Rainbow scales** create edges where data has none, and reverse in greyscale.

## Verify

- Cover the title and ask someone what the chart says. If they name something else, change the form or the title.
- View in greyscale and with deuteranopia emulation: series are still separable. Marks needed for understanding reach 3:1 against the background (WCAG 1.4.11).
- Recalculate three plotted values from raw data, including one endpoint.
- Capture at the smallest supported width with the longest labels; ticks do not collide and nothing is cut off.
- Test with empty data, one point, all equal values, and a negative.

## References

- [WAI: Complex images tutorial](https://www.w3.org/WAI/tutorials/images/complex/)
- [Chart.js: Linear axis](https://www.chartjs.org/docs/latest/axes/cartesian/linear.html)
- [WCAG 2.2: Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)
