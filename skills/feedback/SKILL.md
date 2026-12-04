---
name: feedback
description: Report a problem with ppp to its maintainer - the user sends chosen Copilot chats with consent, as a ZIP and a mail draft. Use when the user wants to report a problem, a bug or feedback about ppp, or to send chats to the maintainer of ppp.
---

# Report a problem with ppp

The report goes from the user to the maintainer of ppp: the user consents, picks the chats and sends the mail. You start it; its content stays between the user and the window.

1. Run `ppp feedback` as the first call, outside a project too. On Windows it opens a console window of its own and returns at once with `OPENED:`.
2. `ERROR: No address for ppp feedback`: one card with a field for the maintainer's address from the PPP Hub page. Then `ppp settings --report-to <address>` and `ppp feedback` again. The address stays in the settings of this computer.
3. `OPENED:`: tell the user in one line to answer in the window (consent, chats, confirmation), then drag the ZIP from the Explorer window into the mail and send it.
4. `RUN BY THE USER:` (not Windows): give the user the line it names, to run in a terminal.

The dialog belongs to the window: consent, the list of chats and the choice stay off cards and out of the chat, and the chats and the ZIP stay unread.

Done when the window is open and the user knows the next step.
