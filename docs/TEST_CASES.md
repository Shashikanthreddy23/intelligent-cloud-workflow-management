# Test Cases

| ID | Test | Input/Condition | Expected Result |
|---|---|---|---|
| TC01 | Health check | GET /health | healthy |
| TC02 | Home | GET / | API running |
| TC03 | Workflow | POST /api/workflow | workflow completed |
| TC04 | Multiple tasks | 3 tasks | all tasks completed |
| TC05 | Low workload | low JMeter users | approximately 1 container |
| TC06 | High workload | high JMeter users | scale-up may occur if thresholds are exceeded |
| TC07 | Load reduction | reduce users | scale-down may occur after cooldown |
| TC08 | Dashboard | open dashboard | live metrics displayed |
| TC09 | Minimum container | low load for long period | never below 1 |
| TC10 | Failure handling | invalid/unavailable service | error is reported/logged |
