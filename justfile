set shell := ["sh", "-eu", "-c"]
set positional-arguments
export CDPATH := ""

default:
    @just --list

# Install all locked dependencies within their language workspaces.
setup:
    uv sync --locked --all-packages --project src/python
    cd src/typescript && pnpm install --frozen-lockfile

uv *args:
    cd src/python && exec uv "$@"

pnpm *args:
    cd src/typescript && exec pnpm "$@"

# Preserve paths relative to the repository root.
_run +args:
    exec uv run --locked --project src/python --all-packages "$@"

format:
    just _run ruff check --fix src/python tests tools
    just _run ruff format src/python tests tools

lint:
    just _run ruff check src/python tests tools
    just _run ruff format --check src/python tests tools

architecture:
    just _run python tools/architecture/check.py
    node tools/architecture/identifiers.mjs

check: lint architecture
    just _run python tools/contracts/check.py
    just pnpm --filter studio exec tsc --noEmit

studio-build:
    just pnpm --filter studio build

test-python: studio-build
    just _run python -m unittest discover -s tests

test-studio:
    just pnpm --filter studio test

test-contracts:
    just _run python -m unittest discover -s tests -p test_contracts.py
    just _run python tools/contracts/check.py

test: test-python test-studio

verify: check test example-check

cli *args:
    just _run brickcli "$@"

server *args:
    BRICKLIB_PROJECT_DIR="${BRICKLIB_PROJECT_DIR:-examples/basic/project}" just _run brickserver "$@"

studio:
    just pnpm --filter studio dev

example-check:
    just cli project --project-dir examples/basic/project validate
    just cli project --project-dir examples/basic/project manual validate three-block-line
    just cli project --project-dir examples/basic/project manual validate set-001-three-block-line --set set-001
    just cli project --project-dir examples/basic/project document validate instruction-book --set set-001

submodules-init:
    git submodule update --init -- projects/at-sets

at-sets-check:
    just _run python tools/contracts/check_models.py projects/at-sets/assets
    just cli project --project-dir projects/at-sets/project validate
    just cli project --project-dir projects/at-sets/project manual validate window-floor-connector-demo
    just cli project --project-dir projects/at-sets/project document validate window-floor-connector-demo

test-render:
    mkdir -p build
    just cli project --project-dir examples/basic/project render brick brick-01-default --output-file build/native.png

_compose +args:
    exec docker compose -f infra/docker/compose.yaml "$@"

docker-up: studio-build
    just _compose build server
    just _run python tools/integration/docker_up.py

docker-logs:
    just _compose logs --follow

docker-down:
    just _compose down

docker-status:
    just _compose ps --all

native_env := if path_exists("infra/native/.env") == "true" {
    "infra/native/.env"
} else {
    "infra/native/.env.example"
}

native-up:
    exec uv run --no-sync --project src/python --env-file "{{native_env}}" python tools/integration/native.py up

native-down:
    exec src/python/.venv/bin/python tools/integration/native.py down

native-status:
    exec src/python/.venv/bin/python tools/integration/native.py status

native-logs:
    tail -n 100 -f build/native/launcher.log

# Use a disposable project and isolated Compose resources.
test-integration: studio-build
    just _run python tools/integration/compose.py

# Run against an already running example stack with local Chrome.
test-browser:
    node src/typescript/apps/studio/tests/browser.mjs

# Opt in to the physics engine only for scattering generation.
scatter-cli *args:
    exec uv run --locked --project src/python --all-packages --extra scattering brickcli "$@"

scatter-server *args:
    BRICKLIB_PROJECT_DIR="${BRICKLIB_PROJECT_DIR:-examples/basic/project}" exec uv run --locked --project src/python --all-packages --extra scattering brickserver "$@"
