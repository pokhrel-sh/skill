---
name: synthesize-user-interviews
description: Turn interview transcripts into evidence-backed themes and product decisions, with every quote traceable to a person and line. Use when there is a folder of transcripts or call notes, when asked to "summarize the interviews", when a summary contains quotes nobody can locate, or when one loud customer is steering the roadmap. Not for observing people operate an interface; see run-lightweight-usability-tests.
license: MIT
metadata:
  subcategory: research
  technologies: any
  stage: discover
  level: mid
  environment: any
  tools: transcripts, spreadsheet
  outputs: coded excerpts table, theme list, opportunity statements
  related: run-lightweight-usability-tests, map-user-journeys-and-task-flows, turn-vague-requests-into-testable-requirements
  version: '1.0'
  provenance: original
---

# Synthesize user interviews

End state: a table where each claim leads to excerpts, each excerpt to a participant and position in a transcript, and disconfirming evidence sits beside the claim.

## Discover

- Ask which decision the synthesis feeds, and by when. It determines which codes are worth having.
- Look at how people were recruited. Interviews with current customers cannot explain why others left.
- Check transcript quality: speaker labels, dropped negations ("can" for "can't"), and product names mangled by speech recognition. Repair those before coding.

## Workflow

1. **Give each participant an ID** and a row of facts (role, company size, tenure, tool in use). Replace names in working copies and keep the key separately.
2. **Extract atomic excerpts**, one idea each, verbatim, with ID and line or timestamp. Exclude anything the interviewer said, and mark excerpts that answer a leading question.
3. **Tag every excerpt by evidence type** before tagging its topic:

   | Type | Example | Weight |
   |---|---|---|
   | Past behaviour | "Last Tuesday I exported it twice" | Strong |
   | Workaround in use | "I keep a spreadsheet beside it" | Strongest; they already pay a cost |
   | Opinion | "The page feels slow" | Medium, look for the event behind it |
   | Prediction | "I'd definitely use that" | Near zero |

4. **Code the first three transcripts openly**, then merge into 15-30 codes with one-line definitions. Recode those three with the settled list, then do the rest.
5. **Group codes into themes written as sentences with a claim**: "Finance leads re-check totals because edits are not attributed", not "Trust".
6. **Count participants, not mentions.** One person raising a thing nine times is one.
7. **Search for the counterexample** to each theme and record it, including people the theme does not fit and what differs about them.
8. **Convert to opportunities**: who, in what situation, what gets in the way, what it costs today. Keep proposed features in a separate column; participants' solutions are clues to the obstacle.

## Pitfalls

- **Machine summaries invent quotes.** They smooth two sentences into one that was never said. Check each quote by exact string search in the source file and reject anything that does not match.
- **Long inputs get uneven attention.** Extract transcript by transcript, then synthesise from the excerpt table. Feeding all transcripts at once favours the first and last.
- **"7 of 11 people said" is not 64% of the market.** The sample was picked for variety. Give counts to show spread, without percentages.
- **Coding with the hypothesis as the code list** finds the hypothesis. Keep an "unexpected" code and read it at the end.
- **Small companies are identifiable** from role plus industry plus city, even without a name.
- **Personas invented from themes** acquire ages and hobbies nobody mentioned. Limit them to attributes that change behaviour.

## Verify

- Run a script that looks up every published quote in the transcripts; the unmatched count is zero.
- A second reader codes one transcript with your definitions. Discuss every disagreement, and rewrite definitions that caused more than one.
- The last two interviews added no new code. If they did, the topic is not saturated, so schedule more or narrow the claim.
- For each theme you can name a participant who contradicts it, or state that you looked.

## References

- [NN/g: Analyze qualitative data with thematic analysis](https://www.nngroup.com/articles/thematic-analysis/)
- [NN/g: How many participants for a UX interview?](https://www.nngroup.com/articles/interview-sample-size/)
- [NN/g: Affinity diagramming](https://www.nngroup.com/articles/affinity-diagram/)
