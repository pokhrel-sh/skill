---
name: eliminate-unnecessary-react-renders
description: Find which React components re-render without need, why, and remove the cause through state placement, composition, React Compiler or targeted memoisation. Use when typing lags in a large form, the Profiler lights up the whole tree, React.memo seems to do nothing, or a context update re-renders everything. Not for effects that loop; see fix-react-effect-misuse.
license: MIT
metadata:
  subcategory: react
  technologies: react, react-compiler
  stage: optimize
  level: mid
  environment: browser
  tools: react devtools profiler, chrome devtools, eslint
  outputs: before and after profiles, restructured components, compiler rollout plan
  related: fix-react-effect-misuse, choose-react-state-management, improve-interaction-to-next-paint, virtualize-long-lists-and-tables, record-performance-traces-in-devtools
  version: '1.0'
  provenance: original
---

# Eliminate unnecessary React renders

End state: the slow interaction commits only the components whose output changed, shown by a before and after profile of the same interaction on a production-mode build.

## Discover

- `npm ls react babel-plugin-react-compiler`. If the compiler already runs, hand-written `useMemo` is rarely the fix; look for components it skipped.
- In React DevTools, Profiler settings, enable "Record why each component rendered while profiling". Record one interaction, not a session.
- Judge by commit duration, not render count. Hundreds of 0.05 ms renders cost less than one 40 ms render.

Development timings are inflated and StrictMode renders twice. For real numbers, alias `react-dom/client` to `react-dom/profiling` in a production build.

## Workflow

1. **Rank commits** by duration and open the "why did this render" reason on the widest bar: hook changed, props changed, context changed, or parent rendered.
2. **Parent rendered: move state down.** Extract the input and its `useState` into a child so siblings are outside the subtree. This removes the cause with no memoisation.
3. **State must stay high: pass the expensive part as `children`.** Elements created by the grandparent keep their identity, so React bails out of them.

   ```tsx
   function ScrollShell({ children }: { children: React.ReactNode }) {
     const [y, setY] = useState(0);
     return <div data-y={y} onScroll={e => setY(e.currentTarget.scrollTop)}>{children}</div>;
   }
   ```

4. **Context changed: split it** into a rarely changing value (dispatch, config) and a hot value, or move the hot value to a store with selectors.
5. **Turn on React Compiler** when the pattern is widespread. Start with `compilationMode: 'annotation'` and `"use memo"` on the profiled components, then widen.
6. **Memoise by hand** only where the compiler is unavailable: `memo` on the child plus stable identities for every object, array and function prop. One unstable prop cancels it.

## Pitfalls

- **`memo` does not block context.** A memoised consumer still renders whenever the provider's `value` identity changes, and `value={{ user }}` is new on every provider render.
- **The compiler skips silently.** A component that breaks the Rules of React is left uncompiled, with no build failure by default. Run `eslint-plugin-react-hooks` v7 recommended rules and look for the "Memo" badge in DevTools.
- **Interior-mutability libraries freeze under memoisation.** React Hook Form `watch()` is the documented case (use `useWatch`); the `incompatible-library` lint flags the known list.
- **A component declared inside another component** is a new type each render, so it remounts and loses state. That looks like lost focus, not slowness.
- **`key={Math.random()}` or index keys on reordered rows** produce unmount and mount work the Profiler reports as ordinary renders.
- **Vite 8's React plugin no longer runs Babel.** Pasting an old `babel: { plugins: [...] }` option has no effect; use the plugin's `compiler` option or `reactCompilerPreset` with `@rolldown/plugin-babel`.

## Verify

- Re-record the identical interaction at 4x CPU throttling. Longest commit falls and untouched siblings show "Did not render".
- Type, scroll, toggle and submit in the browser. Stale text or a counter that stops updating means something was memoised on the wrong inputs.
- With the compiler on, add `"use no memo"` to a suspect component: if the bug vanishes, that component violates a rule and needs repair, not permanent opt-out.

## References

- [React Compiler: debugging and troubleshooting](https://react.dev/learn/react-compiler/debugging)
- [React `memo` reference](https://react.dev/reference/react/memo)
- [eslint-plugin-react-hooks: incompatible-library](https://react.dev/reference/eslint-plugin-react-hooks/lints/incompatible-library)
- [@vitejs/plugin-react compiler setup](https://github.com/vitejs/vite-plugin-react/tree/main/packages/plugin-react#react-compiler)
