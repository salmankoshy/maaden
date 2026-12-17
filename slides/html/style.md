# Deck style (extracted from style-ref/)

Source: `style-ref/UGBA 196 - Pitch Deck Final.pdf` (Google Slides, 720 x 405 pt, 27 slides) is the primary reference; `style-ref/2_NYSE_New_Exchange.pdf` (960 x 540 pt) confirms the same system. Measurements were read from the PDF drawing and text objects with PyMuPDF, then scaled to a 1920 x 1080 canvas (factor 2.667 from 720 pt).

## Colour

| Role | Hex | Where it appears in the reference |
|---|---|---|
| Ink / primary | `#0E2841` | titles, subtitle caps, body text, the title bar, takeaway box fill, table headers |
| Paper | `#FFFFFF` | every content slide background |
| Text on navy | `#E7E8EA` | takeaway-box text (off-white, not pure white) |
| Secondary text | `#595959` | captions, source lines |
| Light blue fill | `#9FC5E8` | numbered circles (stroke `#0B5394`) |
| Pale blue fill | `#CFE2F3` | table header band, soft panels |
| Accent red | `#C00000` | quotes, "no" marks, the one thing to notice |
| Accent green | `#6AA84F` (dark `#38761D`) | "yes" marks |
| Pastels (categorical) | `#D9D2E9` `#D9EAD3` `#FCE5CD` `#F4CCCC` | category fills in diagrams |

Deck rules derived from that: navy carries everything; one red element per slide at most, and it marks the threshold or guidance the viewer must compare against; light/pale blue for secondary series and ranges. No gradients, no shadows, no photos on content slides.

## Type

| Role | Reference | Web font | 1920 px canvas |
|---|---|---|---|
| Slide title | Open Sans ExtraBold 36 pt, `#0E2841` | Open Sans 800 | 96 px (topic titles); 60 px for full-sentence takeaway titles, max two lines, line-height 1.12 |
| Subtitle (kicker) | Open Sans Bold 20 pt, ALL CAPS, `#0E2841` | Open Sans 700, uppercase | 53 px in reference; 40 px here so a section label fits beside the bar |
| Takeaway box text | Open Sans Bold 20 pt, `#E7E8EA` on navy | Open Sans 700 | 44 px |
| Body / exhibit labels | Open Sans Regular 16 pt | Open Sans 400 | 36-43 px |
| Small labels, captions | Open Sans Regular 10-11 pt | Open Sans 400 | 26-29 px (never below 24 px) |
| Big numbers | Open Sans ExtraBold | Open Sans 800 | 120-160 px |
| Code / keys | Courier New | `ui-monospace, Consolas` | appendix only |

Google Fonts equivalent: Open Sans is itself a Google Font, so no substitution is needed. Weights used: 300, 400, 400 italic, 600, 700, 800 (vendored as woff2 in `vendor/fonts/`, inlined into `deck.html`).

## Layout grid (1920 x 1080)

- Left margin 85 px (32 pt). Right margin 85 px. Content width 1750 px.
- Title: top of text box 45 px; cap height lands around y = 75-150.
- Title bar: navy rectangle x 88-691, height 53 px (20 pt), sits 30 px under the title; the subtitle caps text starts 45 px to the right of the bar (x = 736), vertically centred on the bar. In this deck the bar sits at y = 222 for one-line titles and moves down with the title.
- Exhibit area: y = 300-900, full content width, centred.
- Takeaway box (optional, at most one per slide): navy fill, centred, x 205-1715 (width 1510), y 888-971 (height 83), text centred, off-white bold.
- Footer: none in the reference. This deck adds a 24 px grey source line at y = 1030, left aligned, and a page number at right in the same style, because accuracy is graded.

## Title treatment

Sentence case (not title case) for takeaway titles, ExtraBold, tight tracking (-0.5 px), navy. The reference uses short topic titles at 96 px with the takeaway in an ALL-CAPS subtitle; this deck needs full-sentence takeaways, so the sentence moves into the title at 60 px and the caps subtitle carries the section name ("COSTS DECIDE THE ANSWER"). The bar-plus-caps row is kept exactly, because it is the signature of the reference.

Title slide: the reference uses a full-bleed photo with a dark overlay and centred white ExtraBold title. This deck drops the photo (no decorative elements) and keeps the structure: full navy `#0E2841` background, centred off-white ExtraBold title, Light (300) subtitle.

## Charts and exhibits

The reference has no native charts (one matplotlib ROC curve, otherwise tables and diagrams), so chart styling extends its table and diagram language:

- Inline SVG, Open Sans, all text at least 24 px on the 1920 canvas.
- Axes: navy 2 px baseline only; no top or right spine; no vertical gridlines; light horizontal gridlines `#E3E6EA` 1.5 px.
- Primary series navy `#0E2841`; secondary series `#9FC5E8`; confidence bands `#CFE2F3`; CI whiskers navy 3 px with 14 px caps.
- Thresholds (3.0x, 5% limit, 15.5bn guidance): `#C00000`, 3 px dashed `8 6`, labelled directly at the line end in red 26 px bold. Direct labels, no legends where avoidable.
- Tables: header row navy fill with off-white bold text (as in the reference's comparison tables), body rows white with 1.5 px `#D0D4DA` rules, numbers right-aligned and tabular.
- Numbered points: 64 px circles `#9FC5E8` with `#0B5394` 2 px stroke, numeral navy.

## Motion

None by default. Instant cuts between slides. At most 3 slides carry a single reveal sequence, using a 200 ms opacity fade, and only where the script names values in sequence.
