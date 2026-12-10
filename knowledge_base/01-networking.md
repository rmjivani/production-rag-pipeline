# VPC provisioning and network isolation

Fictional CloudResolve demonstration knowledge base. Account names, addresses, and policies are examples.

## Accounts, regions, and address blocks

Alder Systems separates workloads into three AWS accounts called alder-prod, alder-stage, and alder-sandbox. The primary service region is us-west-2. Production receives 10.40.0.0/16, staging receives 10.50.0.0/16, and sandbox receives 10.60.0.0/16. The private address blocks are reserved in cloud IPAM before a VPC pull request is opened. The Platform Networking team reserves 10.41.0.0/16 for future production recovery use. Teams must obtain a separate allocation for each new VPC and must check overlap with transit attachments and adjacent environments. Every approved allocation has an environment, owning team, region, and change ticket recorded in the IPAM description.

## Production subnet layout

The production VPC spans us-west-2a, us-west-2b, and us-west-2c in the alder-prod account. The public ingress subnets are 10.40.0.0/24, 10.40.1.0/24, and 10.40.2.0/24. Application private subnets are 10.40.16.0/20, 10.40.32.0/20, and 10.40.48.0/20. Database subnets are 10.40.64.0/24, 10.40.65.0/24, and 10.40.66.0/24. Public load balancers and zonal NAT gateways use the ingress subnets. Kubernetes workers and pods use the application subnets. Database subnet route tables carry local routes and approved private endpoint routes. They have no default route to a NAT gateway or internet gateway.

## Provisioning and acceptance checks

Use the Terraform module vpc-core at v3.4.2 to provision the VPC, subnet route tables, flow logs, and private endpoints. The network stack writes the private subnet IDs to the environment's Terraform outputs for the Kubernetes stack. Apply in staging first for a change to shared module behavior. Before accepting a production apply, compare the planned and actual subnet associations, confirm each private subnet routes outbound traffic through the NAT gateway in its own zone, and confirm the database route tables have no default internet path. Verify that VPC Flow Logs are delivered to the central logging account. Record the outputs and acceptance checks in the change ticket.

## Security groups and service connectivity

Production application load balancers accept HTTPS on TCP 443 from approved external sources and forward traffic to the application target group's configured service port. Worker security groups reference the load balancer group for ingress to that port. Database ports accept traffic from the owning application's security group, with TCP 5432 used for PostgreSQL. Cross-account private service access requires a reviewed endpoint-service or transit request with service owner, source account, destination, and port. Open any exception with an expiry date. Flow log ACCEPT records can confirm that the network path permitted a connection, while REJECT records help identify a blocked path. Neither record establishes that the application is healthy.

## Egress and private DNS

Private workers reach ECR and STS through interface endpoints and S3 through a gateway endpoint. Private DNS is enabled for the interface endpoints. Use the VPC resolver so private service names resolve inside the network. Approved internet-bound workloads egress through their zonal NAT gateways. Security group egress and endpoint policies must allow the corresponding service traffic for workloads that use private endpoints. During a connectivity incident, check DNS from the same namespace, verify routes and endpoint policies, and inspect the latest network change before requesting wider access. A staging VPC never serves as a transit path for production traffic.
