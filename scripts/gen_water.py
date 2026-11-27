#!/usr/bin/env python3
"""Generate a realistic animated ocean SVG (pure SVG: noise + lighting filters + SMIL)."""
import sys

W, H = 1200, 400
HORIZON = 150
SUN_X, SUN_Y, SUN_R = 840, 138, 15

# Perspective bands, far -> near.
# (y0, y1, A freq "fx fy", B freq, A swell speed px/s (toward viewer), B chop speed px/s (sideways),
#  surfaceScale, glitter half-width, contrast)
BANDS = [
    (HORIZON, 182, (0.016, 0.20), (0.040, 0.34), 2, 3, 1.6, 70, 0.45),
    (168, 222, (0.010, 0.10), (0.026, 0.17), 4, 5, 2.2, 120, 0.6),
    (204, 280, (0.0065, 0.055), (0.017, 0.09), 6, 8, 3.0, 190, 0.75),
    (258, 345, (0.0045, 0.030), (0.011, 0.050), 9, 12, 3.8, 300, 0.85),
    (318, H, (0.0032, 0.018), (0.008, 0.030), 13, 18, 4.6, 440, 1.0),
]
OVERLAP_FADE = 14  # px crossfade at each band edge
OA, OB = 3, 2  # noise octaves (detail vs. render cost)


def band_filter(i, y0, y1, fa, fb, swell, chop, ss, contrast):
    h = y1 - y0
    dur_a = W / swell
    dur_b = 600 / chop
    R = f'x="0" y="{y0}" width="{W}" height="{h}"'
    k = 2.6 * contrast  # how strongly lighting deviates from mid-grey becomes alpha
    return f'''
    <filter id="sea{i}" filterUnits="userSpaceOnUse" primitiveUnits="userSpaceOnUse"
            x="-600" y="{y0}" width="{2 * W + 600}" height="{h}" color-interpolation-filters="sRGB">
      <!-- A: long swell, tiled horizontally (seamless) and drifting left -->
      <feTurbulence type="fractalNoise" baseFrequency="{fa[0]} {fa[1]}" numOctaves="{OA}" seed="{7 + i}"
                    stitchTiles="stitch" x="0" y="{y0}" width="{W}" height="{h}" result="nA"/>
      <feTile in="nA" x="0" y="{y0}" width="{2 * W}" height="{h}" result="tA"/>
      <feOffset in="tA" dx="0" dy="0" x="0" y="{y0}" width="{W}" height="{h}" result="A">
        <animate attributeName="dx" from="0" to="{-W}" dur="{dur_a:.2f}s" repeatCount="indefinite"/>
      </feOffset>
      <!-- B: wind chop, tiled horizontally and drifting sideways -->
      <feTurbulence type="fractalNoise" baseFrequency="{fb[0]} {fb[1]}" numOctaves="{OB}" seed="{31 + i}"
                    stitchTiles="stitch" x="0" y="{y0}" width="600" height="{h}" result="nB"/>
      <feTile in="nB" x="-600" y="{y0}" width="{W + 600}" height="{h}" result="tB"/>
      <feOffset in="tB" dx="0" dy="0" x="0" y="{y0}" width="{W}" height="{h}" result="B">
        <animate attributeName="dx" from="0" to="600" dur="{dur_b:.2f}s" repeatCount="indefinite"/>
      </feOffset>
      <!-- height field = swell + chop -->
      <feComposite in="A" in2="B" operator="arithmetic" k2="0.68" k3="0.42" k4="-0.05" {R} result="hf"/>

      <!-- sky reflection / shading: light from behind the viewer, low -->
      <feDiffuseLighting in="hf" surfaceScale="{ss}" diffuseConstant="1" lighting-color="#ffffff" {R} result="d">
        <feDistantLight azimuth="90" elevation="38"/>
      </feDiffuseLighting>
      <feColorMatrix in="d" type="matrix" {R} result="lite" values="
        0 0 0 0 0.62
        0 0 0 0 0.74
        0 0 0 0 0.86
        {k:.3f} 0 0 0 {-k * 0.66:.3f}"/>
      <feColorMatrix in="d" type="matrix" {R} result="dark" values="
        0 0 0 0 0.00
        0 0 0 0 0.03
        0 0 0 0 0.07
        {-k:.3f} 0 0 0 {k * 0.58:.3f}"/>

      <!-- sun glints: specular from the sun low on the horizon -->
      <feSpecularLighting in="hf" surfaceScale="{ss * 1.25:.2f}" specularConstant="3.0" specularExponent="22"
                          lighting-color="#ffdcaa" {R} result="s">
        <feDistantLight azimuth="270" elevation="9"/>
      </feSpecularLighting>
      <feComposite in="s" in2="SourceGraphic" operator="in" {R} result="glint"/>

      <feMerge {R}>
        <feMergeNode in="dark"/>
        <feMergeNode in="lite"/>
        <feMergeNode in="glint"/>
      </feMerge>
    </filter>'''


def band_defs(i, y0, y1, half_w):
    h = y1 - y0
    cy = (y0 + y1) / 2
    fade_top = 0 if i == 0 else OVERLAP_FADE / h
    fade_bot = 0 if i == len(BANDS) - 1 else OVERLAP_FADE / h
    # glitter column: elliptical gradient under the sun
    return f'''
    <radialGradient id="col{i}" gradientUnits="userSpaceOnUse" cx="{SUN_X}" cy="{cy}" r="{half_w}"
                    gradientTransform="translate({SUN_X} {cy}) scale(1 {max(h / half_w, 0.2) * 2:.3f}) translate({-SUN_X} {-cy})">
      <stop offset="0" stop-color="#fff" stop-opacity="1"/>
      <stop offset="0.35" stop-color="#fff" stop-opacity="0.75"/>
      <stop offset="0.75" stop-color="#fff" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#fff" stop-opacity="0.04"/>
    </radialGradient>
    <linearGradient id="fade{i}" gradientUnits="userSpaceOnUse" x1="0" y1="{y0}" x2="0" y2="{y1}">
      <stop offset="0" stop-color="#fff" stop-opacity="{0 if i else 1}"/>
      <stop offset="{fade_top:.3f}" stop-color="#fff" stop-opacity="1"/>
      <stop offset="{1 - fade_bot:.3f}" stop-color="#fff" stop-opacity="1"/>
      <stop offset="1" stop-color="#fff" stop-opacity="{0 if i < len(BANDS) - 1 else 1}"/>
    </linearGradient>
    <mask id="m{i}" maskUnits="userSpaceOnUse" x="0" y="{y0}" width="{W}" height="{h}">
      <rect x="0" y="{y0}" width="{W}" height="{h}" fill="url(#fade{i})"/>
    </mask>'''


def build():
    filters = "".join(band_filter(i, b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[8]) for i, b in enumerate(BANDS))
    bdefs = "".join(band_defs(i, b[0], b[1], b[7]) for i, b in enumerate(BANDS))
    layers = "".join(
        f'\n  <g mask="url(#m{i})"><rect x="0" y="{b[0]}" width="{W}" height="{b[1] - b[0]}" '
        f'fill="url(#col{i})" filter="url(#sea{i})"/></g>'
        for i, b in enumerate(BANDS)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <title>Ocean at sunset</title>
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="{HORIZON}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#0c1630"/>
      <stop offset="0.35" stop-color="#25365c"/>
      <stop offset="0.68" stop-color="#7a5f7c"/>
      <stop offset="0.88" stop-color="#d98c6c"/>
      <stop offset="1" stop-color="#f7c58f"/>
    </linearGradient>
    <radialGradient id="sunglow" gradientUnits="userSpaceOnUse" cx="{SUN_X}" cy="{SUN_Y}" r="260"
                    gradientTransform="translate({SUN_X} {SUN_Y}) scale(1.6 1) translate({-SUN_X} {-SUN_Y})">
      <stop offset="0" stop-color="#fff3d6" stop-opacity="0.95"/>
      <stop offset="0.08" stop-color="#ffd9a0" stop-opacity="0.7"/>
      <stop offset="0.3" stop-color="#f4a273" stop-opacity="0.28"/>
      <stop offset="1" stop-color="#f4a273" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="seabase" x1="0" y1="{HORIZON}" x2="0" y2="{H}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#8d7f8c"/>
      <stop offset="0.06" stop-color="#4f5f78"/>
      <stop offset="0.3" stop-color="#22385a"/>
      <stop offset="0.65" stop-color="#0f2340"/>
      <stop offset="1" stop-color="#06122a"/>
    </linearGradient>
    <radialGradient id="seaglow" gradientUnits="userSpaceOnUse" cx="{SUN_X}" cy="{HORIZON}" r="270"
                    gradientTransform="translate({SUN_X} {HORIZON}) scale(0.42 1) translate({-SUN_X} {-HORIZON})">
      <stop offset="0" stop-color="#ffd7a0" stop-opacity="0.85"/>
      <stop offset="0.35" stop-color="#e99a6e" stop-opacity="0.38"/>
      <stop offset="1" stop-color="#e79a72" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="haze" x1="0" y1="{HORIZON - 12}" x2="0" y2="{HORIZON + 46}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#f2b98c" stop-opacity="0"/>
      <stop offset="0.2" stop-color="#e9b08c" stop-opacity="0.55"/>
      <stop offset="0.45" stop-color="#b9959a" stop-opacity="0.35"/>
      <stop offset="1" stop-color="#7c7a92" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="vignette" cx="0.5" cy="0.45" r="0.75">
      <stop offset="0.6" stop-color="#000" stop-opacity="0"/>
      <stop offset="1" stop-color="#000" stop-opacity="0.45"/>
    </radialGradient>
    <filter id="clouds" filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{HORIZON}"
            color-interpolation-filters="sRGB">
      <feTurbulence type="fractalNoise" baseFrequency="0.0022 0.016" numOctaves="5" seed="4"/>
      <feColorMatrix type="matrix" values="
        0 0 0 0 0.98
        0 0 0 0 0.74
        0 0 0 0 0.62
        0 0 0 -3.2 1.95"/>
      <feComposite in2="SourceGraphic" operator="in"/>
    </filter>
    <linearGradient id="cloudmask" x1="0" y1="0" x2="0" y2="{HORIZON}" gradientUnits="userSpaceOnUse">
      <stop offset="0.15" stop-color="#fff" stop-opacity="0"/>
      <stop offset="0.6" stop-color="#fff" stop-opacity="0.55"/>
      <stop offset="0.9" stop-color="#fff" stop-opacity="0.3"/>
      <stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>{bdefs}{filters}
  </defs>

  <!-- sky -->
  <rect width="{W}" height="{HORIZON + 2}" fill="url(#sky)"/>
  <rect width="{W}" height="{HORIZON}" fill="url(#cloudmask)" filter="url(#clouds)"/>
  <rect width="{W}" height="{HORIZON + 2}" fill="url(#sunglow)"/>
  <circle cx="{SUN_X}" cy="{SUN_Y}" r="{SUN_R}" fill="#fff6e4"/>

  <!-- sea -->
  <rect y="{HORIZON}" width="{W}" height="{H - HORIZON}" fill="url(#seabase)"/>
  <rect y="{HORIZON}" width="{W}" height="{H - HORIZON}" fill="url(#seaglow)"/>{layers}
  <rect y="{HORIZON - 12}" width="{W}" height="58" fill="url(#haze)"/>
  <rect width="{W}" height="{H}" fill="url(#vignette)"/>
</svg>
'''


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "water.svg"
    with open(out, "w") as f:
        f.write(build())
    print(out)
