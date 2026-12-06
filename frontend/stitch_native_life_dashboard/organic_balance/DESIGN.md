---
name: Organic Balance
colors:
  surface: '#f8faf1'
  surface-dim: '#d5dcce'
  surface-bright: '#f8faf1'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f1f5ea'
  surface-container: '#ebf0e3'
  surface-container-high: '#e5eadd'
  surface-container-highest: '#dee5d6'
  on-surface: '#2e342a'
  on-surface-variant: '#5a6156'
  inverse-surface: '#0c0f0a'
  inverse-on-surface: '#9b9e96'
  outline: '#767d71'
  outline-variant: '#adb4a7'
  surface-tint: '#45683c'
  primary: '#45683c'
  on-primary: '#ebffe0'
  primary-container: '#c5eeb7'
  on-primary-container: '#385a30'
  inverse-primary: '#d0f9c1'
  secondary: '#54634e'
  on-secondary: '#edfee2'
  secondary-container: '#d6e8cc'
  on-secondary-container: '#475641'
  tertiary: '#62612b'
  on-tertiary: '#fffcb7'
  tertiary-container: '#fcfab4'
  on-tertiary-container: '#61602a'
  error: '#a73b21'
  on-error: '#fff7f6'
  error-container: '#fd795a'
  on-error-container: '#6e1400'
  primary-fixed: '#c5eeb7'
  primary-fixed-dim: '#b7dfa9'
  on-primary-fixed: '#26471f'
  on-primary-fixed-variant: '#416439'
  secondary-fixed: '#d6e8cc'
  secondary-fixed-dim: '#c8dabf'
  on-secondary-fixed: '#354330'
  on-secondary-fixed-variant: '#50604a'
  tertiary-fixed: '#fcfab4'
  tertiary-fixed-dim: '#eeeca7'
  on-tertiary-fixed: '#4e4d19'
  on-tertiary-fixed-variant: '#6b6a33'
  primary-dim: '#395b31'
  secondary-dim: '#485742'
  tertiary-dim: '#565520'
  error-dim: '#791903'
  background: '#f8faf1'
  on-background: '#2e342a'
  surface-variant: '#dee5d6'
typography:
  headline-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
  headline-md:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  label-md:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.5px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
---

# Design System: Organic Balance

## Brand & Style
The brand identity has shifted from a high-energy, vibrant orange aesthetic to a grounded, professional, and nature-inspired persona. The "Organic Balance" style is rooted in a **Corporate/Modern** aesthetic with a subtle nod to environmental sustainability and reliability.

The target audience consists of professional users who value stability, clarity, and a calm working environment. The UI should evoke feelings of growth, trustworthiness, and organized efficiency. We utilize a balanced distribution of whitespace and a "Tonal Spot" color strategy to ensure the interface feels sophisticated rather than aggressive.

## Colors
The color palette is built on a foundation of sage greens and earthy neutrals, replacing the previous high-contrast orange tones.

*   **Primary (#5c8052):** A muted forest green used for key action components and brand representation.
*   **Secondary (#6c7c65):** A desaturated olive used for less prominent UI elements and supporting accents.
*   **Tertiary (#7b7a41):** A mossy gold-green used to provide subtle contrast and highlight specialized information.
*   **Neutral (#757871):** A stony gray-green used for surfaces, borders, and text to maintain a cohesive, organic feel.

The "Tonal Spot" variant ensures that these colors harmonize naturally, creating a low-strain visual experience suitable for long-term professional use. The system defaults to a clean **light mode**.

## Typography
We have transitioned from Public Sans to **Inter** across all roles. Inter provides a more neutral, geometric clarity that improves legibility in data-heavy applications.

*   **Headlines:** Use Inter with a semi-bold weight (600). Headline-lg is set to 32px.
*   **Body:** Use Inter at 16px (lg) or 14px (md) for standard reading.
*   **Labels:** Use Inter at 12px with medium weight (500) and 0.5px letter spacing for functional UI text.

## Layout & Spacing
The layout follows a fluid grid system built on a 4px baseline. We use a standard 12-column grid for desktop environments to allow for flexible content arrangement.

*   **Gutter:** 16px to maintain a compact yet breathable flow.
*   **Margins:** 24px on tablet/desktop, scaling down to 16px on mobile.
*   **Spacing Rhythm:** All spacing units follow a factor of 2 (8px, 16px, 24px, etc.) to maintain consistent density.

## Elevation & Depth
Depth is communicated through **Tonal Layers** rather than heavy shadows. In this light-mode system, we use subtle shifts in surface color (using the Neutral palette) to indicate hierarchy. 

When elevation is required for floating elements (like modals or menus), we use **Ambient Shadows**: soft, highly diffused shadows with a slight green-gray tint to match the neutral color hex. This prevents the "dirty" look that pure black shadows can create on organic color palettes.

## Shapes
The system has moved from sharp, square edges to a **Rounded** corner language (Level 2). This change softens the overall look and feel, making the interface more approachable and modern.

*   **Base components:** 0.5rem (8px) corner radius.
*   **Large containers:** 1rem (16px) corner radius.
*   **Featured elements:** 1.5rem (24px) corner radius.

## Components
*   **Buttons:** Feature 8px rounded corners and use the Primary green for high-priority actions. Secondary actions use the desaturated olive with subtle borders.
*   **Input Fields:** Use a light neutral background with a 1px border. On focus, the border shifts to the Primary color.
*   **Cards:** Defined by tonal shifts and 16px corner radii. Elevation is kept to a minimum, preferring a subtle border or a slightly different surface tint.
*   **Chips:** Pill-shaped elements using the Tertiary color for categorization and the Neutral color for filters.