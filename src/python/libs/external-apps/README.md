# bricklib-external-apps

[The public interface](src/bricklib_external_apps/api.py) describes reusable models
made of named triangle arrays in millimeters, materials and placed instances.
An assembled scene preserves relative poses. Loose instances are independent.

Implement ExternalApp in a separate package, declare a display name and supported
capabilities, and register its class under the Python entry point group
`bricklib.external_apps`. The entry point name is the deployment allowlist ID.
Check local availability without launching anything. Call the cancellation check
before irreversible actions. Return a warning string or an empty string on success.
Raise an exception with a user-facing message on failure. Plugins execute trusted
code as the desktop user.

In native mode the server calls the plugin. In Compose the launcher starts a
[companion](../../../../tools/integration/docker_up.py) on the host. A private
temporary directory shared only with the server carries the catalog, short-lived
JSON requests with base64 little-endian float64 triangles and status replies.
The companion checks that each request still exists and has not expired before
launch. Stopping the server ends the companion. Restart with `just docker-up`.

Run `just architecture` and `just test-python` from the repository root.
