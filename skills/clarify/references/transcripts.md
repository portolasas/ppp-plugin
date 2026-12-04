# Transcripts

A meeting transcript is evidence for intake, clarify, a package or a quick change. A read-only subagent reads it; the main chat checks its findings, asks on cards and writes. The transcript and its prepared parts name people and stay outside git; only `<name>.findings.md` goes into git, with roles and line numbers, no verbatim quotes.

## 1. Get the file
- Teams: Chat › the meeting › Recap › Transcript › Download, `.vtt` (recommended) or `.docx`. By default only the organizer and co-organizers may download; anyone else asks the organizer. ppp fetches nothing from the tenant: the transcript content is closed to Graph and flows there (lesson PA-20260929-MAC-03).
- A Copilot recap is a summary: material for `inputs/`, never evidence for a requirement.
- Place it in `inputs/transcripts/` (mode quick: `exchange/transcripts/`) under a neutral name, `<yyyy-mm-dd>-<topic>.vtt`: Teams names the file after the meeting, and the name travels into findings and specs. Add one row per transcript to `inputs/README.md` with state `new` (mode quick has none); prepared parts and `speakers.md` get no row.
- Teams deletes transcripts after about 120 days: ask on a card where the original stays for good (recommended: the project folder in OneDrive, outside the repository).
- Commit nothing until step 2 ran: `ppp transcript` adds the lines that keep transcripts out of git to `.gitignore` of a project made before 0.33.0.

Done when the file lies in that folder under its neutral name and its row says `new`.

## 2. Prepare
`ppp transcript <file>` writes `<name>.prepared.md`, or parts `<name>.prepared-NN.md` of at most 18 KB, beside it: lines `L<n> [h:mm:ss] Role: text`, roles from `speakers.md` instead of names, also inside the text. It prints each part with its line range and its last line (number, time, role), the duration and the roles.

When it names new speakers as `Person <n>`: a card, "Give them roles in speakers.md" (recommended: findings by role read better) or "Keep Person <n>"; the card adds that people who are only mentioned go into `speakers.md` too, else their names stay in the text. `speakers.md` holds the names: the user edits it, you leave it unread. After an edit run `ppp transcript` again. Each `WARN` says what to do, then run again and delete the prepared parts the earlier run left at the old place or under the old name:
- files git would take: move transcript and `speakers.md` into the transcripts folder;
- a file name that names a person: rename it neutrally.

Done when the output names every part, shows no `WARN`, and no new speaker is waiting for an answer.

## 3. Delegate
Say in one line that the evaluation starts and on which model, given as ID. Then delegate; you do not read the parts yourself:
- **VS Code**: the tool `task`, a general subagent, model `gpt-6.2-sol`.
- **Claude Code**: subagent type `Explore` (read-only), model `sonnet`; wait for its result.

One subagent per two parts at most; with more parts start one per pair at once and merge their returns. Its task, filled in:

> You evaluate the transcript of a meeting for a Power Platform project in mode <mode>. Occasion: <intake | clarify | package NNN | quick>. Goal of the project: <one sentence from README.md>. Read only these files, change nothing, run nothing: <paths of the parts>; to compare with: <paths of specs/, decisions/, the proposal or CHANGE.md; say which requirements are confirmed>. Terms of the domain: <list, or none>.
> Speakers appear as roles; keep them so and never guess a name.
> Answer in English in this outline, at most about 1,500 words, nothing invented:
> First line: "Read: parts <a>-<b>, L<first>-L<last>", then for each part its last line as you read it: number, time, role and its first five words.
> Sections: Summary (3 sentences), Participants (roles and what each stands for), Requirements, Decisions, Open questions, Assumptions, Tasks (role, what, until), Gaps (what the occasion needs and the meeting did not settle). For intake add Process steps and Data sources; for a package add Scope changes, Critical scenarios and Tests.
> Each point: `T<n>` | the point in one sentence | evidence: L<n>, time, role, a quote under 15 words | certainty high, medium or low | new, confirms <file> or contradicts <file>.
> What you cannot settle from the transcript goes under Open questions, with your recommendation.

## 4. Check the return
1. **Complete**: the first line of each return covers its parts and line ranges, and each last line matches number, time and role as `ppp transcript` printed them; read that one line in the part to compare its first words. A gap or a mismatch: run that part again; until then nothing is written.
2. **Evidence**: for each point with certainty low and each "contradicts", search its `L<n> ` in the part and read that line only. A point the line does not carry is dropped, with one line of reason in the chat.
3. **Merge**: with several returns number the points on (`T1` …) and join duplicates.

Done when the lines read add up to every line of the transcript and every low or contradicting point is checked.

## 5. Write the findings
`inputs/transcripts/<name>.findings.md` (mode quick: beside the transcript), in the file language:
- Head: source file, sha256 and ppp version from the first part, occasion, date of the evaluation.
- The sections and points of the return, each quote replaced by a paraphrase; `L<n>`, time and role stay.

Done when the file holds every kept point and no quote, no name.

## 6. Ask and adopt
- One card for the assumptions, worded so that accepting confirms them all: "All confirmed" (recommended) or "Correction".
- One decision card per contradiction. Against a confirmed requirement the recommended answer keeps the requirement; the change is an option.
- One card per open question that blocks the occasion; the rest goes to `STATE.md` under "Open questions and assumptions to confirm".

Then adopt what was confirmed, each statement ending with `(Source: <name> T<n>)`:
- **intake, clarify**: `specs/` (`ppp new spec "<capability>"`), decisions with `ppp new decision` when the three conditions of clarify hold.
- **package**: `ppp new spec-delta`, critical scenarios in `proposal.md`.
- **quick**: `CHANGE.md`, current change or "Open points".

Set the row in `inputs/README.md` to `evaluated` and commit as the core rules say; git takes the findings and leaves the transcript. In mode quick the findings stay with the transcript outside git, so each point adopted into `CHANGE.md` is written out there in full, not only as its source.

Done when every point is adopted, rejected or listed as an open question.

## Without a subagent
When the subagent does not start, stops, or only describes the work: say so in one line, then read the parts one at a time in the main chat with the same task, write the points of each part into the findings file before the next, and go on with step 4.
