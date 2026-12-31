# 89, the beats

Eight script lines, drawn in the house style (docs/HOUSE_STYLE.md). Every beat is a card, so every beat is
already moving at frame one and none of them is a still. No photograph: this episode has no media and the
explainer shape does not ask for any.

| # | Line | Card | State |
|---|------|------|-------|
| 1 | He wrote the name. The bank didn't. | a hand writing a name into a payment sheet, the caret still moving on the last letter | to build |
| 2-3 | Before you pay... / Until 2025 that name could be one the other side typed. | `name_reveal`, phase A: the payee's name typed on under a caret, tagged "typed by the payee" | built |
| 4 | Or one pulled off a QR code. | `name_reveal`, phase A with the tag reading "or read off a QR code", the QR mark drawn beside the name | built |
| 5-6 | From 30 June 2025... / the app has to stop letting anyone edit it. | `name_reveal`, phase C: the typed name struck out, the bank's record in, the lock, the date at the foot | built |
| 7 | ...the one part of the payment the other side cannot write. | `name_reveal` held, with the lock drawn again and the accent only on the bank's line | built |
| 8 | Read it before you type the PIN. | a PIN pad with the name band above it and a finger stopping before the first digit; the accent marks the name, not the pad | to build |

Two mechanisms to add: `hand_writes` (a hand and a caret putting a name into a sheet) and `pin_pause` (a
finger approaching a keypad and stopping while the name band is read). Both draw one idea, both are
labelled, both carry a source in the footer, both compose for `band: full`.

The last frame returns to the first: the finger leaves the pad and the sheet is empty again, so the Short
loops on the caret.

Not to be drawn: any screen showing a real bank, any person's face, any number the seed does not carry.
