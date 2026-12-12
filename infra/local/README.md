# Local Compose

After `just setup`, run `just local-up` from the repository root. Visit
[Studio](http://127.0.0.1:8764/) or [server health](http://127.0.0.1:8765/api/health).
Use `just local-logs` and `just local-down` to inspect or stop the stack.
The local cache volume survives normal shutdown.

Copy .env.example to .env here for local port or path overrides. The default
source root is examples/basic. To edit a different project use the absolute path
of its parent as BRICKLIB_SOURCE. That directory must contain project/ and its
linked libraries. All referenced files must be available inside the mount.
The server mounts the parent at /data with write access. Workers see the same
source read-only. Each service sees the shared cache at /cache.

Caddy serves Studio and proxies /api to the server. Host ports bind only to
loopback. The private task listener has no host port. Keep the network private.
Workers use OSMesa software rendering and FFmpeg. Compose starts one render and
one video process. Use `docker compose -f infra/local/compose.yaml up -d --scale worker-render=2`
for another render process. Native worker counts and OpenGL settings come from
the project. Compose uses the named render and video pools for capabilities
and controls process counts separately.

`just test-integration` starts a uniquely named stack on ephemeral ports with
a temporary copy of the example, renders a preview, exports a document and
encodes video at 180p and 2 fps. It removes its own volume and containers.
If startup fails, check Docker Desktop, available ports, the Studio build
and the server logs. A local API without a matching worker will time out.
