---
name: localize-games
description: Prepare a game for many languages with keyed strings, plural and gender handling, font fallback, flexible layout, voice timing and in-context review. Use when text overflows buttons in German, Chinese shows empty boxes, sentences are glued together from fragments, a Turkish or German system breaks saves, or translators lack context. Not for websites; see internationalize-frontend-with-icu-messages.
license: MIT
metadata:
  subcategory: production
  technologies: unity, unreal engine, godot, any
  stage: implement
  level: mid
  environment: any
  tools: pseudo-localisation, translation platform
  outputs: string tables, font setup, pseudo-locale build, language test plan
  related: internationalize-frontend-with-icu-messages, support-rtl-layouts, build-game-hud-and-menus, render-text-with-sdf-fonts, implement-data-driven-game-content
  version: '1.0'
  provenance: original
---

# Localize games

End state: any language can be added without a programmer, every string has been seen in its real place by a speaker, and the game runs properly on a computer set to that locale.

## Workflow

1. **Extract everything**: UI, item names, subtitles, textures with writing, button prompts, error dialogs, store page, achievements. Search for literals in code and scenes, and fail CI on new ones.
2. **Use stable keys with context**, not the English text. Provide speaker, listener's gender, tone, maximum length and a screenshot. "Fire" as a bare string becomes a flame in half of the languages.
3. **Write whole sentences with named placeholders.** Never build `"You found " + count + " " + item`. Word order, case and gender vary.
4. **Handle plurals through CLDR categories.** English has two, Polish and Russian have four and Arabic has six. Use Unity Smart Strings, Unreal's `FText::Format` with plural arguments, or an ICU library.
5. **Run a pseudo-locale from the first week**: accents, about 40% longer text, and brackets around every string. Missing brackets reveal fragments and hard-coded text, clipped ones show layout faults. Very short labels need more room, often twice the width.
6. **Set up fonts by script** with fallback chains. Generate CJK atlases from the characters *in use* plus dynamic fallback for player names, since a full set runs to tens of thousands of glyphs.
7. **Lock text before the final round**, and track later edits as changed keys so that stale translations are flagged.
8. **Do linguistic testing in the game**, not in a spreadsheet, with a debug overlay that shows the key.

## Script-specific traps

- **Chinese and Japanese share code points** but not glyph shapes. A Japanese font used for Simplified Chinese looks wrong to every reader. Choose the font by language, not by the presence of a glyph.
- **Japanese, Chinese and Thai have no spaces between words.** Line breaks need rules (no closing punctuation at the start of a line) or a dictionary for Thai.
- **Arabic and Hebrew** need shaping as well as reversed order. TextMeshPro's right-to-left option only reverses the characters; Arabic letters stay unjoined without extra shaping. Mirror the layout too, but not media controls or numerals.
- **Uppercasing in code** breaks German ß and Turkish i. Ask for uppercase text from translators, or leave case alone.

## The computer's locale, not the game's

- C# `float.Parse("1.5")` under a German culture gives 15. Use the invariant culture for saves, config and network data.
- `"quit".ToUpper()` is `QUİT` on a Turkish system, so lookups by enum or key fail for Turkish players alone. Use `ToUpperInvariant` or ordinal comparison.
- User folders contain non-Latin characters. Test a Windows account named in Cyrillic or Chinese.

## Pitfalls

- **Spanish and Portuguese as single languages.** Latin American and European variants differ enough for players to complain; Steam lists `spanish` and `latam` separately, likewise `schinese` and `tchinese`.
- **Subtitles timed to English audio.** Dubbed lines often run longer; let timing follow the voice file of the selected language.
- **Flags as language icons.** Write each language's name in that language.
- **Machine translation shipped unreviewed** tends to fail on item names and jokes first, and reviewers quote exactly these.

## Verify

- Play the entire pseudo-locale build and capture every screen. No untranslated, clipped or overlapping text.
- Report missing glyphs at runtime with string key and code point; the count is zero for all shipped languages.
- Start the game with the operating system set to Turkish, German and Arabic, then save and load.
- A native speaker plays for two hours in each language and files notes with screenshots.

## References

- [CLDR plural rules](https://cldr.unicode.org/index/cldr-spec/plural-rules)
- [Unity pseudo-localisation](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/Pseudo-Localization.html)
- [Unreal localisation overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/localization-overview-for-unreal-engine)
- [Steam supported languages](https://partner.steamgames.com/doc/store/localization/languages)
