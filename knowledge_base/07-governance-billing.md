# Infrastructure billing and resource governance

Fictional CloudResolve demonstration knowledge base. Budgets and allocation rules are examples.

## Required tags and cost allocation

Terraform-managed infrastructure resources must carry Environment, Service, Owner, and CostCenter tags for services that support tagging. Example values are Environment=prod, Service=payments-api, Owner=payments-platform, and CostCenter=CC-4102. Module inputs supply these tags at creation and CI checks that they are present on supported resources. Cost allocation uses the activated billing tags and groups missing tags under an unallocated cost category. Service owners review the monthly report and remediate unallocated charges within five business days. Data transfer and shared platform charges are reconciled through the shared cost policy.

## Budgets and spending alerts

Alder Systems sets the example alder-prod monthly infrastructure budget at 40,000 USD, alder-stage at 12,000 USD, and alder-sandbox at 3,000 USD. Budget alerts trigger at 70 percent and 90 percent of forecast spend and at 100 percent of actual spend. FinOps and the account owner receive notifications. The owner checks recent deployments, idle resources, traffic changes, and unusual transfer costs before opening a mitigation task. Budget alerts are informational and do not stop running production workloads. A planned increase requires the service owner and FinOps to record the forecast impact in the change ticket.

## Capacity governance

Use right-sized instance families and autoscaling bounds based on workload requests and measured utilization. Staging worker pools use a lower minimum capacity outside staffed hours while preserving capacity for the test queue. Production worker pools maintain the zone spread required by the service's reliability target. Any proposed increase in maximum worker capacity includes an IPAM capacity check, a monthly cost estimate, and a load test summary. FinOps compares compute reservations with steady usage quarterly and reviews assumptions with the platform team before recommending commitments.

## Sandbox lifecycle and cleanup

Sandbox resources with persistent cost must carry an ExpiresOn tag in YYYY-MM-DD format. The default life is 14 days. A daily inventory flags resources expiring within three days and notifies the owner. The sandbox cleanup workflow requires owner confirmation before deleting data-bearing resources and logs an evidence record before applying changes. Approved exceptions carry a revised expiry and a named budget owner. The workflow never acts on production or staging. Keep only the snapshots needed for the approved experiment and delete unused endpoints and storage when the experiment closes.

## Shared charges and anomaly triage

Shared networking and observability charges are allocated to services monthly using measured transfer and log ingestion where available. Unattributable shared costs remain in the platform cost center. FinOps opens an investigation when daily spend increases by at least 20 percent and 250 USD versus its trailing seven-day daily average. Start with account, region, and service dimension, then inspect workload deployments and resource tags. When the offending resource is confirmed, coordinate changes with its owner and document the remaining budget exposure and any timing constraints.
