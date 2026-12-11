# Intelligent Cloud Workflow Management Using Adaptive Auto-Scaling and Load Balancing

## What this implementation contains

This mini-project follows the supplied requirements and integrates:

- Python
- Flask
- HTML/CSS/JavaScript
- Docker and Docker Compose
- Nginx reverse proxy and round-robin load balancing
- SQLite for local Docker and PostgreSQL for shared cloud persistence
- CPU/memory/request-rate monitoring
- Threshold-based adaptive auto-scaling
- Cooldown protection
- Apache JMeter load testing
- Automated tests
- UML/report guidance

The main contribution is the integration of adaptive auto-scaling, Nginx load
balancing, Docker containers, Flask workflow processing and JMeter testing.

## Final architecture

```text
Browser / JMeter
       |
       v
 Nginx :8080
       |
       +---- Flask Container 1
       +---- Flask Container 2
       +---- Flask Container 3
                 |
                 v
        Workflow / Task Processing
                 |
                 v
              SQLite

Host-side Auto-Scaler
   |       |       |
 CPU     Memory   Request Rate
   \       |       /
      Threshold Logic
             |
       Docker Compose
             |
       Replica count
             |
       Nginx config + reload
```

## IMPORTANT: run from the project root

Open the `Intelligent-Cloud-Workflow-Management` folder in VS Code.

### Phase 1 - Flask

Windows:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Test in browser:
- http://127.0.0.1:5000/
- http://127.0.0.1:5000/health

POST workflow using PowerShell:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/workflow `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"tasks":[{"name":"Task 1","duration":0.2},{"name":"Task 2","duration":0.2}]}'
```

Expected result contains:
- workflow_id
- status = COMPLETED
- tasks
- container
- response_time_ms

Stop Flask with Ctrl+C.

### Phase 2 - Docker

Make sure Docker Desktop is running.

On the first run, create the ignored local PostgreSQL password file:

```powershell
if (-not (Test-Path docker/.env)) {
  $dbPassword = python -c "import secrets; print(secrets.token_hex(32))"
  Set-Content -Path docker/.env -Value "POSTGRES_PASSWORD=$dbPassword" -NoNewline -Encoding ascii
}
```

From project root:

```powershell
docker compose -f docker/docker-compose.yml up -d --build
```

Check:

```powershell
docker compose -f docker/docker-compose.yml ps
```

Open:
- http://localhost:8080/
- http://localhost:8080/health

### Phase 3 - Dashboard

Open:

http://localhost:8080/dashboard.html

The dashboard polls `/api/metrics` every 3 seconds. The image includes the frontend assets as well as the Flask API.

### Phase 4 - Multiple containers

Test Docker replicas manually:

```powershell
docker compose -f docker/docker-compose.yml up -d --scale app=3 app
```

Check:

```powershell
docker compose -f docker/docker-compose.yml ps
```

At this point the application has 3 containers. The host-side scaler will
automatically regenerate Nginx configuration and reload Nginx whenever the
replica count changes.

### Phase 5 - Adaptive auto-scaling

Install the same Python requirements in the backend virtual environment.

From the project root:

```powershell
$env:POSTGRES_PASSWORD = (Get-Content docker/.env | Where-Object { $_ -like 'POSTGRES_PASSWORD=*' }).Substring('POSTGRES_PASSWORD='.Length)
$env:DATABASE_URL = "postgresql://workflow:$($env:POSTGRES_PASSWORD)@localhost:5433/workflow"
backend\.venv\Scripts\activate
python backend\autoscaling\autoscaler.py
```

Default policy:

- minimum containers = 1
- maximum containers = 6
- calculate a target from both P95 latency (200 ms target) and CPU (70% target)
- apply exponential cooldown before changing replica count
- calculate Nginx weights from worker latency and error rate

You can change these values with environment variables.

### Cloud deployment

For Firebase Hosting, Cloud Run, Cloud SQL PostgreSQL, and Secret Manager deployment steps, see [docs/FIREBASE_DEPLOYMENT.md](docs/FIREBASE_DEPLOYMENT.md). The deploy script builds the same Docker image, configures a Cloud Run runtime identity, deploys the API, and publishes the frontend. Cloud Run uses its managed instance autoscaling; the Docker Compose host autoscaler remains the local Docker scaling controller.

Example:

```powershell
$env:HIGH_CPU="60"
$env:LOW_CPU="30"
$env:COOLDOWN_SECONDS="20"
python backend\autoscaling\autoscaler.py
```

### Phase 6 - Demonstrate scaling

1. Start with one container.
2. Start the scaler.
3. Open the dashboard.
4. Run multiple workflows or start JMeter.
5. Increase concurrent requests.
6. Observe CPU/memory/request rate.
7. When the high threshold is actually reached, the scaler increases replicas.
8. The scaler discovers the new Docker container IPs.
9. It rewrites `nginx/nginx.conf`.
10. It validates and reloads Nginx.
11. Requests are then distributed across the active replicas.
12. Stop/reduce the load.
13. After the low threshold and cooldown are satisfied, the scaler removes replicas.
14. It updates Nginx again.
15. It never scales below one container.

### Phase 7 - JMeter

Open `jmeter/load_test.jmx` in Apache JMeter.

For a classroom demonstration, perform three runs:

**Test 1 - Low load**
- 2-5 users
- short duration
- expected: normally remains at 1 container if thresholds are not exceeded

**Test 2 - High load**
- 20-50 users
- increase duration if necessary
- expected: scaling occurs only if actual CPU/request conditions exceed the thresholds

**Test 3 - Load reduction**
- stop/reduce the high load
- wait through the cooldown
- expected: extra containers are removed if low-load conditions are sustained

Record:
- response time
- throughput
- CPU
- memory
- active containers
- scale-up events
- scale-down events
- successful/failed requests

Never write invented values into the report.

## Database tables

SQLite creates:

### workflows
- workflow_id (PK)
- request_time
- completion_status
- response_time_ms
- container_name

### tasks
- task_id (PK)
- workflow_id (FK)
- task_name
- processing_time_ms
- completion_status

### scaling_events
- event_id (PK)
- event_time
- action
- old_count
- new_count
- reason

### performance_metrics
Reserved for periodic metric persistence if you extend the collector.

## Testing

```powershell
cd backend
pytest -q
```

If pytest is not installed:

```powershell
pip install pytest
```

## Docker cleanup

Stop:

```powershell
docker compose -f docker/docker-compose.yml down
```

Stop and remove volumes only if you intentionally want to remove persisted
Docker volume data:

```powershell
docker compose -f docker/docker-compose.yml down -v
```

The SQLite database in `backend/data` is a bind-mounted project file and can
be removed separately if you want a fresh experiment.

## UML diagrams

Use the supplied `docs/UML_GUIDE.md` and create these in StarUML:

1. System Architecture
2. Class
3. Object
4. Use Case
5. Activity
6. Sequence
7. Collaboration
8. Statechart
9. Component
10. Deployment

The diagrams must match the actual implementation.

## Project report

Use `docs/PROJECT_REPORT.md`.

Insert measured results after the JMeter experiments. Separate:
- expected behavior before testing
- actual measured results after testing

## Important academic explanation

The project does not use Kubernetes, reinforcement learning, deep learning,
or complex optimization. The adaptive algorithm is deliberately
threshold-based because the supplied requirements specify a lightweight,
explainable student mini-project.

The controller uses three signals:
1. CPU utilization
2. Memory utilization
3. Recent workflow request rate

Cooldown prevents rapid repeated scaling caused by short workload spikes.
