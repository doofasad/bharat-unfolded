# gojinko.com — CSS teardown, 23 December 2026

Fetched live: `https://gojinko.com/` (120 KB HTML, Next.js app router) and every stylesheet it loads:

| file | bytes |
| --- | --- |
| `/_next/static/chunks/15adonf-2bx2~.css` | 22,284 |
| `/_next/static/chunks/0h9f67z~fsrrw.css` | 134,139 |
| `/_next/static/chunks/13acaw5imrcab.css` | 14,231 |

Everything below is read out of those files, not from memory of the site. Raw CSS is not committed: their stylesheet is theirs. What is committed is the values, re-expressed as our own tokens.

## 1. Colour tokens

They are declared once in `:root` as a two-layer system: raw colours, then semantic aliases.

```
--color-carbon:#1e1e1e      --color-canvas:#f9f9f9     --color-black:#000
--color-sky:#71cdff         --color-kinetic-red:#ff6363 --color-salmon:#ffcece
--color-success:#62d078     --salmon-700:#c24e4e        --color-muted:#878698

--bg-primary:#f9f9f9        --bg-secondary:#ede8e8     --bg-tertiary:#d8cccc
--bg-inverse:#1e1e1e        --bg-accent:#f0faff        --bg-accent-strong:#71cdff
--bg-danger:#ffcece         --bg-danger-strong:#ff6363

--fg-primary:#241f1f        --fg-secondary:#8a7878     --fg-tertiary:#b8a8a8
--fg-inverse:#f9f9f9        --fg-accent:#155888        --fg-danger:#ff6363

--border-default:#d8cccc    --border-strong:#b8a8a8    --border-subtle:#ede8e8
--border-accent:#71cdff     --border-danger:#ff6363

--interactive-default:#71cdff  --interactive-hover:#3aaae0  --interactive-active:#1a7ab8
--interactive-disabled:#b8a8a8
```

Gradients — exactly two, both declared as variables/values:

```
--brand-gradient: linear-gradient(141deg, #ff6363 2.4%, #ffcece 45.4%, #f9f9f9 100%)
hover variant:    linear-gradient(117deg, #ff6363 15.3%, #ffcece 100%)
secondary hover:  linear-gradient(101deg, #71cdff 0%, #f9f9f9 100%)
```

So the page runs on one warm paper (#f9f9f9), one ink (#241f1f), three muted greys (#8a7878 / #b8a8a8 / #878698), one coral pair (#ff6363 / #ffcece) and one sky blue (#71cdff) used for interactive and focus only. Dark bands are #1e1e1e, not a second theme.

## 2. Type scale

Two families plus one accent face, loaded through next/font: `--font-work-sans`, `--font-dm-mono`, and `Fraunces` (used only in a marketing flourish, not in the chrome).

| level | font | size | weight | line-height | tracking |
| --- | --- | --- | --- | --- | --- |
| h1 (hero) | Work Sans | `clamp(48px, 5.1vw, 72px)` | 500 | 1.08 | -0.04em |
| h2 (section) | Work Sans | 32px (28px ≤700) | 500 | 1.2 | -0.025em |
| h3 (card title) | Work Sans | 21px (19px ≤700) | 400 | 1.4 | normal |
| body | DM Mono | 16px | 400 | 1.7 | normal |
| metric label `dt` | DM Mono | 12px | 500 | 1.4 | 0.08em, uppercase |
| button | DM Mono | inherits | 500 | 1 | 0.04em, uppercase |

Weight palette is 400 and 500 only; 550 and 600 appear in two isolated places (a cookie panel and the big stat numerals). Nothing is 700.

## 3. Radii, borders, shadows

Radii exist as tokens (`--radius-none:0`, xs 2, sm 4, md 8, lg 12, xl 16, 2xl 24, full 9999) but every structural surface uses `--radius-none`. Borders are `1px solid` with `--border-default` #d8cccc, `--border-strong` #b8a8a8 or `--border-subtle` #ede8e8. There is no `box-shadow` on cards, buttons or nav; the only shadows in the file belong to mapbox controls.

## 4. Buttons

```
.btn-primary
  border:1px solid #f9f9f9; border-radius:0; background-image:var(--brand-gradient);
  color:#1e1e1e; font-family:DM Mono; font-weight:500; line-height:1;
  letter-spacing:.04em; text-transform:uppercase;
  transition:filter .2s ease, transform .2s cubic-bezier(.22,1,.36,1)
.btn-primary:hover
  background-image:linear-gradient(117deg,#ff6363 15.3%,#ffcece 100%); filter:brightness(.95)

.btn-secondary
  border:1px solid #d8cccc; border-radius:0; background:#f9f9f9; color:#155888;
  DM Mono, 500, uppercase, letter-spacing:.04em;
  transition:background .2s ease, transform .2s cubic-bezier(.22,1,.36,1)
.btn-secondary:hover
  background-image:linear-gradient(101deg,#71cdff 0%,#f9f9f9 100%)

focus-visible (all buttons and links)
  outline:2px solid #71cdff; outline-offset:3px
```

Measured on the live page: the sign-up button is 48px tall, square, gradient-filled, dark label.

## 5. Spacing, container, breakpoints

Container is `width:100%` with `max-width` steps at 40/48/64/80/96rem; the content column measures ~1200px at 1440. Section padding is 120–160px vertical on desktop, and sections alternate #f9f9f9 with #1e1e1e bands.

Breakpoints in the file: 350, 700, 767, 770, 900, 1099, 1150, 1440, plus rem-based ones at 40/48/64/80rem. The ones that actually carry layout: **700px** (single column, 28px h2, 20px gutters), **900px** and **1099px** (grid collapse), **1440px** (max content).

## 6. Images and media

Images are full-bleed inside their section, no radius, no shadow, no border, sitting directly on the paper or the dark band. The signature treatment is a **dither / pixelation dissolve** at the image edges: it is not in the CSS, it is rendered per image (a canvas/shader effect in their JS), so it cannot be copied with a style rule. Aspect ratios are roughly 3:2 and 16:9 for hero and 1:1 for product shots. There are no card thumbnails; images are never boxed.

## 7. Motion

Easings are declared as tokens:

```
--ease-out-quint: cubic-bezier(.22, 1, .36, 1)
--ease-out-cubic: cubic-bezier(.33, 1, .68, 1)
--ease-in-out-cubic: cubic-bezier(.645, .045, .355, 1)
```

Reveal pattern (their own components):

```
@keyframes showcase-step-in { 0%{opacity:0;transform:translateY(12px)} to{opacity:1;transform:translateY(0)} }
animation: showcase-step-in .42s var(--ease-out-quint) both;

@keyframes chat-bubble-in { 0%{opacity:0;transform:translateY(8px) scale(.985)} to{opacity:1;transform:translateY(0) scale(1)} }
animation: chat-bubble-in .32s var(--ease-out-quint) both;
```

Hover transitions run at `.2s` with `ease` for colour and `.2s var(--ease-out-quint)` for transform. The marquee is `30s linear infinite`. Nothing bounces, nothing overshoots, no spring.

Nav behaviour: the header is sticky at the top of the document; on scroll it stays put rather than hiding. Under 700px the links collapse into a menu button and the panel opens below the bar; the bar itself keeps its height so the page does not jump.

## 8. Nav, desktop and 390

Desktop: one horizontal bar, logo at the left, three dropdown triggers, two plain links and one gradient button at the right, all DM Mono 12px uppercase with 0.08em tracking, separated by 1px hairlines rather than pills. 390: logo, and a menu button; the panel is a full-width block of stacked rows that opens downward, each row a hairline, closed by tapping a row or the button again.

## 9. What we took

Our stylesheet keeps our own class names and rules and re-expresses the values above as our tokens: the paper, the ink, the three greys, the coral pair, sky for interactive and focus, 1px #d8cccc hairlines, radius 0, no shadows, Work Sans 500 headings with -0.025em, DM Mono for body and every label at 0.08em, the gradient primary button with its exact stops and its hover gradient, the sky secondary hover, the `.42s cubic-bezier(.22,1,.36,1)` reveal at 12px, and the 2px sky focus ring at 3px offset.

Caution, on the record: their stylesheet is theirs. We derive tokens and patterns from it and write our own rules; we do not ship their CSS, their class names or their markup. The result should feel the same without being their file.
