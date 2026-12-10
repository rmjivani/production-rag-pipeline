# Terraform modules and compatibility

Fictional CloudResolve demonstration knowledge base. The module names and compatibility matrix are examples.

## Supported CLI and provider matrix

Alder Systems runs Terraform CLI 1.9.x in its infrastructure CI images. The root constraint is >= 1.9.0, < 1.10.0. CI and local development use the same pinned patch release from the repository tool manifest. The AWS provider constraint for supported roots is >= 5.70, < 6.0, with the exact provider build recorded in .terraform.lock.hcl. Commit provider lockfile changes with the corresponding module changes. CI initializes the workspace with terraform init -lockfile=readonly, which fails if a compatible locked provider is unavailable. Test a major provider or Terraform upgrade in a separate branch and staging environment before scheduling production adoption.

## Approved shared modules

The vpc-core module is approved at v3.4.2 and manages CIDRs, subnets, routes, flow logs, and endpoint associations. The eks-platform module is approved at v5.2.0 and provisions Kubernetes 1.33 clusters and managed worker groups. It consumes the VPC ID, three private application subnet IDs, and endpoint configuration from vpc-core outputs. The iam-workload module is approved at v2.7.1 and provisions minimum-scope workload roles and EKS Pod Identity associations. Pin module sources to their approved releases. Updating a module requires reviewing its variable, output, and resource-address changes plus running a plan for each root that consumes it.

## Remote state and environment isolation

Infrastructure roots use an encrypted, versioned S3 state bucket in the owning environment account with a separate key for each stack. The Terraform 1.9 backend uses a DynamoDB lock table for apply serialization. Grant access to state only to the corresponding deployment role and to authorized break-glass operators. Teams should share stable outputs through reviewed data sources or explicit configuration. Treat plans and state snapshots as sensitive because their values can reveal internal topology or credentials. Production approval occurs in CI after the reviewer checks the account, state key, region, and saved plan digest.

## Plan review and deployment sequence

Run terraform fmt -check, terraform validate, and terraform plan in CI. Review destruction and replacement counts, public exposure, IAM wildcard changes, and route differences before approval. Network changes run before Kubernetes changes because the worker groups consume network outputs. Apply the exact reviewed plan in the matching environment within two hours of approval. Generate and review a fresh plan if the state or branch changes. After an apply, record relevant outputs, follow the VPC or service acceptance checks, and run a fresh plan to identify unexpected drift.

## Drift and state recovery

A scheduled read-only plan runs each weekday for production roots. Ticket unexpected drift and verify it with the owning team before applying. Bring approved console changes back into code through Terraform import blocks or configuration changes reviewed against a saved plan. Avoid manual state edits during an incident. When state restoration is necessary, freeze all related CI jobs, have two authorized operators review the current state and target version, then restore the known-good S3 version. Run a read-only plan after restoration before resuming applies. Only remove a stale lock after confirming its owner and that the original apply is no longer running.
