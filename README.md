# Incident Triage Agent

[English](README.md) · [Español](README.es.md)

A Python 3.11+ MVP for investigating order-processing incidents, proposing a narrowly scoped patch and checking it with independent pytest execution. It compares an explicit tool-using agent loop with a **single-shot baseline** using the same configurable model and total token budget.

Built with the official OpenAI SDK, Pydantic and pytest. No agent framework. The complete test suite and scripted benchmark run offline without an API key.

## Overview & architecture

```text
Incident report
  ├─ Iterative agent: inspect → propose → allowlisted edit → public tests → repeat
  └─ Single-shot baseline: supplied context → one structured response → apply
                               │
                 JSON audit + before/after SHA-256
                               │
           External grader: clean copy → public tests → hidden tests
                               │
                 Per-run evidence + benchmark summary
```

| Component | Responsibility |
| --- | --- |
| `src/agent/core.py` | Explicit reasoning/tool orchestration, strict input/output validation, iteration and token limits, final public-test verification |
| `src/agent/baseline.py` | One structured model call; no tools, retries or execution feedback |
| `src/agent/provider.py` | OpenAI adapter, key configuration and conservative request-budget reservation |
| `src/tools/` | Workspace-relative file inspection, exact write allowlist and fixed pytest subprocess |
| `src/telemetry/audit_logger.py` | Pydantic-validated JSON with sorted keys and atomic replacement after each recorded step |
| `benchmark/` | Single-fault fixtures, scripted offline provider, independent grading and quantitative reports |
| `tests/` | Agent, provider, filesystem boundaries, grading, baseline and full offline CLI tests |

The tools are `list_files`, `read_file`, `search_code`, `write_file` and `run_tests`. **Only `orders.py` can be edited**. The agent cannot declare its own success: normal completion triggers a public-test run even if it claims the patch already works. The external evaluator then determines overall success separately.

## Quickstart — offline first

Run commands from the repository root. Python **3.11+** is required; CI covers 3.11, 3.12 and 3.13.

### Create an isolated environment

```sh
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell instead:
# .venv/Scripts/Activate.ps1

python -m pip install -r requirements.lock.txt
python -m pip install --no-deps -e .
python -m pip check
```

`requirements.lock.txt` pins the validated runtime/test dependency versions; editable installation uses the standard isolated build backend. `benchmark/` is a repository-side evaluation harness, so run it from the root checkout rather than treating it as a standalone installed package.

### Tests and full offline benchmark

```sh
python -m pytest -q -ra
python -m benchmark.evaluate --offline
```

The second command evaluates all **five incidents × two modes = ten independent runs**. It writes local JSON and Markdown reports under `logs/benchmarks/` and detailed audit records under `logs/runs/`. These generated artifacts are ignored by Git.

Other supported invocations:

```sh
python -m benchmark.evaluate --offline --incident 01_item_quantities.json --mode baseline
python -m benchmark.evaluate --offline --runs 2 --mode agent
python benchmark/evaluate.py --offline
python benchmark/demo.py
```

`benchmark/demo.py` runs the offline demonstration. The `triage` console command is the **live** single-incident entrypoint; it does not have an offline flag.

## Guardrails & evaluation

### File and execution boundaries

- Paths must remain relative to the workspace; absolute paths, traversal, evaluation-only paths, symlinks/reparse points and hardlinks are rejected.
- Read operations restrict extensions and size; writes require the exact `orders.py` allowlist and a 32 KB UTF-8 size limit.
- Pydantic rejects unknown fields and validates tool arguments and outputs.
- `run_tests` executes a fixed Python/pytest command without a shell or model-supplied arguments. Its environment excludes API credentials, plugin autoload is disabled and execution has a timeout.
- Each evaluation starts from a fresh fixture copy with one deterministic defect. Temporary evaluation workspaces are removed when their context exits.

**This is a file-access boundary for trusted local fixtures, not an OS security sandbox.** Executed Python can still access host resources or the network. The timeout kills the pytest process but does not guarantee killing all descendants. Untrusted code requires separate container/VM isolation and resource/network controls. File-boundary checks assume no concurrent hostile modification.

### Five independent incident scenarios

| Incident | Injected defect | Hidden-test focus |
| --- | --- | --- |
| `01_item_quantities.json` | Subtotal ignores quantities | Additional quantities and input validation |
| `02_shipping_threshold.json` | Free-shipping threshold uses the wrong boundary | Exact threshold and surrounding values |
| `03_refund_history.json` | Refund availability ignores earlier refunds | Successive refunds and remaining balance |
| `04_discount_rounding.json` | Discount rounds per unit instead of on the aggregate | Decimal discounts and rounding combinations |
| `05_invalid_state_transition.json` | Cancellation/refund bypasses state checks | Invalid and repeated state transitions |

Amounts use integer cents. Shipping is free at **5000 cents inclusive**. Discounts use finite Decimal percentages in `[0, 100]`, applied to the aggregated subtotal and rounded once with `ROUND_HALF_UP`. Cancellation permits `PAID → CANCELLED`; refund permits `PAID/SHIPPED → REFUNDED`.

All public regression tests remain visible in every fixture. Hidden tests live outside the agent workspace and are never supplied through its tools or conversation. They are *held out from the agent*, not confidential from a human reading this public repository.

After interaction ends, the grader creates a **new clean copy**, transfers only the patched `orders.py`, restores trusted tests/configuration and runs public and hidden suites independently. A test demonstrates that a patch overfitting the public example can pass public tests and still fail hidden evaluation.

`status="validated"` describes public validation at completion. Overall benchmark success is `metadata.evaluation_success`, requiring both `public_tests_passed` and `hidden_tests_passed`. Do not infer repair success from a CLI exit code alone: the benchmark CLI can finish successfully while recording failed candidate repairs. CI checks the report outcomes explicitly.

### Agent versus `single_shot_baseline`

The agent discovers context and test feedback through tools. The baseline receives only the incident description, full `orders.py` and the incident's target public test, then makes **exactly one** structured call returning `{ "content": "..." }`. Invalid JSON or an invalid patch fails without retry.

Both modes use fresh private copies, the same configured model, the same total token budget, the same write boundary and the same external grader. Initial context differs deliberately. Maximum generation is capped at 2048 tokens per agent turn and 8192 for the baseline's full-file answer. This is a controlled MVP comparison, not a statistically conclusive model ranking.

## Quantitative offline results

<!-- OFFLINE_RESULTS -->
| Mode | Overall repairs | Mean scripted calls | Tokens | Mean latency |
| --- | --- | --- | --- | --- |
| agent | 5/5 (100%) | 5 | 0 | 2.595 s |
| single_shot_baseline | 5/5 (100%) | 1 | 0 | 1.270 s |

Audited on 2026-12-01; full per-incident evidence: [docs/OFFLINE_BENCHMARK.md](docs/OFFLINE_BENCHMARK.md).
<!-- /OFFLINE_RESULTS -->

**The offline provider is a programmed oracle that applies the reference solution.** Its pass rates validate orchestration, patching, isolation checks, grading and reporting; they are **not evidence that an LLM solved these incidents**. Both modes receive this scripted solution, so equal offline success is expected. Offline tokens are exactly zero and no API is called. Monetary estimates remain `N/A` when pricing is not configured; no model scores or token costs are fabricated.

For live experiments, report per-incident outcomes, repetitions, model, actual SDK token counts, configured rates and latency before claiming one approach outperforms the other.

## Optional live OpenAI mode

Offline commands do not require credentials. To opt into actual model calls, set environment variables in your terminal:

```powershell
$env:USE_REAL_LLM = "true"
$env:LLM_PROVIDER = "openai"
$env:LLM_MODEL = "gpt-4.1-mini"
# Set OPENAI_API_KEY to your own key outside tracked files.
# The SDK adapter also accepts legacy API_KEY when OPENAI_API_KEY is unset/empty.

python -m benchmark.evaluate --runs 1
python -m benchmark.evaluate --incident 04_discount_rounding.json --mode all
triage benchmark/incidents/03_refund_history.json
```

On POSIX shells, use `export USE_REAL_LLM=true
export LLM_PROVIDER=openai`, `export LLM_MODEL=gpt-4.1-mini` and configure `OPENAI_API_KEY` in your shell/secret manager. Standard `OPENAI_API_KEY` takes precedence over legacy `API_KEY`. An absent key produces a configuration error before the client is created. No live calls were made for this publication.

The selected model must support tool calling and Structured Outputs. The adapter uses the official SDK's Chat Completions interface with **no implicit SDK retries**. `.env.example` documents variables with an empty key; `.env` files are not loaded automatically.

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Preferred live credential; never needed for offline execution |
| `API_KEY` | Backward-compatible credential fallback |
| `LLM_PROVIDER` | Only `openai` is supported in this MVP |
| `LLM_MODEL` | Required live model identifier |
| `INPUT_COST_PER_MILLION` | Optional current USD input-token rate for your chosen model |
| `OUTPUT_COST_PER_MILLION` | Optional current USD output-token rate for your chosen model |

Benchmark flags: `--mode all\|agent\|baseline`, `--incident <filename.json>`, `--runs N`, `--max-iterations N`, `--token-budget N` and `--log-root <directory>`.

`triage --target <trusted-repository>` supports a custom fixture; otherwise it seeds the selected benchmark incident. The single-incident CLI retains its workspace under `logs/workspaces/` for local inspection.

## Auditability & budget controls

Each JSON run includes the incident, mode, ordered steps, validated arguments/results, timings, actual SDK token usage and optional estimated cost. File writes record **before/after SHA-256**; initial/final fingerprints support change inspection. The baseline is labeled `mode="single_shot_baseline"`.

Serialization uses sorted keys, stable sequence numbers and atomic file replacement. **Run IDs, timestamps, responses and latency vary**, so whole runs are not byte-identical. Hashes identify file contents; this is not a signed, append-only or tamper-proof log. Abrupt termination can leave an action in progress. No private model chain-of-thought is requested or recorded. Avoid placing credentials or sensitive data in incident reports/source files because allowed file content can enter prompts and local audit records.

Before a model call, a conservative UTF-8 byte estimate plus protocol margin reserves input capacity; generation is limited by the remaining local budget. Actual token usage is counted afterward. Both iteration and budget exhaustion have explicit statuses. This is a local execution guardrail, **not a billing guarantee**: provider overhead can differ. Cost is computed only from the rates you configure, never invented.

## Continuous integration & project hygiene

[Python CI](https://github.com/HiroNk11/incident-triage-agent/actions/workflows/ci.yml) runs pytest and verifies all ten offline benchmark outcomes on pushes and pull requests across Python 3.11–3.13. Credentials are blank and no live model call is required.

`.gitignore` excludes virtual environments, bytecode, pytest caches, editable-install metadata, `.env` files, local logs/benchmark outputs, build files and coverage artifacts. Only the empty-key `.env.example` is published. The reviewed benchmark summary in `docs/` is intentional evidence; raw local run logs/workspaces remain untracked.

The isolated project's tests exercise the intentionally broken fixtures. Run `python -m pytest` from the root; running pytest recursively on every fixture without the configured `testpaths` would collect deliberately faulty examples outside the main suite.

## FinOps / Costos

[Default-safe external services, offline operation and hosting limits / Proveedores externos, ejecución offline y límites de hosting](FINOPS.md).

Explicit billing opt-in / Habilitación explícita de consumo: `USE_REAL_LLM=true`. Without it, CLI and benchmark use the offline oracle; setting an API key alone is insufficient. / Sin este flag se usa el oráculo offline; una API key sola no habilita consumo.
