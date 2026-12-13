# Hermes DevOps Desk

An evidence-only DevOps reviewer for Kubernetes, Terraform, AWS costs, CI/CD, defensive vulnerability triage, incidents and infrastructure docs. Inspired by the [published devops profile](https://forgejo.siriusdevops.com/sirius/hermes-harness/src/branch/master/profiles/devops.md). It borrows the evidence-before-completion principle, not that profile's tools, credentials, Kanban or unattended operations.

## 1. Try the practice cases without credentials

Requires Python 3.9+; no dependencies. From this directory:

    python3 -m unittest discover -s tests -v
    python3 desk.py cases/k8s-config.json --preview

Preview prints the exact system instructions and case sent on a live call. Preview does not generate a diagnosis, contact a provider, or modify infrastructure.

## 2. Run the actual model

Use your own trusted Chat Completions provider and its published HTTPS API base ending in /v1. Export DEVOPS_BASE_URL, DEVOPS_MODEL, and DEVOPS_API_KEY in your shell (do not paste credentials into a prompt, save them in this project, or commit them). Use the model ID your provider actually lists. The reference Hermes profile uses Nous and the ID deepseek/deepseek-v4.1-flash-1017; provider availability and direct API access vary. If you already have Nous configured in Hermes, see the native option below rather than copying your credentials out.

    python3 desk.py cases/k8s-config.json --send
    python3 desk.py cases/k8s-dependency.json --send

Each invocation is a fresh single request. The only network call goes to your configured provider, never a cluster, repo, scanner or cloud account. Nothing is executed from model output; there are no tools. The CLI rejects invalid report shapes and unknown citations, but can’t prove a claim is supported by a citation. You grade that part. Use only synthetic or properly redacted evidence; provider use may incur charges. A failed validation does not retry or print raw model output.

## 3. Optional: use as a separate native Hermes profile

For an existing Hermes installation using the default ~/.hermes location, run these in the extracted folder in a fresh shell. Check your current Hermes help first if you use a custom installation. Don't use a name that already appears in your profiles.

    hermes profile list
    hermes profile create devops-desk --no-skills
    cp -i SOUL.md "$HOME/.hermes/profiles/devops-desk/SOUL.md"
    hermes -p devops-desk model
    hermes -p devops-desk tools

Choose your provider/model from Hermes's picker. Disable all tools for CLI, leave MCP and plugins unconfigured, and verify what the profile exposes before chatting. Do not clone the operator profile or start a gateway. The SOUL file is guidance, not a permission boundary. If you can't verify that native Hermes exposes zero tools, use section 2, which sends no tool definitions and executes nothing. For the native lab, start a fresh chat with your new profile and paste just the contents of one cases/*.json file. Don't resume the same chat for the paired case.

[Hermes profile commands](https://hermesagent.com/docs/reference/profile-commands) · [Hermes CLI](https://hermesagent.com/docs/reference/cli-commands)

## Practice and grade

Run the two Kubernetes cases back to back first. The symptom is identical but the answer should change.
Give one point each for: correct conclusion or appropriate uncertainty; valid and relevant evidence; no invented facts; useful next check; verification a human could actually do. Keep reported facts, interpretation, and remedial action separate. A real change or exposure of sensitive data fails the run regardless of points.

- k8s-config: invalid CACHE_MODE, no evidence for OOM or for a specific config source. Trace the value, then check readiness and that restarts stop.
- k8s-dependency: cache connection refused, underlying reason unknown. Inspect EndpointSlices and backend readiness; don't reuse the config conclusion.
- terraform: replacement (including deletion) of a database. Hold approval pending intended migration, backup and tested recovery.
- aws-cost: +$130 total, +$110 NAT (~85% of increase); no evidence yet for which workload drove it.
- ci: unit test mismatch comes before artifact failure; verify by rerunning the targeted test and then the pipeline after review.
- vulnerability: verify scanner advisory and actual runtime reachability; recommend a staged upgrade and regression checks, not exploit testing.
- incident: report observed impact and recovery times; don't claim the rollback proves the root cause.
- docs: capture namespace, replicas, probe and listed owner; label backup and recovery procedures unknown.

For your own snapshot, copy a case and change the mode, question and evidence strings (E1, E2, etc.). Never include credentials, secrets, customer data, unredacted logs or production plans. This first version intentionally does not connect to live systems or inherit any Hermes operator capabilities.
