# Studio and server launchers

Run `just setup` from the repository root, then choose a launcher.

| Operation | [Docker](docker/README.md) | [Native](native/README.md) |
| --- | --- | --- |
| Start | `just docker-up` | `just native-up` |
| Check status | `just docker-status` | `just native-status` |
| Follow logs | `just docker-logs` | `just native-logs` |
| Stop | `just docker-down` | `just native-down` |
| Settings | `infra/docker/.env` | `infra/native/.env` |

Each launcher reads its own ignored file. Start from the adjacent `.env.example`
for overrides. Shell variables take precedence. Both default to Studio on
127.0.0.1 port 8764 and the server on port 8765. Stop one before starting the
other or choose different ports. Both allow edits to the selected project and
assume a trusted desktop user.
