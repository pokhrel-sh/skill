---
name: build-hand-written-lexer
description: Write a fast, lossless lexer by hand with exact source positions, Unicode identifiers, nested string interpolation and recoverable error tokens. Use when error columns are off for tabs or emoji, ranges like 1..2 lex as floats, generics break on >>, interpolated strings confuse the parser, or lexing dominates compile time. Not for grammar rules; see build-recursive-descent-and-pratt-parsers.
license: MIT
metadata:
  subcategory: frontend
  technologies: any, rust, c++, unicode
  stage: implement
  level: mid
  environment: any
  tools: fuzzer, profiler
  outputs: lexer, token definitions, position mapping, token tests
  related: build-recursive-descent-and-pratt-parsers, implement-parser-error-recovery, choose-parser-generators, build-language-server, fuzz-test-parsers-and-apis
  version: '1.0'
  provenance: original
---

# Build a hand-written lexer

End state: every input, valid or not, becomes a token sequence whose text concatenates back to the original bytes, with positions that editors agree with.

## Workflow

1. **Make the token small**: a kind plus a byte offset. The length follows from the next token's start. Two parallel arrays (kinds, `u32` offsets) keep the parser in cache, and capping files at 4 GiB is a fair price.
2. **Store offsets only.** Build a table of line starts once and binary-search it when a diagnostic is printed. Counting lines while scanning slows every file for the benefit of the few with errors.
3. **Write one function**, `next(input, pos) -> (kind, length)`, with a switch on the first byte. Keep whitespace and comments as tokens and let the parser skip them, so that formatters and editors can use the same lexer.
4. **Apply longest match for operators**, except where the grammar needs less: emit `>` tokens with a "joined to next" flag rather than `>>`, and let the parser combine them.
5. **Look up keywords after scanning an identifier**, by length and then a perfect hash or match. Contextual keywords stay identifiers, and the parser compares their text.
6. **Handle numbers explicitly.** A `.` belongs to the number only if a digit follows, which settles `1..2` and `1.max()`. Scan the entire run of alphanumerics, then report `0b12` or `12abc` as one malformed number instead of two tokens.
7. **Return error tokens, never exceptions.** An unterminated string ends at the newline, or the rest of the file becomes one string and one error hides all others.

## Decisions

- **Interpolated strings**: keep a stack of modes. Push at `${`, count braces inside, pop at the matching `}`. A regular expression cannot do this once nesting is allowed. The stack is then part of the state needed to restart in the middle of a file.
- **Identifiers**: use the `XID_Start` and `XID_Continue` properties, compare in NFC, and warn on mixed scripts and bidirectional control characters. The latter allow source that reads differently from what it does.
- **Indentation-sensitive syntax**: emit indent and dedent tokens from a stack of columns, suspend it inside brackets, and reject inconsistent tab and space mixtures rather than assigning tabs a width.
- **Sentinel or bounds checks**: a NUL byte after the buffer removes an end check per character. Still compare the position with the length, since a NUL can occur in the file.

## Pitfalls

- **Three meanings of column**: bytes, code points and UTF-16 units. LSP uses UTF-16 unless client and server negotiate otherwise. Convert at the edge.
- **CRLF and a byte order mark** produce off-by-one columns on Windows files only. Skip the mark but retain its length in the offsets.
- **Negative literals.** Lexing `-1` as one token breaks `a-1`. Let the parser fold it, with a special case for the minimum integer, whose positive half does not fit.
- **Decoding escapes in the lexer** loses the original spelling. Validate there, decode later.
- **Regular expression literals** in JavaScript-like languages depend on the previous token. The parser must tell the lexer which one it expects.

## Verify

- For each file in a corpus, the concatenated token texts equal the input.
- Fuzz with arbitrary bytes: it terminates, always advances by at least one byte, and never splits a UTF-8 sequence.
- Golden tests cover `1..2`, `1.e3`, `a>>=b`, `"${"${x}"}"`, an unterminated string at end of file, and a lone `\r`.
- An emoji before an error on the same line places the caret correctly in the terminal and in the editor.
- Measure throughput in MB/s on real source, separately from parsing.

## References

- [Unicode identifiers, UAX #31](https://www.unicode.org/reports/tr31/)
- [Unicode source code handling, UTS #55](https://www.unicode.org/reports/tr55/)
- [Python lexical analysis, for indentation handling](https://docs.python.org/3/reference/lexical_analysis.html)
