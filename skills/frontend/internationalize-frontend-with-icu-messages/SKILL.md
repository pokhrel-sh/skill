---
name: internationalize-frontend-with-icu-messages
description: Extract UI text into ICU MessageFormat messages with correct plurals, selection, dates, numbers and rich text, and a translation pipeline that fails safely. Use when strings are concatenated, plurals only handle one and many, translators cannot reorder words, a missing translation shows a raw key, or German text overflows buttons.
license: MIT
metadata:
  subcategory: quality
  technologies: icu-messageformat, formatjs, next-intl, javascript
  stage: implement
  level: mid
  environment: browser
  tools: formatjs cli, playwright
  outputs: message catalogues, extraction pipeline, pseudo-locale checks
  related: support-rtl-layouts, handle-time-zones-and-calendars-correctly, debug-hydration-mismatches, localize-games, implement-technical-seo-for-spas
  version: '1.0'
  provenance: original
---

# Internationalize a frontend with ICU messages

End state: translators receive complete sentences with context, each locale chooses its own plural forms, and a build fails on missing or malformed messages rather than showing keys to users.

## Workflow

1. **Turn fragments into whole messages.** Include the entire sentence with its variables, links and markup:

   ```text
   {count, plural,
     =0 {No files selected}
     one {# file selected by <b>{name}</b>}
     other {# files selected by <b>{name}</b>}
   }
   ```

2. **Write only the source language's categories.** English has `one` and `other`; translators add `few` and `many` for Polish or all six for Arabic. `other` is mandatory everywhere.
3. **Give each message a description** ("Button. Archives a chat."). A bare "Archive" could be a noun or a verb.
4. **Extract and compile in CI:**

   ```bash
   npx formatjs extract 'src/**/*.{ts,tsx}' --ignore '**/*.d.ts' --out-file lang/en.json \
     --id-interpolation-pattern '[sha512:contenthash:base64:6]'
   npx formatjs compile lang/fr.json --ast --out-file compiled/fr.json
   npx formatjs compile lang/en.json --ast --out-file compiled/en-XA.json --pseudo-locale en-XA
   ```

   Compiling to an AST lets production drop the parser.
5. **Format values with `Intl`** through the library, always passing an explicit time zone on the server.
6. **Resolve the locale** from the URL, then a saved choice, then `Accept-Language`. Load just that catalogue.
7. **Define fallback**: regional to base language to source, with a report for each miss.

## Pitfalls

- **`one` does not mean 1.** In Russian it covers 21 and 31; in French it covers 0. Use `=1` for wording such as "your only file", never in place of `one`.
- **A straight apostrophe is ICU's escape character.** `'{name}'` prints the braces literally. Use a typographic apostrophe, or double it.
- **Uppercasing in code breaks languages**: Turkish `i`, German `ß`. Leave casing to CSS with a correct `lang`, or to the translator.
- **Sorting with `<`** misplaces accented letters. Use `Intl.Collator`.
- **Reusing one message in several places** because the English matches fails with grammatical gender and case.
- **Number and currency spaces are non-breaking** in many locales, and vary between ICU versions, so server and browser text or snapshot tests may differ in invisible characters.
- **Currency depends on the price, not the locale.** Never convert by switching the symbol.
- **Lists**: "A, B and C" needs `Intl.ListFormat`.

## Verify

- Run the app in the pseudo-locale. Any plain English on screen is unextracted, and clipped text shows where German or Finnish will overflow.
- Render each plural message for 0, 1, 2, 5, 21 and 1.5 in English, Polish and Arabic.
- Delete one key from a catalogue: CI fails, and at runtime the fallback language appears.
- Switch language on a page with half-completed input. The input is kept and `<html lang>` changes.
- Capture key screens per locale and look at buttons, tables and navigation for wrapping.

## References

- [ICU: formatting messages](https://unicode-org.github.io/icu/userguide/format_parse/messages/)
- [CLDR plural rules](https://www.unicode.org/cldr/charts/latest/supplemental/language_plural_rules.html)
- [FormatJS CLI](https://formatjs.github.io/docs/tooling/cli)
- [Intl.PluralRules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/PluralRules)
