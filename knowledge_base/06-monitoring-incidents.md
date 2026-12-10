# Monitoring and incident response

Fictional CloudResolve demonstration knowledge base. Alert policies and service targets are examples.

## Service health and alert routing

Production services emit request counts, HTTP 5xx rates, p95 latency, pod readiness, and dependency health metrics to the central observability account. Each service dashboard shows the current production release and links to the runbook and owning on-call rotation. Page Application On-Call when HTTP 5xx reaches 1 percent for five consecutive minutes with at least 200 requests in the window. Notify Platform On-Call for shared worker, subnet, or infrastructure faults. Memory utilization and disk pressure warnings open work tickets unless they threaten capacity or an active rollout.

## Severity and response cadence

SEV1 is a broad production outage or confirmed critical security incident. The initial responder acknowledges within five minutes, declares an incident commander, starts a coordination channel, and publishes updates every 15 minutes. SEV2 affects a limited customer segment or causes material degradation. Acknowledge within 15 minutes and publish updates every 30 minutes. The incident commander records severity, time of detection, responders, customer impact, and current mitigation. Security Operations joins confirmed or suspected security incidents and owns evidence handling.

## Triage workflow and recent changes

Validate the page against a dashboard and confirm the affected environment, service, and availability zones. Check deployment history and infrastructure changes near the first breach. Compare unhealthy replicas and target group health across zones to distinguish a rollout issue from a shared network or worker event. Assign separate owners to diagnostics and mitigation when possible. Collect timestamps and observed impact in the incident record. When a new deployment meets the rollback triggers, use the deployment runbook while the incident commander coordinates traffic and communications. Recheck any dependency alert after restoring service.

## Production logging and trace search

Application logs are retained for 30 days. VPC Flow Logs are retained for 90 days and CloudTrail for 365 days in the central logging account. Use the trace identifier, service, environment, and incident time window to correlate logs. Query only approved indexes through the read-only incident role. Do not paste raw customer payloads or credentials into the incident channel. For network triage, compare rejected flows with expected routes and security group scopes. Escalate missing logging or inconsistent time stamps so evidence gaps are documented.

## Recovery and post-incident follow-up

Declare recovery after the affected metrics hold within normal operating thresholds for at least ten minutes and customer-visible smoke tests pass. Leave temporary monitoring in place while owners close mitigation tasks. The incident commander publishes the recovery update and schedules a post-incident review for SEV1 and SEV2 within five business days. The review records an evidence-based timeline, contributing conditions, and dated actions with named owners. Track corrective work in the service backlog and revisit incomplete mitigation at the next operational review.
