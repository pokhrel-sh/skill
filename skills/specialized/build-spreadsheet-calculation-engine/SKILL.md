---
name: build-spreadsheet-calculation-engine
description: Build a formula engine with parsing, dependency tracking, incremental recalculation, cycles, spills and Excel-compatible semantics. Use when recalculation touches every cell, a whole-column reference explodes the dependency graph, imported workbooks give different numbers from Excel, or circular references hang. Not for generating workbook files or general expression languages; see design-external-domain-specific-languages.
license: MIT
metadata:
  subcategory: engines-and-science
  technologies: any
  stage: implement
  level: senior
  environment: any
  tools: excel or libreoffice as reference
  outputs: formula parser, dependency graph, recalculation scheduler, compatibility suite
  related: build-rules-engines, build-recursive-descent-and-pratt-parsers, build-computational-notebooks, handle-money-and-decimal-arithmetic, build-collaborative-editing-backend
  version: '1.0'
  provenance: original
---

# Build a spreadsheet calculation engine

End state: editing a cell recomputes only cells whose inputs changed, each once and in dependency order, with results that match a reference workbook corpus.

## Workflow

1. **Store formulas in relative form.** `=A1*2` filled down 100,000 rows is one parsed formula with relative offsets plus a list of positions. This shrinks memory and makes copy and fill trivial.
2. **Parse with Excel's precedence**, including its oddities: unary minus binds tighter than `^`, so `=-2^2` is 4, while `^` is left-associative, so `=2^3^2` is 64. Range, union and intersection are operators too.
3. **Keep range dependencies as ranges.** `SUM(A:A)` is one edge from a rectangle, not 1,048,576 edges. Find the dependents of a changed cell with an interval tree or R-tree over rectangles.
4. **Recalculate in two phases**: mark dependents dirty by traversal, then evaluate on demand. A cell that meets a dirty precedent evaluates that first. Use an explicit stack, because chains of 100,000 cells overflow recursion.
5. **Cut off early.** If a recomputed value equals the old one, do not dirty its dependents further.
6. **Treat volatile functions separately**: `NOW`, `RAND`, `OFFSET` and `INDIRECT` recalculate on every pass, together with everything downstream. For the last two, dependencies are known only at evaluation; record them at run time and replace the previous set.
7. **Detect cycles** with a three-state mark (unvisited, in progress, done). Report the full loop to the user. Offer iteration only as an explicit setting with a maximum count and change, as Excel does with 100 and 0.001.
8. **Support spilling.** A dynamic array formula owns a rectangle. If a non-empty cell blocks it, return `#SPILL!`; clearing the blocker must dirty the anchor.

## Semantics that decide compatibility

- Empty cells act as 0 or `""` by context. `SUM` ignores text in ranges, whereas `+` coerces it or yields `#VALUE!`.
- Errors are values and propagate, except through `IFERROR`, `AGGREGATE` and similar.
- `IF` evaluates only the chosen branch; dependencies still include both.
- String comparison ignores case. `VLOOKUP` defaults to approximate match on sorted data, which is the source of many wrong answers.
- Dates are serial numbers in which 1900 is wrongly a leap year. Some workbooks use the 1904 system.
- Excel displays 15 significant digits and may snap results very near zero to zero after subtraction. Exact binary comparison with its output will fail; compare with a relative tolerance.

## Pitfalls

- Inserting a row rewrites references in all formulas, names, charts and conditional formats. With absolute addresses stored in each cell, this becomes the slowest operation in the product.
- Function names and separators are localised in the interface but stored in English in files.
- `ROUND` rounds half away from zero, unlike banker's rounding in many languages.
- Exporting user text that begins with `=`, `+`, `-` or `@` to CSV allows formula injection in the recipient's spreadsheet.
- Parallel evaluation needs levels of the graph; run-time dependencies break them, so fall back to one thread for these cells.

## Verify

- Property test: after random edits, incremental results equal a complete recalculation from scratch.
- Count evaluations per edit; a leaf edit in a million-cell sheet touches only its dependents.
- Run a corpus of real workbooks and compare with the cached values stored in the files.
- A chain of 200,000 cells and a full-column sum both finish without stack or memory failure.

## References

- [Excel recalculation](https://learn.microsoft.com/en-us/office/client-developer/excel/excel-recalculation)
- [OpenFormula specification](https://docs.oasis-open.org/office/OpenDocument/v1.3/os/part4-formula/OpenDocument-v1.3-os-part4-formula.html)
- [Excel specifications and limits](https://support.microsoft.com/en-us/office/excel-specifications-and-limits-1672b34d-7043-467e-8e27-269d656771c3)
