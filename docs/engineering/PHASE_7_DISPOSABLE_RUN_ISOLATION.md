# Phase 7 — Disposable Per-Run Process Isolation

## Objective

Keep the approved advisory worker as the long-lived control-plane client, but move each model operation into a fresh, short-lived operating-system process. A process is created only after the API has admitted and authorised a run; it is destroyed after the operation or on cancellation, lease loss, timeout or hard deadline.

This isolates the fixed advisory operation without granting the worker access to a Docker socket or container-runtime API.

## Implemented boundary

The worker supervisor:

- Claims and starts the run through the existing workspace-scoped worker credential.
- Marks its credential-bearing process non-dumpable on Linux and removes the worker-token environment variable after loading configuration.
- Starts a fixed Python module with no shell, in a new process group and a fresh temporary working directory.
- Passes only the input payload and trusted model endpoint configuration to the child.
- Does not pass the worker token, API base URL, API client headers or inherited file descriptors.
- Redirects child stderr to the null device and accepts only bounded JSON output.
- Terminates the whole child process group on cancellation, lease loss, deadline, timeout or shutdown.

The child process applies these Linux limits before executing its module:

| Limit | Default |
|---|---:|
| Address space | 512 MiB |
| CPU time | 180 seconds |
| Processes per real UID | 8 |
| Open file descriptors | 32 |
| File size | 0 bytes |
| Core dumps | Disabled |

PR_SET_NO_NEW_PRIVS is mandatory. If the worker cannot establish the parent process protection or the child process limits, the worker refuses to run or the run fails closed. Inputs are capped at 40 KiB and child output at 28 KiB. The parent container remains non-root, read-only, capability-free, and bounded by its Compose cgroup limits.

## Configuration

The worker Compose profile accepts the following optional overrides:

- PENTAGON_SANDBOX_MEMORY_MB (256–768; default 512)
- PENTAGON_SANDBOX_CPU_SECONDS (30–600; default 180)
- PENTAGON_SANDBOX_MAX_PROCESSES (2–16; default 8)
- PENTAGON_SANDBOX_MAX_OPEN_FILES (16–128; default 32)

The provider request timeout and token ceiling remain independently configurable. Model endpoint URLs must use HTTP(S) and cannot embed user credentials or fragments.

## Verification

Unit tests validate the child process resource limits, no-new-privileges, absence of worker/API credentials in the child environment, temporary-directory cleanup, bounded output and process termination on cancellation. A subprocess smoke test exercises the production one-shot child module end-to-end against a local mock Ollama HTTP endpoint, including output and provider-usage extraction.

The PostgreSQL control-plane integration tests continue to validate approval, lease ownership, run events, cancellation and credential revocation. The regular CI pipeline also builds the API image and starts the default API/web Compose stack.

## Residual boundary — not a hostile-code sandbox

This phase provides per-run process isolation for the fixed, trusted advisory provider code. It does not yet create a separate OCI container, user/mount/network namespace, gVisor/Kata sandbox or Firecracker microVM. The child shares the parent worker container's network namespace and non-root UID. It is not suitable for arbitrary untrusted code, plug-ins or shell/browser tools.

Destination-level egress allowlisting is also not implemented. The model endpoint remains a trusted deployment setting, never a run-payload field. Before adding arbitrary tool execution or accepting hostile executable input, PENTAGON must use an independently constrained OCI/VM execution backend and an enforceable egress policy.

## Release gates still open

- OCI/VM-grade per-run isolation for code/tool workloads.
- Destination-level egress allowlisting.
- Atomic token/cost budgets, provider routing/failover and invoice reconciliation.
- MFA/step-up, account recovery and session/device management.
- Managed secrets, rate limits, observability, alerting, encrypted backups and recovery drills.
- Independent threat modelling, penetration testing and formal production acceptance.

PENTAGON remains not production-ready.
