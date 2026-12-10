# Service deployment and rollback runbooks

Fictional CloudResolve demonstration knowledge base. This runbook describes example procedures.

## Staging and preflight

Application images are deployed by immutable registry digest through the reviewed GitOps environment repository. Before requesting production approval, validate the digest in staging, confirm service smoke tests, and inspect schema migration compatibility. The change ticket records the previous and target digests, deploy owner, rollback owner, and dashboard. Keep migrations backward-compatible across the deploy and rollback window. Any irreversible data migration needs a separate reviewed recovery plan. Confirm that the on-call operator can access the metrics and the interface for pausing the rollout before shifting traffic.

## Production canary gates

Canary traffic advances through 5 percent for ten minutes, 25 percent for ten minutes, then 100 percent after approval. Use at least 200 requests per canary stage, including representative synthetic calls for low-volume services. Pause if either stage cannot demonstrate adequate request volume. Advance when HTTP 5xx is below 1 percent and p95 latency is below 400 ms for the preceding five minutes. Also require ready replicas at or above the service minimum and healthy target group checks. On-call confirms the same gates for ten minutes following the final shift.

## Rollback triggers and procedure

Abort a rollout when HTTP 5xx reaches 1 percent, p95 latency reaches 400 ms, or a service cannot maintain its minimum ready replicas. Pause the rollout and shift traffic to the stable revision when it remains healthy. Revert the GitOps change to the recorded known-good image digest through the emergency approval path and wait for reconciliation. After reconciliation, verify health checks, p95 latency, error rate, replicas, and downstream dependency metrics for ten minutes. If the prior version is incompatible with a completed migration, contact the database owner and follow the approved migration recovery plan. Attach the incident timeline and rollback evidence to the change ticket.

## Deployment ownership and communication

The deploy owner starts and monitors the rollout. The rollback owner checks the previous digest, readiness of the stable revision, and emergency approval access. Production canaries require a deployment channel message and an approved change ticket. During a customer-impacting incident, the incident commander owns decisions to pause or revert concurrent changes and posts updates on the incident cadence. SRE owns the shared deployment controller. Platform On-Call owns worker group and network changes. Application On-Call owns application runtime verification.

## Post-deployment evidence

Close the change only after the final observation window, smoke tests, and any security checks complete. Record target digest, rollout stage timestamps, tested endpoints, metrics dashboard links, and relevant alerts. Capture the reconciled Git revision so an operator can trace the deployment to a single reviewed change. If a rollout was paused or reverted, document the trigger and the time the service recovered. Open follow-up work for missing monitoring or automation and link it to the change. A rollout that reaches 100 percent still needs observation and ownership until the change is closed.
