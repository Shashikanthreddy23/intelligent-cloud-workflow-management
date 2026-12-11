# Firebase Hosting + Cloud Run + Cloud SQL

This deploys the static frontend to Firebase Hosting, the Flask API to Cloud Run, and shared workflow history to Cloud SQL for PostgreSQL. Secret Manager keeps the API key and database URL out of the image and frontend.

## Prerequisites

- Google Cloud CLI and Firebase CLI installed and authenticated.
- A Google Cloud project with billing enabled and a Firebase Hosting site linked to it.
- A Cloud SQL for PostgreSQL instance in the same project. Create a database and an application user on that instance.
- A Secret Manager secret named `workflow-database-url` containing a PostgreSQL connection URL in this form:

  ```text
  postgresql://DB_USER:URL_ENCODED_PASSWORD@/DB_NAME?host=/cloudsql/PROJECT_ID:REGION:INSTANCE_NAME
  ```

  URL-encode special characters in the password. The Cloud Run service account needs permission to connect to the Cloud SQL instance; the deployment script grants `roles/cloudsql.client` to its runtime service account.

Create the database and secret in Google Cloud Console, or with your normal Cloud SQL administration workflow. Give the database user permission to create the application's tables. The deployment script checks that the instance and database URL secret exist before it builds or deploys anything.

## Deploy

From the project folder, run:

```powershell
gcloud auth login
firebase login
.\deploy_cloud.ps1 -ProjectId YOUR_PROJECT_ID -CloudSqlInstance PROJECT_ID:REGION:INSTANCE_NAME
```

The script enables required APIs, creates an Artifact Registry repository and runtime service account if needed, builds the Docker image, deploys the API with Cloud Run autoscaling, creates and stores a fresh API key in Secret Manager, then deploys Firebase Hosting.

The generated API key is written to the ignored local file `cloud-api-key.txt`. In the deployed dashboard, expand **Connect live backend**, enter the Cloud Run URL printed by the script and paste the key. The key is never added to the frontend bundle.

To deploy only the backend, add `-SkipHostingDeploy`.

## Cloud behavior

- Cloud Run scales API instances from request concurrency (minimum 0, maximum 6 by default).
- Cloud SQL provides shared, durable workflow and task history across instances.
- Docker Compose runs the project’s CPU and P95 based closed-loop autoscaler and weighted Nginx routing. Cloud Run instead uses its managed instance autoscaling and load balancer; it does not run the host Docker scaler.
- Set `MAX_REPLICAS` and Cloud Run `--max` together if you change the Cloud Run instance limit.

## Docker on a workstation

The container image includes both Flask and the frontend. The Compose stack uses PostgreSQL in a named Docker volume so multiple app replicas can safely share workflow history; `backend/data` stores autoscaler state. It serves the app at `http://localhost:8080` and exposes health checks.

Before the first start, create `docker/.env` containing a unique URL-safe password:

```text
POSTGRES_PASSWORD=<generate-a-unique-password>
```

Keep this file private; it is ignored by Git. Run the full tunnel demo with `start_live_demo.cmd`; it starts Compose, the host-side adaptive autoscaler, and a Cloudflare Quick Tunnel.

For the Compose stack without a public tunnel:

```powershell
docker compose -f docker/docker-compose.yml up -d --build --scale app=1
```

To exercise adaptive scaling, keep Docker Desktop running and start the controller in a second terminal:

```powershell
$env:POSTGRES_PASSWORD = (Get-Content docker/.env | Where-Object { $_ -like 'POSTGRES_PASSWORD=*' }).Substring('POSTGRES_PASSWORD='.Length)
$env:DATABASE_URL = "postgresql://workflow:$($env:POSTGRES_PASSWORD)@localhost:5433/workflow"
python backend/autoscaling/autoscaler.py
```

For the host-side controller to read shared workflow history, set its `DATABASE_URL` to `postgresql://workflow:<password>@localhost:5433/workflow`, using the password from `docker/.env`. The controller writes performance-based Nginx weights and reloads Nginx after validating the configuration.

## Verify

```powershell
Invoke-RestMethod http://localhost:8080/health
Invoke-RestMethod http://localhost:8080/api/system/status
docker compose -f docker/docker-compose.yml ps
```

Cloud SQL is a billable managed resource. The Cloud Run service is public, while `/api/*` requires the generated `X-Workflow-Key` header.
