"""The one place the renderer's drawn geometry is written down for anything that has to check it.

tools/render/engine.py draws the caption band at y=1180 with a height of 84 for one line and 160 for
two, and the credit box at y=1428 with a height of 46. The gates used to carry their own copies of
those numbers and drifted: frame_gate sampled y1255..1345 and quality_gate checked y1262..1334, while
the renderer drew 1164..1324 (audit finding 5, 22 Dec 2026). These constants are the renderer's own,
and a change in the renderer has to change them here in the same commit.
"""

CAPTION_Y = 1080            # the centre line the 72 px caption is laid around (owner, 22 Dec 2026)
CAPTION_LINE_H = 86         # line height at 72 px
CAPTION_TOP = 1000          # top of the band the caption occupies
CAPTION_BAND = (1000, 1165) # what a one- or two-line 72 px caption covers
CAPTION_RIGHT = 940         # the widest a centred block may reach, clear of the Shorts button column
CREDIT_BOX = (1428, 1474)   # the credit line, above the phone's bottom UI
CREDIT_RIGHT = 728
SAFE_BOTTOM = 1520          # the first row the phone covers, full width
