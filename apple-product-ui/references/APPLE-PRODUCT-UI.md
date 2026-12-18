# Apple Product UI — AI design spec

Copy this file into any chat that should design or restyle a **consumer product** interface.

**Applies to:** screens a person uses as a product (learn, track, manage personal things).
**Does not apply:** ops dashboards, admin consoles, control planes, data-heavy internal tools.

Reference: iOS system apps (Settings, Notes, Health, Wallet) — not apple.com, not iOS 26 Liquid Glass as a default.

---

## Principles (non-negotiable)

1. **One accent.** Only the primary action and true brand marks use the product accent. Everything else is neutral gray / label color.
2. **Hierarchy is type and space, not color.** Size and weight first. Secondary info uses tertiary label gray, not a second hue.
3. **Grouped lists, not tables.** Settings-style inset grouped rows are the default collection. Tables are for ops, not products.
4. **Materials, not outlines.** Surfaces separate by background shift and light shadow. Hairline separators inside a group; avoid heavy borders.
5. **Comfortable, not dense.** 8pt grid. Touch targets ≥ 44px. More air than decoration.
6. **Short, physical motion.** 200–300ms, ease-out. Spring only on the one signature. Honor `prefers-reduced-motion`.

---

## Color

Lock the **roles**. Pick **one** accent per product. Semantic green / orange / red are status only — never decoration.

| Role | Light | Dark |
|---|---|---|
| Accent (default if unspecified) | `#007AFF` | `#0A84FF` |
| Success | `#34C759` | `#32D74B` |
| Warning | `#FF9500` | `#FF9F0A` |
| Danger | `#FF3B30` | `#FF453A` |
| Background (grouped) | `#F2F2F7` | `#000000` |
| Surface / row | `#FFFFFF` | `#1C1C1E` |
| Surface elevated | `#FFFFFF` | `#2C2C2E` |
| Label | `#000000` | `#FFFFFF` |
| Secondary label | `#3C3C43` | `#EBEBF5` |
| Tertiary label | `#8E8E93` | `#8E8E93` |
| Separator | `rgba(60,60,67,0.18)` | `rgba(84,84,88,0.65)` |

Custom accent is allowed if it stays a **single** hue and still passes WCAG AA on the surfaces above. Do not add a second brand color.

Do not use purple-blue gradients, neon on black, cream + terracotta, or multi-color icon sets.

---

## Type

System stack only. Do not host SF Pro / SF Mono files.

```css
font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display",
  "PingFang SC", "Hiragino Sans GB", "Segoe UI", sans-serif;
font-family-mono: ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace;
```

| Role | Size | Weight | Tracking |
|---|---|---|---|
| Large title | 34px | 700 | tight |
| Title | 28px | 700 | tight |
| Headline | 17px | 600 | 0 |
| Body | 17px | 400 | 0 |
| Callout / footer | 13–15px | 400 | 0 |
| Caption | 12–13px | 400 | 0 |

`-webkit-font-smoothing: antialiased`. Line-height ~1.35–1.5. Chinese uses the same sizes; do not bump the whole scale “for CJK”.

---

## Space, radius, motion

- Space: `4 / 8 / 12 / 16 / 20 / 24 / 32 / 40 / 48`
- Radius: controls 10–12, cards/groups 12–16, sheets 16–20, pills 999
- Tap: 44×44 minimum
- Easing: `cubic-bezier(0.32, 0.72, 0, 1)` or `cubic-bezier(0.4, 0, 0.2, 1)`
- Duration: 200ms micro, 300ms screen, 400ms only for the signature
- Nav / bars: `backdrop-filter: blur(20px) saturate(180%)` on a translucent surface — **only** on chrome, not on every card

---

## CSS tokens (paste and override `--accent` only)

```css
:root {
  --accent: #007AFF;
  --accent-hover: #0051D5;
  --success: #34C759;
  --warning: #FF9500;
  --danger: #FF3B30;
  --bg: #F2F2F7;
  --surface: #FFFFFF;
  --surface-elevated: #FFFFFF;
  --label: #000000;
  --label-secondary: #3C3C43;
  --label-tertiary: #8E8E93;
  --separator: rgba(60, 60, 67, 0.18);
  --radius: 12px;
  --radius-lg: 16px;
  --tap: 44px;
  --ease: cubic-bezier(0.32, 0.72, 0, 1);
  --font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display",
    "PingFang SC", "Hiragino Sans GB", "Segoe UI", sans-serif;
}

@media (prefers-color-scheme: dark) {
  :root {
    --accent: #0A84FF;
    --accent-hover: #409CFF;
    --success: #32D74B;
    --warning: #FF9F0A;
    --danger: #FF453A;
    --bg: #000000;
    --surface: #1C1C1E;
    --surface-elevated: #2C2C2E;
    --label: #FFFFFF;
    --label-secondary: #EBEBF5;
    --label-tertiary: #8E8E93;
    --separator: rgba(84, 84, 88, 0.65);
  }
}
```

If the product has an explicit theme toggle, mirror the same pairs on a `.dark` / `[data-theme="dark"]` selector. Dark background is OLED black, not `#111` or `#1a1a2e`.

---

## Layout and components

**Page:** max width 600–680px for personal tools; centered; grouped background shows at the edges.

**Navigation:** compact bar or large title. Translucent + blur. Trailing actions are text or a single SF-style symbol, not a button farm.

**Collection:** inset grouped list — rounded card, 1px inner separators, 44–52px rows, chevron for drill-in, value aligned trailing.

**Primary action:** one obvious control, accent fill, 12–16 radius, full width on mobile. Destructive is red text or red fill, never accent.

**Form:** stacked labels above fields, or row + trailing value. Native inputs restyled. No boxed “admin form” with thick borders.

**Overlay:** sheet from bottom on small screens; centered card on large. Dimmed backdrop. Escape and focus trap required.

**Feedback:** toast/banner from the top, short, auto-dismiss. No modal for “saved”.

**Empty / error:** one sentence of what happened + one action. No illustration pile, no apology paragraph.

**Do not default to:** data grid, sidebar + table, card grid of three features, FAB, rainbow status chips.

---

## Implementation

- CSS variables + your own classes, or unstyled primitives (Radix, Base UI, React Aria).
- Konsta UI only when the screen should feel like a native iOS shell (tab bar, navbar, list).
- Do **not** use Ant Design, TDesign, Semi, Arco, MUI, Element, Naive UI, Chakra on these surfaces.
- Keep focus rings visible (`:focus-visible`). Contrast ≥ WCAG AA.
- Mobile first; desktop is the same language, not a different admin layout.

---

## Copy

- Name the action: 开始, 暂停, 保存, 删除 — not Submit / 确定 unless it truly confirms.
- Same verb on the button and the resulting toast.
- User language, not system language (通知, not webhook).
- Sentence case in English. Chinese: short, no 您 unless the product already uses it.
- Errors: what failed + how to fix.

---

## Not Apple (redo if you see these)

- Enterprise table chrome, zebra rows, 6 toolbar icons
- Inter / Plus Jakarta / geometric display + glassmorphism marketing hero
- Second accent, gradient text, glow shadows
- Tiny 32px icons as the only hit target
- Color used to shout for attention on every row
- Liquid glass frosting on content cards
- Hosted Apple font files

---

## Agent checklist

- [ ] Surface is a product, not an ops console
- [ ] One accent named; status colors only for status
- [ ] System font stack; no hosted SF fonts
- [ ] Grouped list / sheet / large title — not a dashboard table
- [ ] 8pt space, ≥44px targets, 12–16 radius
- [ ] Dark = OLED black + iOS dark labels
- [ ] One signature; other motion is 200–300ms ease-out
- [ ] Copy is an action, empty/error tell the user what to do
