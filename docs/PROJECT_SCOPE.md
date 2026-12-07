# NAJDA — Emergency Hospital Network Simulation

**Document:** Project Scope  
**Version:** 1.0  
**Project type:** Academic discrete-event simulation  
**Implementation:** Python and SimPy

## 1. Project Overview

NAJDA models how a fictional network of hospitals may coordinate its response to one large-scale emergency incident. The model focuses on patient generation, ambulance dispatch and transport, hospital allocation, emergency-department queues, limited resources, and medical-supply inventory.

The project is inspired by public discussion of emergency-response challenges, including the incident associated with the Warraq area. NAJDA does **not** reconstruct or evaluate that event, any real hospital, or any real emergency-response team. Initial hospital capacities, patient attributes, arrival patterns, travel times, service times, and inventory levels are synthetic assumptions for academic experimentation.

## 2. Problem Statement

During a mass-casualty incident, a large number of patients may require assistance over a short period. Ambulances, hospital staff, treatment spaces, and medical supplies are limited. Hospitals may have different capacities and service capabilities, and uneven allocation can overload some facilities while other facilities retain available capacity.

NAJDA studies how alternative patient-allocation and resource-management policies affect the performance of a simulated emergency-response network.

## 3. Main Research Question

**How can patients be allocated among a network of hospitals to reduce response and waiting times while making effective use of available ambulances, hospital resources, and medical inventory?**

The project compares alternative policies under controlled simulated conditions. It does not make real-time decisions for actual patients or emergency services.

## 4. Objectives

1. Build a discrete-event simulation of one large-scale emergency incident.
2. Generate synthetic patient cases using probability-based input models.
3. Simulate ambulance availability, dispatch, travel, and return.
4. Represent multiple fictional hospitals with configurable capacities.
5. Model triage and emergency-treatment queues with limited resources.
6. Compare alternative hospital-allocation strategies.
7. Model medical-supply consumption and replenishment.
8. Collect performance metrics and analyze simulation outputs.
9. Run repeated experiments under different scenarios.
10. Verify the implementation and document model limitations.

## 5. Scope and Boundaries

### Included in the initial model

- One simulated incident and a generated group of synthetic patients.
- Three configurable fictional hospitals.
- A configurable ambulance fleet.
- Synthetic patient priority and required-service labels.
- Ambulance dispatch, scene travel, pickup, hospital transport, and return.
- Hospital selection using alternative allocation strategies.
- Triage and emergency-treatment queues.
- Configurable staff and treatment-space capacities.
- Selected generic medical-supply items.
- Periodic inventory review and replenishment with a configurable lead time.
- Event logging, performance measurement, and experiment comparison.

### Excluded from the initial model

- Medical diagnosis or clinical decision support.
- Real patient records or personally identifiable information.
- Live connections to ambulance, hospital, or government systems.
- Live GPS tracking or road-traffic prediction.
- Detailed clinical protocols or patient-outcome prediction.
- A complete model of every hospital department.
- Claims about the actual capacity or performance of any named hospital.

Inter-hospital transfers and ICU pathways may be considered after the base model is implemented and tested.

## 6. Initial Assumptions

The values below are design assumptions, not measured facts about the Warraq incident or any real hospital.

| Parameter | Initial assumption |
|---|---|
| Hospitals | 3 fictional, configurable facilities |
| Simulation horizon | 120 simulated minutes |
| Incident count | 1 |
| Patient and hospital data | Synthetic |
| Ambulance fleet | Configurable |
| Staff and treatment spaces | Configurable and capacity-limited |
| Patient priority | Simplified operational labels, not clinical triage |
| Service times | Probability-based; distributions to be justified during input modeling |
| Travel times | Synthetic or assumed; no live road network |
| Inventory | Generic medical supplies with configurable stock and lead time |

Parameters will be stored centrally in configuration files or a configuration module.

## 7. Main Entities and Resources

**Entities:** Incident, Patient, Ambulance, Hospital, Supply Item, Replenishment Order.

**Resources:** Ambulances, triage staff, emergency doctors, treatment spaces, and selected inventory items.

Entities are distinct from resources. A patient is an entity requesting service; a doctor or treatment space is a limited-capacity resource.

## 8. Main Workflow

1. Generate an incident and its synthetic patient population.
2. Place patient cases into the ambulance-dispatch process.
3. Assign an available ambulance according to the dispatch rule.
4. Travel to the incident scene and pick up the patient.
5. Select an eligible hospital using the configured allocation strategy.
6. Transport the patient to that hospital.
7. Join the hospital triage queue and receive the modelled service.
8. Join the emergency-treatment queue and request the required resources.
9. Consume the configured medical supplies and record inventory events.
10. Record performance metrics and summarize outputs at the end of the run.

## 9. Allocation Strategies

The initial comparison will include:

- **Nearest Eligible Hospital:** the eligible hospital with the shortest assumed travel time.
- **Least Loaded Eligible Hospital:** the eligible hospital with the lowest explicitly defined workload measure.
- **Nearest Capable Hospital:** the closest hospital satisfying the modelled service and capacity requirements.

Eligibility rules and load measures must be documented. These are academic policies, not recommendations for real emergency dispatch. If no hospital is eligible, the case is recorded as unallocated rather than silently assigned to an unsuitable facility.

## 10. Performance Measures

- Generated, transported, treated, and unallocated patient counts.
- Time from incident report to hospital arrival.
- Ambulance waiting, response, and transport times.
- Patient waiting time at triage and treatment queues.
- Total time in the modelled system.
- Average and maximum queue length.
- Ambulance, staff, and treatment-space utilization.
- Inventory levels, replenishment orders, and shortage quantity/duration.

Each measure will have a documented definition and calculation method. Outputs are simulation results, not predictions of clinical outcomes.

## 11. Planned Experiments

- Baseline operating conditions.
- Mass-casualty arrival surge.
- Reduced capacity at one hospital.
- Limited ambulance availability.
- Reduced starting inventory or longer replenishment lead time.
- Comparison of hospital-allocation strategies.

Multiple replications will be used when random variation materially affects results. Comparable random-number streams will be considered when comparing policies.

## 12. Course Alignment

| Course chapter | Planned application |
|---|---|
| Chapter 1 — Introduction to Modeling and Simulation | Problem definition, boundaries, conceptual model, assumptions, verification, validation |
| Chapter 2 — Probability as Used in Simulation | Random variables, probability distributions, mean, variance, cumulative distributions |
| Chapter 3 — Queueing in Simulation | Arrival and service processes, queue disciplines, priority queues, multiple servers, waiting time, utilization |
| Chapter 4 — Inventory Simulation | Inventory level, periodic review, order quantity, lead time, shortages |
| Chapter 5 — Random-Number Generation | Reproducible pseudo-random numbers and random-variate generation |
| Chapter 6 — Input Modeling | Selection and justification of input distributions and parameters |
| Chapter 7 — Output Analysis | Replications, summary statistics, confidence intervals where appropriate, comparison of results |

A course concept will only be reported as implemented after it exists and has been tested in the code.

## 13. Technology Stack

- Python — implementation language.
- SimPy — discrete-event environment, processes, events, and resources.
- NumPy and SciPy — numerical operations and probability tools.
- Pandas — storing and analyzing results.
- Matplotlib and Plotly — visual analysis.
- Streamlit — user-interface prototype.
- Pytest — automated tests.

## 14. Success Criteria

The project is successful when the simulation runs without runtime errors; patients can be generated, transported, allocated, and processed; resource capacities are enforced; waiting times and utilization are calculated from recorded events; inventory rules work as configured; allocation policies can be compared; seeded runs are reproducible; and the assumptions, experiments, limitations, and results are documented.

## 15. Limitations and Responsible Use

NAJDA is an educational model that simplifies a complex emergency-response system. Synthetic inputs may not match real-world distributions, and conclusions are limited to the assumptions and scenarios tested. The project must not be used to direct real ambulances, allocate actual patients, evaluate named medical personnel, or make clinical decisions. Any future use of real operational data requires authorization, privacy protection, and validation by relevant experts.

---
**Document status:** Initial scope definition  
**Project:** NAJDA — Multi-Hospital Emergency Response Simulation
