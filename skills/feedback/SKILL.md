---
name: feedback
description: Report a problem with ppp to its maintainer - the user sends chosen Copilot chats with consent, lessons kept outside a project and a description, as a ZIP and a mail draft. Use when the user wants to report a problem, a bug or feedback about ppp, to send chats to the maintainer of ppp, or to pass a lesson or a note to the maintainer.
---

# Report a problem with ppp

The report goes from the user to the maintainer of ppp: the user consents, picks the chats, writes a description if they like and sends the mail. You start it; its content stays between the user and the window.

1. A lesson the user wants to pass on comes first: `ppp new lesson "<area>: <title>"` with `--observation`, `--rule` and `--evidence` (no tenant names, URLs, IDs or person names). Outside a project it lands in `~/.ppp/lessons/`, which the window offers.
2. Run `ppp feedback`, outside a project too. On Windows it opens a console window of its own and returns at once with `OPENED:`; the window asks for the maintainer's address itself when none is saved.
3. `OPENED:`: tell the user in one line to answer in the window (address if asked, consent, chats, lessons, description, confirmation), then drag the ZIP from the Explorer window into the mail and send it. Give once what the output names to start the same window without a chat, the entry `ppp feedback` in the Start menu and the PowerShell line: with the monthly quota spent, no chat starts, and these still do.
4. `RUN BY THE USER:` (not Windows): give the user the line it names, to run in a terminal.

The dialog belongs to the window: consent, the list of chats, the choice and the description stay off cards and out of the chat, and the chats and the ZIP stay unread.

Done when the window is open and the user knows the next step and the line without a chat.
