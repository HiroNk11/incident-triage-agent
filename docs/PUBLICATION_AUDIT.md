# Publication audit

Date: 2026-12-01.

## Scope and inspection

Reviewed the complete first-party tree: agent orchestration/baseline/provider/models, tool filesystem/patcher/test runner, audit logger, fixture mutations, five incident definitions, public and hidden test suites, evaluator/demo entrypoints, project metadata, dependency lock and environment/ignore files.

The MVP uses `src/` for installed packages. Incident definitions are in `benchmark/incidents/`, not a second root `incidents/` folder. Evaluation fixtures are separate from the root pytest testpaths.

## Verified local results

- Python 3.11 isolated `.venv`, locked dependencies and editable installation.
- `python -m pip check`: no broken requirements.
- `python -m pytest -q -ra`: **27 passed, 1 skipped**, no failures. The skip is the symlink test: the Windows account lacks symlink creation privileges. CI runs the suite on Ubuntu, where this platform limitation does not apply.
- `python -m benchmark.evaluate --offline --log-root logs/publication-audit`: **10/10 successful repairs**, all public and hidden suites passing; zero tokens and no model/API requests.
- See `OFFLINE_BENCHMARK.md` for measured per-mode/per-incident latency. The oracle is programmed; these are pipeline metrics, not LLM performance claims.

## Changes

- Rewrote README in professional technical English, with exact offline/live commands, architecture, guardrails, independent grading, reproducible metrics and limitations.
- Standardized preferred live credential as `OPENAI_API_KEY`, preserving legacy `API_KEY`. Added tests for precedence, fallback and missing-key failure before SDK client construction. No live API call was made.
- Updated the offline CLI test to explicitly remove both credential variables and made benchmark pass labels English.
- Expanded `.gitignore` for env variants (keeping only empty-key `.env.example`), caches, environments, logs, local benchmark/coverage/build artifacts and temporary files.
- Added Python CI for push/PR/manual dispatch across 3.11, 3.12 and 3.13. It runs pytest plus all ten offline benchmark outcomes, checking success flags and zero tokens rather than relying on the benchmark CLI exit code alone.

## Security and claim review

Project text files, including pre-existing local logs, were scanned for common API-token/private-key patterns and nonempty environment credentials. No candidate real credentials were found. Test keys are clearly dummy values used with a mocked SDK. A pattern scan is evidence of this review, not a guarantee that every possible secret format can be detected. Generated logs, workspaces and dependencies are excluded from publication.

The file sandbox is not OS/container isolation. Executed Python remains trusted. Hidden tests are outside model tools, not a defense against hostile Python independently accessing the host. SHA-256 fingerprints verify file contents; the JSON audit is neither a signature nor tamper-proof storage. Stable serialization does not make timestamps, IDs or whole runs deterministic. Token estimation is a local budget check rather than a billing guarantee.

## Publication destination

Public source: https://github.com/HiroNk11/incident-triage-agent

Branch: `main`. Topics: python, ai-agents, openai, pydantic, pytest, audit-logging, benchmarking, llm-evaluation.

Only this MVP is changed; the portfolio and other application repositories are untouched.
