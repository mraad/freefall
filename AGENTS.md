# Repository Guidelines

## Project Structure

- `src/freefall/` contains the Python brain, CLI, model providers, and action executor. Python tests live in `tests/`.
- `app/Sources/` holds the Swift macOS app, client, and core modules. Matching test suites live in `app/Tests/`. Use `app/Resources/` for bundled resources and `assets/` for repository artwork.
- `clients/` is the Rust workspace for shared code and the Windows and Linux clients.
- For wire changes, edit `protocol/freefall-protocol.v1.json` first, update the brain and clients together, then run `make test-protocol`.

## Build and Run

Run commands from the repository root.

- `make venv` creates `.venv` and installs development dependencies.
- `make demo` runs a scripted CLI dry run without an API key.
- `make app-debug` builds the macOS app. Launch it with `make open`.
- `make build-clients` builds the Rust workspace in release mode.

## Coding Style

Use four spaces per indentation level and UpperCamelCase for types. Use `snake_case` for Python and Rust functions and `lowerCamelCase` for Swift methods. Python and Rust use a 120-character line width. Run `make fmt` for Ruff and rustfmt, then `make ci-lint` to check formatting and lint rules.

## Testing

- Run `make test-brain` for pytest. Name files `tests/test_<feature>.py` and functions `test_<behavior>`.
- Run `make test-clients` for Rust `#[test]` cases and `make test-swift` on macOS for Swift Testing suites such as `ElementTableTests`.
- Keep tests offline with fake providers, synthetic frames, and mock transports. Never inject real input.
- `make ci-python` enforces 80.11% Python line coverage on macOS. Linux and Windows report coverage without a minimum.

## Safety

Keep dry run as the default. Route Python input through `act/executor.py`, the safety gate, and the kill switch. Preserve double-Esc cancellation and confirmation for sensitive actions. Never read secure text fields or commit secrets.

## Commits and Pull Requests

Recent commits often start with a release or component name followed by a concrete summary. For example, `Windows MSI: verify the Start menu entry`.

Follow `.github/pull_request_template.md`. Explain what changed and why, link the issue with `Fixes #NNN`, and identify overlapping work. List commands, platforms, and untested cases. Pin and justify new dependencies, update affected documentation, and run `make ci` before merging.
