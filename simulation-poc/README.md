# PENTAGON Simulation POC

An isolated, deterministic proof of concept for PENTAGON Foresight & Simulation using Mesa 3.5.4.

## Status and boundary

This is a standalone research worker package. It is **not** imported by the PENTAGON API and does not alter the current application runtime.

- Mesa is pinned to 3.5.4, the stable Mesa 3 release selected for this POC.
- Python 3.12–3.15 is required by the pinned Mesa release.
- No LLM, Roy AI Gateway, CEEYU, ORBIT, OXCART or EVA integration is active.
- No external network requests or real client/portfolio data are used by the models.
- Every actor, capacity, financial balance, tax rate and return is synthetic.
- Simulation output is not an observed event, statistical forecast or advice.
- The initial worker is designed for local/CI testing, not public deployment or untrusted user-supplied code.

## Models

### 1. East African trade-corridor disruption

A synthetic daily capacity-and-inventory model with:
- Primary and alternate route capacity.
- Pro-rata allocation across synthetic importers and manufacturers.
- Border delay and capacity-delay assumptions.
- Fuel-cost multiplier.
- Inventory buffers, delivered units and shortage accounting.
- Versioned, simulation-only interventions.

The model checks the capacity allocation and inventory arithmetic. It does not represent a named corridor or use live transport, port, customs, commodity or ORBIT data.

### 2. Tax-policy and investment-allocation stress test

A synthetic annual multi-investor model with:
- Investor archetypes and synthetic opening capital.
- Listed equity, real estate, private credit and cash asset classes.
- Explicit gross-return, income/capital-gain mix, risk, liquidity, FX and funding assumptions.
- Stylised capital-gains, withholding and transaction-tax parameters.
- Risk/liquidity preference-based allocation adjustment and a cash floor.
- Versioned policy/macro interventions.

This is not tax computation for Kenya or any other jurisdiction. It does not calculate legal tax liability, access EVA records or generate a recommended portfolio.

## Setup

From this directory:

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e ".[test]"

## Run tests

    pytest -q

## Run as an isolated container

Build the worker image:

    docker build -t pentagon-simulation-poc:0.1.0 .

Run without network access, as the non-root image user, with read-only root filesystem and bounded resources:

    docker run --rm --network none --read-only --memory 512m --cpus 1 --pids-limit 64 --tmpfs /tmp:rw,noexec,nosuid,size=16m pentagon-simulation-poc:0.1.0 --scenario trade --steps 12 --seed 42

Use the same command with --scenario tax-investment for the second benchmark. Container output is JSON on stdout. The worker has no credentials and no live-system connectors.

## Run the synthetic scenarios

    python -m pentagon_simulation_poc --scenario trade --steps 12 --seed 42
    python -m pentagon_simulation_poc --scenario tax-investment --steps 12 --seed 42

Write a JSON result file:

    python -m pentagon_simulation_poc --scenario trade --steps 12 --seed 42 --output artifacts/trade-run.json

The JSON envelope records the engine version, worker version, seed, assumptions, interventions, step history, final metrics and limitations. The history includes the initial state and each completed model step.

## Scale benchmark

Run the deterministic trade model at increasing synthetic actor counts:

    python -m pentagon_simulation_poc.benchmark --steps 100 --agent-counts 10 100 500 --output artifacts/mesa-benchmark.json

The benchmark records model construction time, run time, agent-step throughput and Python allocation peak. The Python allocation metric is not total process RSS or container memory. CI uploads the benchmark JSON as a short-lived workflow artifact; GitHub-hosted runner results are directional and are not deployment capacity guarantees.

## Determinism

Both baseline models use explicit transition functions and do not call an LLM or introduce random decisions. A fixed seed is still recorded in the run manifest for consistent future extension and repeatability tests.

If stochastic or LLM-assisted behaviour is added later, it must be separately versioned and evaluated; it must not silently change the deterministic baseline.

## Next gates

1. Execute CI tests under supported Python versions.
2. Benchmark worker startup, memory, CPU, simulation throughput and cancellation.
3. Add historical replay and independent baseline comparisons where reliable data exists.
4. Add gateway-mediated LLM proposals only after the deterministic models pass.
5. Add source adapters only after CEEYU/ORBIT APIs, scopes and evidence contracts are confirmed.
6. Require separate security, privacy and licensing review before production integration.
