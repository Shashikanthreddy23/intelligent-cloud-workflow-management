# Project Report Content

## Abstract
This project presents a lightweight cloud workflow management system that
combines Docker-based application containers, Nginx load balancing, Flask
workflow processing, workload monitoring, and adaptive threshold-based
auto-scaling. The system increases or decreases the number of application
containers according to measured workload conditions and uses Nginx to
distribute requests. Apache JMeter is used to generate controlled workloads
and measure response time, throughput, resource utilization, and scaling
behavior.

## Introduction
Cloud applications can experience changing workloads. A fixed number of
application instances may waste resources during low demand and may become
overloaded during high demand. This project demonstrates a practical
lightweight solution using open-source technologies.

## Existing System
Traditional fixed-resource deployments keep a predefined number of servers
or containers. More sophisticated research systems may use computationally
expensive optimization or AI techniques.

## Proposed System
The proposed system uses Flask for workflow processing, Docker for isolated
application instances, Nginx for request distribution, a monitoring
component for workload observation, and a threshold-based adaptive controller
for scaling.

## Research Gap
The mini-project focuses on an explainable and easy-to-demonstrate approach
rather than complex AI-based optimization. The contribution is the
integration of workflow processing, container scaling, load balancing and
performance testing in a small practical system.

## Problem Statement
Existing cloud workflow management systems can require complex algorithms and
high computational resources. A lightweight system is therefore developed
to dynamically scale resources and distribute workloads using open-source
components.

## Objectives
- Dynamically scale computing resources.
- Increase resources during high workload.
- Decrease resources during low workload.
- Distribute requests across active containers.
- Reduce overload and unnecessary resource consumption.
- Measure system behavior using load testing.

## Methodology
1. Build Flask workflow application.
2. Containerize it with Docker.
3. Run multiple replicas.
4. Place Nginx in front of the application.
5. Monitor workload and resources.
6. Apply threshold-based scaling with cooldown.
7. Test using JMeter.
8. Compare fixed and adaptive configurations.

## Experimental Setup
Record the actual:
- CPU
- memory
- request rate
- active containers
- response time
- throughput
- scaling events

## Results
Insert measured JMeter and monitoring values here. Do not claim an
improvement unless it is supported by measurements.

## Advantages
- Lightweight
- Open-source
- Easy to explain
- Easy to demonstrate
- Container-based isolation
- Adaptive resource usage

## Limitations
- Intended for a mini-project rather than production cloud infrastructure.
- Thresholds require tuning.
- Docker-based scaling is not equivalent to a full cloud orchestration
  platform.
- Monitoring is intentionally lightweight.

## Future Scope
- Kubernetes-based orchestration
- Predictive scaling
- More advanced workload prediction
- Distributed persistent storage
- Cloud deployment

## Conclusion
The project demonstrates how adaptive auto-scaling and Nginx load balancing
can be combined with Docker and Flask to create a practical cloud workflow
management prototype.
