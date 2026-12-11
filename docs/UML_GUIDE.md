# UML Diagram Guide

These diagrams should be created in StarUML and kept consistent with the
actual project.

## 1. System Architecture Diagram
User/JMeter -> Nginx -> Flask container replicas -> Workflow Service -> SQLite.
Host AutoScaler monitors CPU, memory and recent request rate and controls
Docker Compose replicas. After scaling it updates/reloads Nginx.

## 2. Class Diagram
Main logical classes/components:
- Workflow
- Task
- WorkflowService
- MetricsCollector
- AutoScaler
- NginxLoadBalancer
- DockerManager
- Database

Relationships:
Workflow contains Tasks.
WorkflowService executes Workflow.
MetricsCollector supplies measurements.
AutoScaler decides scale action.
DockerManager changes replica count.
NginxLoadBalancer distributes requests.
Database persists workflow/task/scaling data.

## 3. Object Diagram
Example:
workflow01:Workflow
task01:Task
task02:Task
service01:WorkflowService
container01:FlaskContainer
nginx01:NginxLoadBalancer

## 4. Use Case Diagram
Actor:
- User
- Test Engineer / JMeter

Use cases:
- Submit Workflow
- Execute Tasks
- View Monitoring Dashboard
- Monitor Workload
- Scale Up Containers
- Scale Down Containers
- Balance Requests
- Record Results
- Run Performance Test

## 5. Activity Diagram
Start -> Submit Workflow -> Nginx -> Select Flask Replica ->
Execute Task 1 -> Task 2 -> Task 3 -> Store Result -> Return Response -> End.

Monitoring branch:
Collect CPU/Memory/Request Rate -> Compare Thresholds ->
Scale Up / Maintain / Scale Down -> Update Nginx -> Continue Monitoring.

## 6. Sequence Diagram
User -> Nginx -> Flask -> WorkflowService -> SQLite -> Flask -> Nginx -> User.

Scaling:
Monitor -> AutoScaler -> Docker Compose -> Flask Replicas ->
Docker IP Discovery -> Nginx Config -> Nginx Reload.

## 7. Collaboration Diagram
1. User sends workflow.
2. Nginx forwards request.
3. Flask receives workflow.
4. WorkflowService executes tasks.
5. SQLite stores workflow/task data.
6. Flask returns result.
7. Monitoring records/derives workload metrics.
8. AutoScaler changes replicas when thresholds are sustained.

## 8. Statechart Diagram
Workflow:
CREATED -> RUNNING -> COMPLETED
CREATED -> RUNNING -> FAILED

Container:
ACTIVE -> HIGH LOAD -> SCALE UP
ACTIVE -> NORMAL -> ACTIVE
ACTIVE -> LOW LOAD -> SCALE DOWN

## 9. Component Diagram
Components:
- Frontend
- Nginx
- Flask Application
- Workflow Service
- Monitoring
- AutoScaler
- Docker Engine
- SQLite
- JMeter

## 10. Deployment Diagram
Node: User Browser
Node: Test Machine / Host
- Nginx container
- Flask container 1
- Flask container 2
- Flask container 3
- SQLite data volume
- AutoScaler process
- Docker Engine

JMeter runs on the test machine/host.
