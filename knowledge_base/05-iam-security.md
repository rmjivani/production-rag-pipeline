# IAM and infrastructure security policies

Fictional CloudResolve demonstration knowledge base. Role names and requirements are illustrative.

## Human access and least privilege

Human cloud access uses IAM Identity Center with company SSO and MFA. Engineers receive read-only production access through PlatformReadOnly where their role requires visibility. Changes ordinarily run through reviewed CI using environment-specific deployment roles. Long-lived access keys are prohibited for human users. Service owners review access quarterly and remove stale grants after role changes. Policy requests include the owner, resource scope, allowed actions, and business purpose. Log sensitive production administrative actions through the central CloudTrail trail so the Security Operations team can correlate activity with an approved change or incident.

## Workload roles and EKS Pod Identity

Use iam-workload v2.7.1 to map a dedicated IAM role to a Kubernetes service account through an EKS Pod Identity association. Scope permissions to the required actions and resource ARNs. Do not grant application permissions to the Kubernetes worker instance profile. For a workload that reads one bucket prefix, restrict both the bucket and object statements to the required scope and use the approved endpoint policy. Keep separate roles for production and staging. Verify the deployed namespace and service account name against the association. Remove unused associations when decommissioning the workload.

## Break-glass production access

The ProductionBreakGlass role is time-limited to a maximum 60-minute session. Request it through the incident commander and a Security Operations approver using the incident ticket. State the intended actions, target account, and expiry. Emergency access never exempts the operator from recording the actions taken. The incident commander closes the grant when the incident no longer requires it, and Security Operations reviews the related CloudTrail records within one business day. Follow the emergency workflow when the primary identity service is impaired and preserve the same audit trail.

## Encryption, secrets, and storage controls

Encrypt persistent EBS volumes and S3 buckets using the approved account KMS keys. Centralized application credentials live in Secrets Manager and are accessed by workload identity. Keep credentials out of Terraform variables, state, chat, and deployment manifests. Rotate credentials on suspected exposure and notify Security Operations. Production buckets block public access and enforce TLS using reviewed policies. Separate permissions to administer keys from permissions to use them. Deletion or reconfiguration of a production key requires an approved change and verification that the dependent workloads can recover.

## Exception review and audit records

A security exception has an owner, scoped resources, compensating controls, and an expiry date. Network or IAM exceptions affecting production require approval from both the owning team and Security Operations. Alert on overly broad role permissions, public storage, and long-lived keys. Review unresolved exceptions weekly and remove expired permissions when the documented dependency is gone. Store approval and validation evidence in the change ticket. CloudTrail is retained for 365 days in the central logging account, where access is granted to designated investigators and the retention policy is controlled by Security Operations.
