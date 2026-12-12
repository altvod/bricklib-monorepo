# Bricklib Studio

Run `just server` and `just studio` in separate shells. Vite serves port 8764
and forwards /api to the native server on 8765. `just studio-build` emits dist
for the Compose proxy or `brickserver --ui`.

Start at [main.ts](src/main.ts). [API calls](src/api.ts), [English messages](src/i18n/en.ts)
and [icons](src/icons.ts) use TypeScript. Existing feature modules remain ES modules
in JavaScript so they can be typed incrementally. The editor entry point wires
callbacks for individual panels. Keep shared draft normalization and controls
independent of panel ownership. The stylesheet imports groups in cascade order.
Vite embeds the [SVG sprite](src/icons.svg) into the HTML shell at build time.

Run `just test-studio` for API tests and `just test-browser` against a running
example stack with Chrome. The Python verification includes source-level
regression checks. See [source editing](../../../../docs/internal/architecture/ui-source-editing.md).
