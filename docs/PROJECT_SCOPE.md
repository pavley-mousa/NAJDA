# NAJDA — Emergency Hospital Network Simulation

**Document:** Project Scope  
**Version:** 1.1  
**Project type:** Academic discrete-event simulation  
**Implementation:** Python and SimPy

## 1. Project Overview

NAJDA is an academic simulation of a fictional network of hospitals responding to one large-scale emergency incident. It studies how limited ambulances, hospital service capacity, and medical supplies affect the movement and processing of synthetic patient cases.

The project is inspired by public discussion of emergency-response challenges, including the incident associated with the Warraq area. NAJDA does **not** reconstruct or evaluate that event, any real hospital, or any real emergency-response team. Model parameters and operational records are synthetic unless a future source is explicitly documented and authorized.

## 2. Problem Statement

During a mass-casualty incident, many patients may require assistance over a short period. Ambulances, hospital staff, treatment spaces, and medical supplies are limited. Hospitals may differ in service capabilities and available capacity. Uneven allocation can overload one facility while another retains available capacity.

NAJDA provides a controlled simulation environment for studying how alternative ambulance and hospital-allocation policies affect operational performance.

## 3. Main Research Question

**How do alternative dispatch and hospital-allocation policies affect response time, patient waiting time, resource utilization, and medical-inventory shortages in a simulated multi-hospital emergency network?**

The project compares hypothetical policies under documented assumptions. It does not make decisions for actual patients or emergency services.

## 4. Objectives

1. Build a discrete-event model of one synthetic emergency incident.
2. Generate patient cases with configurable probabilistic attributes and arrival times.
3. Simulate ambulance dispatch, travel, transport, and return.
4. Represent multiple fictional hospitals with configurable service capabilities and capacities.
5. Model triage and emergency-treatment queues.
6. Compare hospital-allocation policies.
7. Model medical-supply consumption and replenishment.
8. Collect performance measures and analyze simulation outputs.
9. Run repeated experiments under different scenarios.
10. Verify the implementation and document its assumptions and limitations.

## 5. Scope and Boundaries

### Included in the initial model

- One simulated incident and a finite generated patient population.
- Three configurable fictional hospitals.
- A configurable ambulance fleet.
- Synthetic patient priority and required-service labels.
- Ambulance dispatch, travel to the scene, pickup, hospital transport, and return.
- Hospital selection using alternative allocation policies.
- Triage and emergency-treatment queues.
- Configurable staff and treatment-space capacities.
- Selected generic medical-supply items.
- Periodic inventory review and replenishment with configurable lead time.
- Event logging, performance measurement, and experiment comparison.

### Excluded from the initial model

- Medical diagnosis or clinical decision support.
- Real patient records or personally identifiable information.
- Live connections to ambulance, hospital, or government systems.
- Live GPS tracking or real-time road-traffic prediction.
- Detailed clinical protocols or prediction of clinical outcomes.
- Full modelling of every hospital department.
- Claims about the actual capacity or performance of any named hospital.

Inter-hospital transfers and ICU pathways are deferred extensions and are not required for the initial deliverable.

## 6. Initial Assumptions

The following values are initial design assumptions, not measured facts about the Warraq incident or any real hospital.

| Parameter | Initial assumption |
|---|---|
| Hospitals | 3 fictional, configurable facilities |
| Simulation horizon | 120 simulated minutes |
| Incident count | 1 |
| Patient and hospital data | Synthetic |
| Ambulance fleet | Configurable |
| Staff and treatment spaces | Configurable and capacity-limited |
| Patient priority | Simplified operational labels, not clinical triage |
| Service times | Configurable probability distributions |
| Travel times | Synthetic or assumed; no live road network |
| Inventory | Generic medical supplies with configurable stock and lead time |

All configurable parameters should be defined centrally rather than repeated as unexplained constants throughout the code.

## 7. Expected Deliverables

- A working SimPy discrete-event simulation.
- Configurable synthetic incident, patient, ambulance, and hospital models.
- Hospital allocation and queueing logic.
- Inventory consumption and replenishment.
- Reproducible experiments and statistical output analysis.
- Automated tests and documented model assumptions.
- A React + TypeScript interface (backed by the FastAPI layer in `api/`) that displays actual simulation results.
- A technical report and presentation suitable for academic assessment.

## 8. Success Criteria

The project is successful when:
- A simulation run completes without runtime errors.
- Patient cases can be generated, transported, allocated, and processed.
- Ambulance, staff, and treatment-space capacities are enforced.
- Waiting times and utilization are calculated from recorded event times.
- Inventory rules and lead-time replenishment behave as configured.
- Allocation policies can be compared using repeated runs.
- Runs are reproducible when the same seed and configuration are used.
- The UI displays results returned by the simulation rather than hardcoded demo values.
- Assumptions, experiments, and limitations are documented.

## 9. Limitations and Responsible Use

NAJDA is an educational model that simplifies a complex emergency-response system. Synthetic inputs may not match real-world distributions, and conclusions are limited to the assumptions and scenarios tested.

The project must not be used to dispatch real ambulances, allocate actual patients, evaluate named medical personnel, or make clinical decisions. Any future use of real operational data requires authorization, privacy protection, and validation by relevant experts.

---

**Document status:** Project scope baseline  
**Project:** NAJDA — Multi-Hospital Emergency Response Simulation

For the detailed entities, resources, events, queues, state variables, and patient flow, see [SYSTEM_MODEL.md](SYSTEM_MODEL.md). For implementation tasks and progress, see [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md).
