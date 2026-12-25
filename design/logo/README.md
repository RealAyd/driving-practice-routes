# Logo and app icon

The logo for Driving Practice Test Routes (the owner's name for the app, 25 December 2026), designed 25 December 2026. Review canvas: https://claude.ai/artifact/FhnbryYEnNzaeNUECZny4L (private to the owner until shared).

**The idea:** a practice route drawn as a map pin. The road leaves the test centre at the pin's tip, loops round and comes back, and its dashed centre line ends at the tip in a tick. The learner plate inside says who the app is for. It is an original design: no DVSA or other brand marks, and the L plate is the standard learner sign.

**Status:** chosen by the owner (the first draft, after trying theme and blue colourways), and the app's icon from build 11. `ios/RoutesPilot/Resources/AppIcon.png` is `png/app-icon-1024.png`, approved by the owner on 25 December 2026.

## Files

| File | Use |
|---|---|
| `png/app-icon-1024.png` | App icon, 1024 × 1024, opaque RGB, as App Store Connect requires. Drop-in for `ios/RoutesPilot/Resources/AppIcon.png`. |
| `png/app-icon-dark-1024.png`, `png/app-icon-tinted-1024.png` | iOS dark and tinted home-screen icons. |
| `svg/app-icon.svg` | Master vector of the icon. |
| `svg/layer-1-background.svg`, `layer-2-route.svg`, `layer-3-plate.svg` | The icon split into layers for Apple's Icon Composer (Liquid Glass icons). |
| `svg/mark.svg`, `png/mark-transparent.png` | The pin on its own, on a transparent background. Use it on dark backgrounds, where the navy tile would disappear. |
| `svg/lockup-*.svg`, `png/lockup-*.png` | Icon or pin with the name, horizontal and stacked, for light and dark backgrounds. Text is converted to outlines, so no font is needed. |
| `svg/alternative-l-arrow.svg`, `png/alternative-l-arrow-1024.png` | The runner-up concept (L-plate turn arrow), kept for reference. |
| `source/` | The scripts that draw everything: `gen.py` (icon), `lockup.py` (name lockups, needs `fonttools` and `uharfbuzz`) and `render.js` (SVG to PNG with Playwright). |

## Colours and type

| Name | Value |
|---|---|
| Night navy (tile) | #12365F to #0A1A31, top to bottom |
| Route teal | #5ADBEB to #1FA6C1, top to bottom. Close to the app's existing teal tint. |
| L-plate red | #E0262E |
| Text teal (on white) | #0E7C93 |
| White | #FFFFFF |

The name is set in Inter Display on two lines: "Driving Practice" in Bold navy and "Test Routes" in SemiBold teal.

## Rules

- Keep the L plate white with a red L; never recolour it.
- On dark backgrounds use the pin alone (`mark.svg`), not the tiled icon.
- Leave clear space around the logo of at least a quarter of the icon's width.
- The smallest size iOS uses is 29 pt. The pin and plate stay legible there, and the dashes and tick fade out on their own.
