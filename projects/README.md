# External projects

`just submodules-init` checks out the pinned [at-sets](at-sets) repository.
GitHub SSH access is required. The checkout contains asset definitions and project
sources. Its `assets/.gitignore` deliberately excludes `assets/bricks/`. Supply
the authorized local .3mf model files there before running `just at-sets-check`.
Keep the filenames unchanged. Each geometry references its own model path.

Leave `old/` untouched. Keep model files local. To open this project in Compose,
set `BRICKLIB_SOURCE` to the absolute path of this checkout's `projects/at-sets`.
The default development and verification commands use only the bundled example.
