---
name: implement-dark-mode-and-theming
description: Add light, dark and brand themes with semantic tokens, color-scheme and light-dark(), a three-way user preference and no flash on load. Use when the page flashes white before turning dark, scrollbars and inputs stay light, the toggle disagrees with the OS setting, a theme script is blocked by CSP, or colours are hard-coded per component.
license: MIT
metadata:
  subcategory: css
  technologies: css, javascript, design-tokens
  stage: implement
  level: mid
  environment: browser
  tools: chrome devtools rendering tab, playwright, axe
  outputs: theme tokens, preference script, themed screenshots
  related: build-accessible-color-system, build-design-token-pipeline, debug-hydration-mismatches, architect-css-with-cascade-layers, deploy-content-security-policy
  version: '1.0'
  provenance: original
---

# Implement dark mode and theming

End state: components name roles rather than colours, native controls match, the choice of system, light or dark persists, and the first painted frame is already right.

## Workflow

1. **Replace raw colours with roles**: `--surface`, `--surface-raised`, `--text`, `--text-muted`, `--border`, `--accent`, `--on-accent`. If a component needs a colour with no role, add a role.
2. **Set `color-scheme`**, which themes scrollbars, form controls and the default canvas, then define both values in one place:

   ```css
   :root {
     color-scheme: light dark;
     --surface: light-dark(#ffffff, #14161a);
     --text: light-dark(#1b1d21, #e7e9ee);
   }
   :root[data-theme="light"] { color-scheme: light; }
   :root[data-theme="dark"] { color-scheme: dark; }
   body { background: var(--surface); color: var(--text); }
   ```

   `light-dark()` follows `color-scheme`, not the media query, so the attribute alone switches everything.
3. **Store three states.** "System" is the absence of the attribute. A two-state toggle permanently overrides the OS on first click.
4. **Apply before paint** with a blocking inline script in `<head>`:

   ```html
   <meta name="color-scheme" content="light dark">
   <script nonce="NONCE">
     try { const t = localStorage.getItem('theme'); if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t; } catch {}
   </script>
   ```

   If pages are rendered per request, a cookie and a server-set attribute avoid the script entirely.
5. **Sync open tabs** through the `storage` event, and update `<meta name="theme-color">`.
6. **Handle content that ignores CSS**: images on white backgrounds, charts, embedded maps, syntax highlighting, and email previews.

## Pitfalls

- **`light-dark()` without `color-scheme: light dark`** always returns the light value.
- **Framework hydration complains** about the attribute added by the script. Suppress on `<html>` only.
- **A theme rendered into cached HTML** serves one visitor's choice to others. Keep it client-side or key the cache on it.
- **Inverting the palette fails contrast.** Dark surfaces usually need lighter, less saturated accents and elevation shown by lighter surfaces, since shadows vanish.
- **`transition: background-color` on `*`** animates every element at each toggle and on load. Disable transitions for one frame while switching.
- **Forced-colours mode discards your backgrounds and shadows.** Boundaries drawn only with `box-shadow` disappear; keep a transparent border, which becomes visible there.
- **An iframe whose `color-scheme` differs from the parent** is given an opaque canvas instead of a transparent one.
- **CSP blocks the inline script** quietly for users in production while development works. Use a nonce or hash.

## Verify

- Set the OS to dark, choose Light in the app, then hard reload with CPU throttling and a filmstrip: no dark frame. Repeat for the reverse.
- Capture key pages in Playwright with `colorScheme` `light` and `dark`, and in `forcedColors: 'active'`.
- Run contrast checks in both themes, including placeholder, disabled, focus ring and link states.
- Toggle with a second tab open and with a select menu expanded.
- Search built CSS for hex values outside the token file.

## References

- [light-dark()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/color_value/light-dark)
- [color-scheme](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/color-scheme)
- [forced-colors](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/forced-colors)
