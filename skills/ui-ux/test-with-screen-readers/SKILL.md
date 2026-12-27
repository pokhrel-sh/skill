---
name: test-with-screen-readers
description: Run a scripted screen reader pass with NVDA, VoiceOver, JAWS or TalkBack on real tasks, using the commands their users rely on, and log what was announced against what was needed. Use when a scanner is clean but blind users report problems, when a live region stays silent, when a custom widget says "clickable" or "group", or before release of a new component. Not for writing the names; see write-accessible-names-and-alt-text.
license: MIT
metadata:
  subcategory: accessibility
  technologies: nvda, voiceover, jaws, talkback, aria
  stage: test
  level: mid
  environment: windows, macos, ios, android
  tools: nvda, voiceover, talkback
  outputs: test script, announcement log, defects
  related: audit-wcag-2-2-conformance, write-accessible-names-and-alt-text, design-keyboard-interaction-models, automate-accessibility-checks, implement-mobile-accessibility
  version: '1.0'
  provenance: original
---

# Test with screen readers

End state: for each task there is a log of keys pressed, words heard and whether a listener who cannot see the screen could continue.

## Decisions

- **Start with NVDA and Chrome on Windows**: free, widely used and strict about markup. A virtual machine is enough.
- **Add VoiceOver with Safari on iPhone** for anything used on phones, since touch exploration finds different defects from a desktop.
- **Add JAWS with Chrome** for workplace or public-sector products. It headed the browser pairings in WebAIM's survey 11, whose sample is self-selected.
- **VoiceOver on macOS** is handy for developers, but less representative of desktop use. Always pair it with Safari.
- **TalkBack with Chrome** if Android matters.

## Workflow

1. **Write tasks and expected announcements first.** For each control: name, role, state, value, and position if it is part of a set. Without this you will accept whatever you hear.
2. **Learn the minimum commands**:

   | | NVDA | VoiceOver on macOS |
   |---|---|---|
   | Start or stop | Ctrl+Alt+N, NVDA+Q | Cmd+F5 |
   | Next item | Down | VO+Right (VO is Ctrl+Option) |
   | Next heading | H | VO+Cmd+H |
   | Next form field | F | VO+Cmd+J |
   | List of headings, links, landmarks | NVDA+F7 | VO+U |
   | Stop speech | Ctrl | Ctrl |
   | Switch browse and focus mode | NVDA+Space | none; interact with VO+Shift+Down |

3. **Turn on the text log**: NVDA menu, Tools, Speech Viewer. On macOS the caption panel shows the speech. Copy the text into the report instead of paraphrasing it.
4. **Explore as users do**: page title, headings list, landmarks, then the task. Do not start by tabbing; static text is skipped that way.
5. **Do the task with the screen covered.** Note the point where you had to peek.
6. **Exercise change**: errors, loading, results count, dialog open and close, removed items.
7. **Repeat in the second pairing** before filing a bug, to separate your markup from a quirk of one product.

## Pitfalls

- **Mode confusion.** In browse mode letters are commands, and in focus mode they reach the page. A shortcut that "does nothing" may have been taken by the screen reader, and arrow keys only reach your widget if its role triggers focus mode.
- **Live region added together with its text** often stays silent. Put the empty `role="status"` element in the page at load, then change its content.
- **Repeating an identical message** is not announced, because nothing changed. Vary or clear it first.
- **Two sources for one message**, for example focus moved to an alert that is also live, produce doubled speech.
- **ARIA tree inspected instead of listening.** Playwright's `ariaSnapshot()` is good for regression checks but does not show timing, verbosity or mode.
- **Fixing one product's phrasing** with hidden text usually worsens another. Wording differs by design; missing information is the defect.
- **Virtual machine key clashes**: map the NVDA key to Caps Lock if the host lacks Insert.

## Verify

- The log answers for each control: what is it, what is it called, what state is it in, what happened after I acted?
- Every status change is spoken once, within about two seconds, and without interrupting typing.
- The headings list alone gives a usable outline of the page.
- Closing a dialog is followed by the name of the element that opened it.
- Where possible, one daily screen reader user repeats the key task. Developers' commands are not their habits.

## References

- [WebAIM: Using NVDA to evaluate web accessibility](https://webaim.org/articles/nvda/)
- [WebAIM: Using VoiceOver to evaluate web accessibility](https://webaim.org/articles/voiceover/)
- [WebAIM: Screen reader user survey 11](https://webaim.org/projects/screenreadersurvey11/)
