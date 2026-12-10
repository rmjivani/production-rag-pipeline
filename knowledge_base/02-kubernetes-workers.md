# Kubernetes worker node standards

Fictional CloudResolve demonstration knowledge base. These standards describe Alder Systems' example clusters.

## Worker node minimum system requirements

General-purpose Kubernetes worker nodes require at least 4 vCPU, 16 GiB RAM, and an 80 GiB encrypted gp3 root volume. The supported operating system is the platform team's Amazon Linux 2023 EKS-optimized image for the cluster's Kubernetes minor version. Nodes use containerd and cgroups v2. Standard general-purpose pools use x86_64. An approved ARM64 pool must use a separate image and node group, and teams must confirm that application images support ARM64 before placement. Kubelet reserves 500 millicores and 1 GiB for Kubernetes components plus 500 millicores and 1 GiB for system processes. Use allocatable capacity when planning workload requests.

## Approved versions and scheduling

Production and staging use Kubernetes 1.33 with kubelets on the control plane's minor version. The eks-platform module at v5.2.0 configures managed node groups and passes private subnets from vpc-core. General workloads use the pool labeled workload=general. High-memory workloads request the approved workload=memory pool, which is tainted workload=memory:NoSchedule. Specify matching node affinity and tolerations for memory workloads. Critical services spread replicas across availability zones and set a PodDisruptionBudget consistent with their minimum healthy replica count. Production hot paths require three ready replicas across three zones when capacity and placement constraints allow.

## Worker networking and bootstrap

Nodes launch with private addresses in the application subnets. Bootstrap requires DNS resolution for the cluster API, HTTPS access to the private control plane endpoint, and access to ECR, S3, and STS for image retrieval and credentials. Apply the provisioning template's worker security group before joining the cluster. Use the node instance profile for bootstrap and basic telemetry. Workloads access AWS through their own EKS Pod Identity association and IAM role. Verify time synchronization and that the pod networking add-on is ready. Reserve capacity for pod IP addresses and review subnet utilization before increasing the maximum size of a node group.

## Node image updates

Publish a new node image to staging, create a canary node group in one zone, and run the synthetic workload suite for 30 minutes. Confirm that the node reaches Ready, pulls images from ECR, and serves health checks before enabling the image in the remaining zones. In production, introduce new capacity before cordoning and draining older nodes. Honor PodDisruptionBudgets and keep at least two healthy zones for critical services during maintenance. Stop the rollout when a workload falls below its minimum replica count or when the available IP or compute capacity would prevent recovery. Revert by selecting the previous known-good launch template version and recycling the new group in batches.

## Draining and recovery checks

Cordon a node before draining it. Use the standard maintenance workflow to evict pods so that PodDisruptionBudgets apply, and review any local ephemeral data that would be lost when pods move. Investigate pending pods before proceeding to the next node. Check node selectors, taints, CPU and memory requests, subnet address capacity, and image pull events. After replacement, confirm that new nodes are Ready, pods have returned to their desired replicas, and the service error rate is within the deployment gate. Escalate to Platform On-Call if two zones cannot maintain the required workload capacity.
