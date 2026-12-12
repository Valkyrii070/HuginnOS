# The Sunna OS logo

The sun half risen over the water, under an arc of light, with a spike rising through the arc. One logo, drawn in three
versions, each for a range of sizes. Use the version that matches the size it will be shown at.

| Version | Use at | In Sunna OS |
|---|---|---|
| Large | 128 px and up | Boot screen, installer, Welcome, the website, print |
| Medium | 56 to 128 px | Settings › About, banners and headers |
| Small | 16 to 48 px | The sign-in fallback, browser tabs, anything tiny |

Medium drops the large version's small rays, side diamonds, outer peaks and third stripe, and fills the spike's diamond.
Small keeps only the sun, the arc, two stripes and a slim spike, drawn bold and flat.

Each version comes in two colour sets: `on-dark` (brighter, for dark backgrounds) and `on-light` (deeper, for light
backgrounds; it also holds up on dark ones). The mountains in the sun are real cut-outs, so whatever is behind shows
through. Every file has a transparent background.

## The files

- `sunna-logo-{large,medium,small}-{on-dark,on-light}.svg`: the logo.
- `sunna-lockup-stacked-*.svg`: the large logo above the wordmark "SunnaOS".
- `sunna-lockup-horizontal-*.svg`: the medium logo beside the wordmark, for headers and banners.
- `../huginn-os.svg` and `../huginn-os-small.svg`: copies of the large and small `on-light` logos, under the names the
  rest of the repository has always used.

`scripts/make-icons.py` copies the six logo files to `config/overlay/usr/share/huginn-os/branding/`, where the running
system finds them (Welcome, Settings › About, the installer), and draws the Sunna OS app icon (`huginn-os` in hicolor) as
the medium logo on Sunna's smoked-glass tile. `scripts/make-plymouth.py` draws the boot screen's logo from the large
`on-dark` file. Change a file here, then run those two scripts again.

To make a PNG: `rsvg-convert -w 512 sunna-logo-large-on-dark.svg -o sunna-logo-large-on-dark-512.png`.

## Wordmark

"SunnaOS" is set in [Saira](https://fonts.google.com/specimen/Saira) Medium (SIL Open Font License 1.1). In the lockups
the letters are converted to outlines, so the font doesn't need to be installed.

## Colours

| | on-dark | on-light |
|---|---|---|
| Arc, diamonds, peak | #FFB52A | #D9701A |
| Spike | #FFC83A | #D98A14 |
| Stripe 1 | #FFA21F | #E88A17 |
| Stripe 2 | #FF8420 | #DC6418 |
| Stripe 3 | #EE5A1A | #C9441A |
| "Sunna" | #F7F2E8 | #1A1E26 |
| "OS" | #FF9A1F | #D9661A |

The sun is a gradient from #FFD94A (top) through #FFAE22 to #F27417 (bottom), with a soft #FFB21E glow behind it.

The logo is a trademark of the Sunna OS project: see [TRADEMARK.md](../../TRADEMARK.md).
