# Native Studio and server

After `just setup`, run `just native-up` from the repository root on macOS or
Linux. The command starts the Python server and Vite in the background and
waits for [Studio](http://127.0.0.1:8764/) to proxy the server health check.
Vite reloads Studio as you edit it. Use `just native-status` to see both URLs,
`just native-logs` to follow output and `just native-down` to stop both processes
and their workers. Logs and launcher state live under `build/native/`.

Copy [.env.example](.env.example) to `infra/native/.env` to customize startup.
Restart after changes. Shell variables override the file. The standalone
`just server` and `just studio` commands still use the shell environment.

- Set `BRICKLIB_SOURCE` to a directory containing `project/` and its sibling
  libraries. Relative paths start at `infra/native/`. The default is the
  bundled example. The server writes edits directly to these files.
- Set distinct `BRICKLIB_PORT` and `STUDIO_PORT` values for the server and Studio.
  Both listen on IPv4 loopback.
- Scattering is included by default. Set `BRICKLIB_SCATTERING=0` to omit Rapier.
  Video export requires FFmpeg on PATH.
- Native workers use the project's orchestration settings and the host cache.
  Use `BRICKLIB_CACHE_ROOT` to override the cache directory.

## Cycles

Install [Blender with Cycles](../../docs/public/reference/rendering.md#optional-blender-installation)
and optionally set `BRICKLIB_BLENDER` to the executable. Studio reports Cycles
availability through the server. Scene presets select the engine for each view.
`BRICKLIB_CYCLES_DEVICE=AUTO` prefers Metal and falls back to CPU. Use `METAL`
or `CPU` to require a device. Each rendering worker can keep its own Blender
process for two idle minutes. Set `BRICKLIB_CYCLES_PERSISTENT=0` to release it
after each view.

## Desktop applications

Only on a trusted machine, set `BRICKLIB_ALLOW_3D_EXPORT=1` and list allowed
plugins in `BRICKLIB_EXTERNAL_APPS`, separated by commas. For example, use
`bambu-studio` for [Bambu Studio](../../src/python/libs/external-apps-bambu-studio/README.md).
The native server launches applications directly in your desktop session.
Desktop applications receive a copy of the model geometry.
