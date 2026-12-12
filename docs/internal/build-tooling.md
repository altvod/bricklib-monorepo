# Build and verification

The migration was exercised on Apple Silicon with just 1.58, uv 0.12.12,
Python 3.14, Node 26, pnpm 11.25 and Docker Desktop with Compose. Install Git,
just, uv, Node and pnpm first. Use Node 26 for the direct TypeScript imports
in Node tests. Run `just setup` for a frozen install in both workspaces.
A standalone pnpm installation works without Corepack.

Use `just uv …` and `just pnpm …` to run native tools in their workspace.
`just cli …` keeps paths relative to the repository root. The CLI moved HTTP
startup to `brickserver`. A Python virtual environment with all workspace members
is created under src/python/.venv. Use this interpreter for the IDE.

| Command | Coverage |
| --- | --- |
| `just verify` | Ruff, package and module dependencies, contract links, TypeScript, Studio build, Python and Node tests, example validation |
| `just test-render` | Native 3MF import and OpenGL rendering. Requires a graphical session on macOS. |
| `just test-integration` | Isolated Docker stack, preview, DOCX and low-resolution MP4 through the Studio proxy |
| `just test-browser` | Local Chrome opens the example asset and switches panels on an existing example stack |
| `just at-sets-check` | Private model presence, project, demonstration manual and document configuration |

The Python tests include a temporary loopback HTTP listener. Native video exports
need FFmpeg on PATH. The workspace pins PyOpenGL 3.1.10 to override pyrender's
older transitive pin. Recheck both native and headless rendering when changing it.
A full test run never needs the external submodule.
