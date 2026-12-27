# Docker Compose

After `just setup`, run `just docker-up` from the repository root. Visit
[Studio](http://127.0.0.1:8764/) or [server health](http://127.0.0.1:8765/api/health).
Use `just docker-status` to inspect services, `just docker-logs` to follow output
and `just docker-down` to stop the stack.
The Docker cache volume survives normal shutdown.

Docker includes Rapier by default for set scattering. To omit the physics
package, run `BRICKLIB_SCATTERING=0 just docker-up`. Saved compositions still
render with scattering disabled.

Copy [.env.example](.env.example) to `infra/docker/.env` for port or path overrides. The default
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

Use `just docker-logs` to see batch ranges, elapsed times, process peak RSS and
recycling. After a task, a worker exits at its task limit or a process peak of
1536 MiB (adjust with `--recycle-mib`). Compose restarts it. This threshold
does not limit allocations during a task. On a lost heartbeat check Docker's
memory and exit events. A missing claimant points to a pool or startup problem.

`just test-integration` starts a uniquely named stack on ephemeral ports with
a temporary copy of the example, renders a preview, exports a document and
encodes video at 180p and 2 fps. It removes its own volume and containers.
If startup fails, check Docker Desktop, available ports, the Studio build
and the server logs. API requests without a matching worker will time out.

## Desktop applications

3D export defaults to disabled. For a trusted local installation only, set
`BRICKLIB_ALLOW_3D_EXPORT=1` and a comma-separated `BRICKLIB_EXTERNAL_APPS` in
your ignored `infra/docker/.env`. Use the entry point ID
[`bambu-studio`](../../src/python/libs/external-apps-bambu-studio/README.md) for
Bambu Studio on macOS. Run `just docker-up` from the desktop session. It starts
the host helper and prints its log location. Direct Compose startup cannot
start the desktop helper. Rerun `just docker-up` after restarting Docker Desktop.

Keep both ports bound to loopback. Anyone authorized to open the scene can
recover the geometry from the desktop application. Remove both settings and
rerun `just docker-up` to disable future launches. The [native launcher](../native/README.md)
has independent settings and supports Blender Cycles. The Docker image omits Blender.
