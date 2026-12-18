---
name: apple-product-ui
description: >
  Apple iOS system-app design spec for consumer product UIs (not ops/admin consoles).
  Use when building or restyling a person-facing web product, choosing UI tokens,
  or when the user mentions 苹果风格, Apple HIG, iOS 风格, 产品界面, 设计规范,
  or runs /apple-product-ui. Read references/APPLE-PRODUCT-UI.md and follow it.
  Do not apply to ops dashboards, admin panels, or control planes unless the user
  explicitly asks.
---

# Apple Product UI

Consumer product screens follow iOS system apps (Settings, Notes, Health): grouped lists, one accent, system type, 8pt grid. This overrides generic “make it distinctive” frontend advice. Distinctiveness is the product accent and one signature interaction, not a new type system or palette family.

Ops / admin / control-plane UIs are out of scope. If the surface is a console, say so and stop.

## Before writing UI code

1. Classify the surface: **product** or **ops**. Ops → do not use this skill.
2. Read [references/APPLE-PRODUCT-UI.md](references/APPLE-PRODUCT-UI.md). That file is the source of truth; do not invent parallel tokens.
3. Name the single accent (hex). If the user did not give one, use iOS system blue `#007AFF` / dark `#0A84FF` and say so.
4. Name one signature (the only memorable motion or object). Everything else stays quiet.
5. Implement with CSS variables + native controls or unstyled primitives (Radix, Base UI). Do not add a skinned enterprise library.

## Hard bans

- Ant Design, TDesign, Semi, Arco, MUI, Element, Naive UI, Chakra on product surfaces
- Shipping SF Pro / SF Mono font files
- Inventing a second accent, a display serif, or a “studio” palette
- Data tables as the primary product pattern (use inset grouped lists)
- Liquid Glass on every surface
- Applying this skin to an ops console

## After building

Check the “Not Apple” list in the spec. If a screen looks like a Chinese admin or a generic AI landing page, redo layout and color before calling it done.
