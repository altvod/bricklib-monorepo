# Local Compose

After `just setup`, run `just local-up` from the repository root. Visit
[Studio](http://127.0.0.1:8764/) or [server health](http://127.0.0.1:8765/api/health).
Use `just local-logs` and `just local-down` to inspect or stop the stack.
The local cache volume survives normal shutdown.

Run `BRICKLIB_SCATTERING=1 just local-up` to build with optional set scattering.
The server simulates the pile during generation. The normal image can render
saved compositions without the optional physics package.

Copy .env.example to .env here for local port or path overrides. The default
source root is examples/basic. To edit a different project use the absolute path
of its parent as BRICKLIB_SOURCE. That directory must contain project/ and its
linked libraries. All referenced files must be available inside the mount.
The server mounts the parent at /data with write access. Workers see the same
source read-only. Each service sees the shared cache at /cache.

Caddy serves Studio and proxies /api to the server. Host ports bind only to
loopback. The private task listener has no host port. Keep the network private.
Compose starts one assembly worker, two OSMesa render workers and one FFmpeg
encoder. Set `BRICKLIB_RENDER_WORKERS=1` for a smaller machine. The named pools
in the project's orchestration config supply capabilities. Compose controls the
process counts independently of the native worker counts.

Use `just local-logs` to see batch ranges, elapsed times, process peak RSS and
recycling. After a task, a worker exits at its task limit or a process peak of
1536 MiB (adjust with `--recycle-mib`). Compose restarts it. This threshold
does not limit allocations during a task. On a lost heartbeat check Docker's
memory and exit events. A missing claimant points to a pool or startup problem.

`just test-integration` starts a uniquely named stack on ephemeral ports with
a temporary copy of the example, renders a preview, exports a document and
encodes video at 180p and 2 fps. It removes its own volume and containers.
If startup fails, check Docker Desktop, available ports, the Studio build
and the server logs. A local API without a matching worker will time out.
