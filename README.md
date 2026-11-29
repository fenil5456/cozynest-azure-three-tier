# CozyNest | Secure three-tier e-commerce on Azure

An independent cloud engineering project for a simulated home décor retailer in Azure Central India. A public Flask storefront sends checkout requests to a private, two-VM order API. The project follows the deployment from Azure governance through a live order confirmation, including the diagnosis of a storefront outage and a SQL connectivity failure.

## Business scenario

Shoppers need to browse products and place orders over HTTPS. The retailer needs to store purchases, protect credentials and let administrators troubleshoot backend VMs over a private connection.

## Objective

Separate customer traffic, order processing and persistent data. Apply governance before provisioning, restrict administrative access by role, and verify the shopper journey after deployment.

## Tools used

| Area | Technologies |
| --- | --- |
| Governance and identity | Management Groups, Azure Policy, resource tags, Microsoft Entra ID, Azure RBAC, managed identity |
| Networking | Azure Virtual Network, network security group (NSG), internal Standard Load Balancer, Bastion Developer, Private Endpoints, Private DNS |
| Application and compute | Python 3.12, Flask, Gunicorn, Linux App Service, Ubuntu VMs, systemd |
| Data and operations | Azure SQL Database, Blob Storage, Key Vault, App Service logs, Application Insights |

## Architecture diagram

![CozyNest three-tier Azure architecture](./images/01-architecturediagram.jpeg)

Public HTTPS traffic reaches App Service. Its outbound VNet integration connects checkout to the internal load balancer at `10.0.2.10:80`, which forwards traffic to the order API on port `5000`. The storefront uses SQL for records, Blob Storage for product images and Key Vault for secrets.

## Implementation steps

### 1. Validate locally and establish governance

Run the [Flask storefront](cozynest/app.py) with sample products and bundled images. Check browsing, cart updates and local checkout. Create the management group hierarchy, assign allowed-region and resource-group tag policies at management group scope, and tag the project resources.

![Fig. 02 — Management group hierarchy](screenshots/fig-02.png)

![Fig. 03 — Azure Policy assignments](screenshots/fig-03.png)

### 2. Scope administrative access

Create Microsoft Entra users and security groups. Assign built-in Azure roles to the groups at project resource-group scope so access follows group membership.

![Fig. 07 — CozyNest security groups](screenshots/fig-07.png)

![Fig. 08 — Resource group IAM role assignments](screenshots/fig-08.png)

### 3. Segment the virtual network

Create the `10.0.0.0/16` VNet with separate subnets for App Service integration, backend VMs and private endpoints. Configure the backend NSG for the required application and administrative traffic.

![Fig. 09 — Backend NSG configuration](screenshots/fig-09.png)

![Fig. 10 — Three-subnet Virtual Network](screenshots/fig-10.png)

### 4. Provision data services and secrets

Upload product images to the private `product-images` Blob container. Run [database.sql](cozynest/database.sql) on the new Azure SQL database to create `Products`, `Orders` and `OrderItems`. Query the seeded catalog to verify the data.

![Fig. 14 — Product images in Blob container](screenshots/fig-14.png)

![Fig. 16 — SQL query editor and data verification](screenshots/fig-16.png)

Create an RBAC-enabled Key Vault. Store the SQL password and Flask session-signing key, and scope secret administration to the appropriate identity.

![Fig. 17 — Key Vault secrets inventory](screenshots/fig-17.png)

![Fig. 38 — Key Vault IAM role assignments](screenshots/fig-38.png)

### 5. Deploy and verify the Linux order API

Deploy two SSH-key-authenticated Ubuntu VMs across availability zones in the backend subnet, without permanent public IP addresses.

![Fig. 18 — VM 01 Azure overview](screenshots/fig-18.png)

![Fig. 19 — VM 02 Azure overview](screenshots/fig-19.png)

Use VM Run Command to execute the [backend setup script](vm-order-api/setup-vm.sh) on each VM. It installs Flask and Gunicorn and registers the order API with systemd. Check the hostname, service state and local health response on each host.

```bash
hostname
systemctl is-active cozynest-order-api
curl http://localhost:5000/health
```

![Fig. 20 — Run Command execution on VM 01](screenshots/fig-20.png)

![Fig. 21 — VM order API diagnostic output](screenshots/fig-21.png)

### 6. Balance private traffic and troubleshoot backend access

Configure an internal Standard Load Balancer with frontend IP `10.0.2.10`. Add both VMs to the backend pool, configure an HTTP probe on `/health`, and map frontend TCP port `80` to backend port `5000`. Inspect the health probe metric.

![Fig. 26 — Load balancing rule setup](screenshots/fig-26.png)

![Fig. 28 — Load Balancer health probe metric view](screenshots/fig-28.png)

When Bastion Developer reported the target VM as unreachable, check the NSG and SSH path. Reconnect through Bastion and verify a private terminal session on VM 02.

![Fig. 29 — Bastion connection failure](screenshots/fig-29.png)

![Fig. 31 — Successful VM 02 Bastion session](screenshots/fig-31.png)

An accessible VM still reported an inactive order API. Inspect `systemctl status cozynest-order-api`, review the service journal, and repeat the local health check to distinguish a process failure from a network failure.

![Fig. 31 — systemctl inactive response](screenshots/fig-31.png)

![Fig. 32 — Follow-up backend service checks](screenshots/fig-32.png)

### 7. Deploy the storefront and diagnose startup

Create a Linux App Service Plan and Python 3.12 Web App. Deploy the [storefront directory](cozynest), configure Gunicorn to serve `app:app`, and enable the system-assigned managed identity. Grant the identity access to read product blobs and retrieve secrets. Configure the SQL server, database, user, storage account, container, vault name and `ORDER_API_URL=http://10.0.2.10`.

![Fig. 35 — Azure App Service overview](screenshots/fig-35.png)

![Fig. 37 — System-assigned Managed Identity](screenshots/fig-37.png)

Investigate the initial HTTP 503 using deployment and runtime diagnostics. Once Flask renders its own error page, move the investigation to the failing catalog dependency.

![Fig. 42 — HTTP 503 during deployment](screenshots/fig-42.png)

![Fig. 43 — Flask error page after site recovered](screenshots/fig-43.png)

### 8. Restore private SQL connectivity and verify checkout

Trace the catalog error from `list_products()` to `db_connection()`. App Service logs identified `pymssql` error `40615`. Review SQL network access, integrate App Service with the application subnet, and configure the SQL private endpoint with the `privatelink.database.windows.net` private DNS zone.

![Fig. 43 — Product catalogue unavailable](screenshots/fig-43.png)

![Fig. 44 — Storefront loading products after remediation](screenshots/fig-44.png)

The walkthrough records private endpoint and DNS integration for SQL, Blob Storage and Key Vault. Reload the catalog to verify product retrieval after the networking changes.

![Fig. 44 — Live product catalogue after SQL connectivity remediation](screenshots/fig-44.png)

Browse the deployed catalog, select a product and submit a test order. Verify that the storefront renders an order confirmation.

![Fig. 44 — Live product catalogue](screenshots/fig-44.png)

![Fig. 46 — Order confirmation screen](screenshots/fig-46.png)

Review the itemised cart and compare its contents and total with the completed checkout.

![Fig. 45 — Itemised shopping cart](screenshots/fig-45.png)

![Fig. 46 — Order confirmation](screenshots/fig-46.png)

### 9. Inspect application telemetry

Enable Application Insights for the storefront. Review request telemetry, metrics and the Application Map after exercising the shopping journey.

![Fig. 49 — Application Insights overview](screenshots/fig-49.png)

![Fig. 51 — Application Map view](screenshots/fig-51.png)

## How it works

1. **Browse.** Flask reads products from SQL and serves product images from Blob Storage. The browser session keeps track of cart quantities.
2. **Process.** At checkout, the storefront calculates the total and posts an order summary through the internal load balancer. The selected VM returns a reference, timestamp and hostname.
3. **Confirm.** The storefront writes the order header and line items in one SQL transaction. After the write succeeds, it clears the cart and displays the confirmation.

## Result

The deployed storefront displayed a populated catalog, an itemised cart and a completed order confirmation. The case study also records a recovered private Bastion session and Application Insights views. The available screenshots establish the customer journey. Independent verification of the saved SQL order rows, controlled VM failover, alert delivery and full resource cleanup remains open.

Future work includes Terraform or Bicep, CI/CD with workload identity, automated smoke tests, policy and RBAC denial tests, failover drills, dashboards and budget enforcement.
