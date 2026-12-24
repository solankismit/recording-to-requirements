# Requirements document: structure and rules

Write the document where the project keeps plans or product docs (read the project's CLAUDE.md for the folder and its
logging rules; if it names none, ask the user). Sections in this order; drop one only when the recording gave nothing for it.

```markdown
# <Feature>: requirements from a client walkthrough

**Status: DRAFT, <DD Month YYYY>. Nothing built.** What this covers, which recordings (date, durations), who signs off.

**Source and confidence.** Languages heard; which engines transcribed it (e.g. Whisper medium → English,
IndicWhisper → Gujarati, translated by hand); that frames were read at transcript moments. A point is **firm**
when two sources agree (speech and a frame, or two transcription passes); unclear points go to the questions section, not guessed. Say what was left out on
purpose (names, amounts, plates).

## 1. Scope in the client's words
Short quotes or close paraphrase: what they want, what they explicitly do not want.

## 2. How it works today
Numbered steps of the current process, with the real figures seen (e.g. 12.000 ÷ 10 = 1.200).

## 3. What the documents show
One subsection per document seen (supplier list, tag, spreadsheet, book, form). A table per document:
| Part | What is on it |  — header fields, columns, one typical row, footer, the client's own marks.
Then "What it tells us" bullets: the non-obvious facts the document proves.

## 4. What the software has to do
| # | Requirement | Firm or unclear | Where (video + mm:ss or §ref) |

## 5. Out of scope (said in the recording)

## 6. Suggested shape (for discussion, not decided)

## 7. Differences from <existing brief/spec> (owner to decide)

## 8. Open questions for the client
| # | Question | Why it is open (inaudible at mm:ss, seen but not explained, contradicts §x) |

## 9. Assumptions
Every reading you inferred (a word's meaning, a unit, a number's role) so it can be checked.
```

## Rules

- **Evidence on every requirement**: video and timestamp, or the section of the document that shows it.
- **Pointing words are resolved or asked.** A requirement resting on "this / that / like this" names what the frame
  shows; if the frame does not show it, it goes to the open questions with the video, mm:ss and what is visible.
- **No blind guesses.** Unknown meaning, part, unit or number: a question. A suggested answer may sit beside the
  question, labelled as a suggestion, never in the requirements table.
- **Firm vs unclear is a column, not a tone.** Machine transcripts of shop-floor speech are wrong in places; a
  point is firm only when two sources agree (two transcription passes, or speech plus a frame).
- **No client, customer, supplier or person names, no vehicle plates, phone numbers, addresses or money amounts**
  (prices, rates, totals in currency) in tracked docs or commits. Quantities, weights, lengths and counts are fine.
  Say "the supplier (a dealer)", "the client's business name". Raw transcripts and frames stay in the scratchpad;
  extracted data the user wants to keep goes to a git-ignored project folder only with their OK.
- **Never invent figures.** Every number is read from a frame or the speech. Arithmetic you did to check a figure
  is shown (e.g. "36.000 = 30 × 12.000 ÷ 10").
- **Coverage is stated.** If data was read from frames (a spreadsheet, a list), say how much of the whole it is
  (rows read ÷ total rows) and what is needed for the rest.
- **Trade and pricing maths is the owner's call.** List it as a question; do not settle a formula in the doc.
- When the owner later changes or drops a requirement, keep its number (strike it through, say who dropped it and
  when) so references stay valid.

## Data read from frames

When a frame shows a table of figures the user wants captured (a stock sheet, a price list):
1. `frames.py scenes` (page turns in a paper register, scrolls on a screen) or `find --rgb` (a coloured book or
   highlighted column) to list the distinct pages or positions; one full-resolution frame per position with `frames.py at`.
2. Write rows as data in a small script (kept with the CSV, in the scratchpad or the agreed git-ignored folder) (one tuple per row: video, time, row number, columns, confidence, note),
   and let the script add a check column (e.g. weight = pieces × weight per piece). Generate the CSV from it.
3. Mark confidence per row (high: clear digits and label; medium: one inferred field; low: blurred or label
   guessed). Report counts of each, how many rows pass the check, and the share of the whole table covered.
