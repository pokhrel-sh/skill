---
name: design-map-styles-and-cartography
description: Design readable vector map styles with zoom-dependent detail, label priority, accessible colour ramps and honest thematic classes. Use when labels collide or disappear, a choropleth misleads, lines are hairline at one zoom and blobs at another, or a MapLibre style fails with a "zoom" expression error.
license: MIT
metadata:
  subcategory: maps
  technologies: maplibre, maputnik, svg
  stage: design
  level: mid
  environment: browser
  tools: maputnik, gl-style-validate
  outputs: style JSON, legend, zoom-by-zoom review sheet
  related: build-maplibre-applications, build-vector-tiles-with-tippecanoe, serve-maps-with-pmtiles, analyze-spatial-clusters-and-statistics
  version: '1.0'
  provenance: original
---

# Design map styles and cartography

End state: a reader can name the map's subject within seconds at every zoom, colours survive colour-vision deficiency and greyscale, and the legend matches the paint rules.

## Workflow

1. **Write the hierarchy** as an ordered list: subject data, then labels needed to locate it, then roads and water as context. Desaturate the context until the subject wins.
2. **Order layers deliberately.** Insert thematic fills below the first symbol layer, so place names stay on top: pass that layer's id as the second argument of `addLayer`.
3. **Budget by zoom.** For each of z4, z8, z12 and z16, list the visible classes. Hide with `minzoom`, not zero opacity, which still costs layout and tile parsing.
4. **Scale widths with the ground.** Exponential base 2 keeps a line at a constant ground width; a lower base such as 1.2 to 1.5 suits symbolic roads.

   ```json
   {
     "id": "road-major",
     "type": "line",
     "source": "base",
     "source-layer": "roads",
     "minzoom": 7,
     "layout": {"line-cap": "round", "line-join": "round"},
     "paint": {
       "line-color": "#c9c4bb",
       "line-width": ["interpolate", ["exponential", 1.4], ["zoom"], 7, 0.6, 18, 18]
     }
   }
   ```

5. **Rank labels** with `symbol-sort-key` (lower values are placed first) and give point labels options with `text-variable-anchor`.
6. **Validate** with `gl-style-validate style.json` from `@maplibre/maplibre-gl-style-spec`, then review screenshots at fixed places and zooms.

## Decisions

| Data | Encoding |
|---|---|
| Rates or densities by area | Choropleth, sequential ramp |
| Counts by area | Proportional symbols; a count choropleth mostly maps polygon size |
| Values around a meaningful midpoint | Diverging ramp centred on that value, not on the mean |
| Skewed values | Quantile or natural-breaks classes, with break values in the legend |
| Small multiples or time series | The same fixed breaks on every map |

Five to seven classes is about the limit that people can match back to a legend on a map.

## Pitfalls

- **`["zoom"]` may appear only as input to a top-level `interpolate` or `step`.** To combine it with data, put the data expression inside the stops, not around them.
- **Labels missing with no console message** are normally collisions or absent glyphs. Toggle `map.showCollisionBoxes`, then look for 404s on the `glyphs` URL: the font stack name must exist on that server.
- **`fill-outline-color` is always one pixel wide.** Use a separate line layer for borders.
- **Dashed or semi-transparent borders drawn twice** look darker, because each polygon carries its own copy. Tile a deduplicated boundary line layer.
- **RGB interpolation goes muddy between distant hues.** Use `interpolate-hcl` or `interpolate-lab` for data ramps.
- **Labels at tile edges are cut** when the source buffer is smaller than the text. That is a tile build problem, not a style one.
- **Web Mercator magnifies high latitudes**, so Greenland and Alaska dominate world choropleths. Use an equal-area static map, or symbols.
- **"No data" shown as the lowest class** is a factual error. Give it a neutral, separately labelled colour.

## Verify

- Simulate deuteranopia and greyscale in the browser rendering tools; classes next to each other must stay distinguishable.
- Check text contrast against the busiest background it crosses, with halo, in light and dark versions.
- Compare images in CI at six fixed viewports, including a dense city and an empty rural area.
- Ask someone unfamiliar to read one value from the map using only the legend.

## References

- [MapLibre style specification: expressions](https://maplibre.org/maplibre-style-spec/expressions/)
- [MapLibre style specification: symbol layers](https://maplibre.org/maplibre-style-spec/layers/#symbol)
- [ColorBrewer](https://colorbrewer2.org/)
