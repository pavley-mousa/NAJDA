# NAJDA — Conceptual System Model

**Task:** 02 — Conceptual Modeling  
**Version:** 1.0  
**Project type:** Academic discrete-event simulation  
**Implementation:** Python and SimPy  
**Status:** Initial conceptual model; detailed parameters will be finalized during implementation.

## 1. Purpose

This document defines the system represented by NAJDA before implementation. It describes the system boundary, entities, attributes, activities, resources, queues, state variables, events, inputs, outputs, and simplifying assumptions.

The model represents a **fictional network of hospitals responding to one simulated mass-casualty incident**. The Warraq incident is an inspiration only. NAJDA does not reconstruct that event or assess any real hospital or emergency-response team. Operational data are synthetic.

## 2. System Definition

The system begins when an emergency incident is reported and synthetic patient cases are generated. It includes ambulance dispatch and transport, hospital selection, patient processing through hospital emergency services, and tracking of selected medical supplies.

**Study question:** How do ambulance-dispatch and hospital-allocation policies affect response time, patient waiting time, hospital workload, resource utilization, and inventory shortages?

## 3. System Boundary

### Inside the boundary

- One simulated incident and synthetic patient population.
- A configurable ambulance fleet.
- Fictional incident and hospital locations.
- Three configurable fictional hospitals.
- Ambulance dispatch, travel to scene, pickup, travel to hospital, and return-to-base time.
- Hospital selection using configurable allocation strategies.
- Hospital triage and emergency-treatment queues.
- Limited staff and treatment-space capacity.
- Medical-supply consumption, periodic review, and replenishment.
- Event logging and performance measurement.

### Outside the boundary

- Live emergency-call or government dispatch systems.
- Real GPS, live traffic, or road-network routing.
- Real patient records or personal data.
- Medical diagnosis, treatment recommendations, or clinical decisions.
- Verified real hospital capacity or operational records.
- Detailed long-term clinical outcomes or every hospital department.

The environment supplies synthetic incident inputs, travel-time assumptions, and replenishment deliveries after modelled lead times. There are no live external-service connections.

## 4. Model Classification

| Characteristic | Classification |
|---|---|
| System type | Open: cases and supply deliveries enter; completed cases leave |
| Behaviour | Stochastic: selected arrivals, attributes, travel times, service times, and demand vary |
| Time | Dynamic |
| Event structure | Discrete-event |
| Run type | Terminating, with an initial configurable horizon of 120 simulated minutes |

## 5. Entities and Attributes

| Entity | Example attributes | Role |
|---|---|---|
| Incident | ID, location, report time, patient count | Generates patient cases |
| Patient | ID, incident ID, priority label, required service, creation time, assigned hospital, status | Moves through ambulance and hospital processes |
| Ambulance | ID, status, current location, available time | Transports one patient per trip in the initial model |
| Hospital | ID, location, supported services, configured capacities | Destination with limited service resources |
| Supply item | ID, on-hand quantity, on-order quantity, target level, review period, lead time | Tracks generic medical supplies |
| Replenishment order | ID, hospital, item, quantity, order time, expected arrival | Replenishes inventory |

Patient priority and required-service categories are synthetic operational labels for testing policies. They are not clinical assessments or treatment instructions.

## 6. Resources

| Resource | Use | Capacity |
|---|---|---|
| Ambulances | Dispatch and transportation | Configured fleet size |
| Triage staff | Initial assessment | Configured count per hospital |
| Emergency doctors | Treatment | Configured count per hospital |
| Treatment spaces | Emergency treatment | Configured count per hospital |

ICU beds and inter-hospital transfers are deferred until the base model is working and verified.

## 7. Activities and Processes

| Activity | Description | Main time input |
|---|---|---|
| Incident and patient generation | Creates incident and synthetic patient group | Incident configuration |
| Ambulance dispatch | Assigns available ambulance to waiting patient | Dispatch rule and availability |
| Travel to scene | Ambulance travels to incident | Synthetic travel-time input |
| Scene pickup | Patient boards ambulance | Configured pickup duration |
| Hospital selection | Allocation policy selects eligible hospital | Capability, travel time, current load |
| Travel to hospital | Ambulance transports patient | Synthetic travel-time input |
| Triage | Patient waits and receives initial assessment | Triage service-time distribution |
| Emergency treatment | Patient waits and receives modelled service | Treatment service-time distribution |
| Ambulance return | Ambulance returns to base | Synthetic return-time input |
| Inventory review | Hospital checks inventory position | Review period N |
| Replenishment | Ordered supply arrives | Lead-time input |

## 8. Queueing-System Design

Each hospital has two initial service stages:

1. **Triage queue:** patients wait for an available triage staff member.
2. **Emergency-treatment queue:** patients wait for an available doctor and treatment space.

The initial discipline is priority-based using synthetic priority labels. FIFO applies among patients with equal priority. Queue and resource capacities are configurable. A finite queue capacity is used only when explicitly enabled.

The ambulance-dispatch process also has a waiting list for cases awaiting an available ambulance. It follows the configured priority rule, with FIFO for equal priority.

Input distributions and parameters will be selected during input modeling. The conceptual model does not assume every process must be exponential.

## 9. State Variables

| State variable | Meaning |
|---|---|
| waiting-for-ambulance | Number of patients waiting for an ambulance |
| available-ambulances | Number of ambulances currently available |
| ambulances-in-use | Number of ambulances dispatched or travelling |
| hospital-triage-queue[h] | Number waiting for triage at hospital h |
| hospital-treatment-queue[h] | Number waiting for treatment at hospital h |
| busy-triage-staff[h] | Number of triage staff currently busy |
| busy-doctors[h] | Number of doctors currently busy |
| occupied-treatment-spaces[h] | Number of treatment spaces currently occupied |
| inventory-on-hand[h,item] | Available quantity of an item at hospital h |
| inventory-on-order[h,item] | Quantity ordered but not yet received |
| patient-status[id] | Current process stage for a patient |

Here, h identifies a hospital and item identifies a generic supply category.

## 10. Events

### Exogenous events

- Emergency incident reported.
- External supply delivery becomes available at the end of its modelled lead time.

### Endogenous events

- Patient created.
- Ambulance assigned and dispatched.
- Ambulance arrives at scene.
- Patient picked up.
- Hospital destination selected.
- Ambulance arrives at hospital.
- Triage starts and completes.
- Emergency treatment starts and completes.
- Ambulance returns to base and becomes available.
- Inventory review occurs and an order is placed.
- Inventory is consumed or a shortage is recorded.

## 11. Patient Flow

~~~mermaid
flowchart TD
    A[Incident reported] --> B[Generate incident and synthetic patients]
    B --> C[Wait for available ambulance]
    C --> D[Assign ambulance]
    D --> E[Travel to incident scene]
    E --> F[Pick up patient]
    F --> G[Select eligible hospital]
    G --> H[Transport patient to hospital]
    H --> I[Join triage queue]
    I --> J[Triage service]
    J --> K[Join treatment queue]
    K --> L[Emergency treatment]
    L --> M[Record supply use and metrics]
    M --> N[Complete modelled service]
    E --> O[Ambulance returns to base]
    O --> C
~~~

The ambulance return process runs independently after the patient is delivered. Inventory review and replenishment run as separate background processes for each hospital.

## 12. Hospital Allocation Logic

The allocation engine receives a patient and hospital information. It first removes hospitals that do not support the required synthetic service category or cannot accept the case under the experiment's capacity rules. It then applies the selected strategy:

- **Nearest eligible hospital:** shortest estimated travel time.
- **Least-loaded eligible hospital:** lowest defined workload measure.
- **Nearest capable hospital:** nearest hospital with the required modelled service and capacity.

If no hospital is eligible, the model records an unallocated case. It must not silently assign the patient to an incapable or full hospital. The exact handling will be implemented and tested.

## 13. Inventory Logic

Each hospital maintains its own stock for selected generic medical supplies. Treatment consumes configured quantities. Inventory is reviewed every N simulation-time units. At review time, the model calculates order quantity Qi to raise inventory position toward target level M, considering on-hand and on-order quantities.

An order is received after its configured lead time. If a treatment requests more stock than is available, the model records a shortage according to the selected experiment rule. Cost values and shortage handling will be defined in the inventory implementation task.

## 14. Inputs and Outputs

**Main inputs**
- Patient count and priority/service mix.
- Ambulance fleet size and travel-time assumptions.
- Hospital count and supported services.
- Triage staff, doctors, and treatment-space capacities.
- Triage and treatment service-time distributions.
- Inventory starting levels, target levels M, review periods N, and lead times.
- Allocation strategy and random seed.

**Main outputs**
- Generated, transported, treated, and unallocated patient counts.
- Time from incident report to hospital arrival.
- Waiting time in ambulance, triage, and treatment queues.
- Total time in the modelled system.
- Queue lengths over time.
- Utilization of ambulances, staff, and treatment spaces.
- Inventory levels, replenishment orders, and shortage quantities/durations.
- Comparison of allocation strategies across repeated runs.

## 15. Simplifying Assumptions

1. One incident is modelled in the initial version.
2. Three fictional hospitals are used initially; the count is configurable.
3. Patient and hospital data are synthetic and documented.
4. Each ambulance transports one patient per trip initially.
5. Travel times are predefined or generated from synthetic inputs; no live road network is used.
6. Each hospital has one triage stage followed by one emergency-treatment stage.
7. Patient priority is a synthetic input label, not a medical diagnosis.
8. Equal-priority patients follow FIFO.
9. Staff and treatment-space capacities remain fixed during one run.
10. The initial observation horizon is 120 simulated minutes.
11. Inventory uses generic supply categories and synthetic demand/replenishment parameters.
12. Inter-hospital transfers, ICU pathways, detailed treatment protocols, and clinical outcomes are deferred extensions.

## 16. Course Alignment

| Course topic | Conceptual-model application |
|---|---|
| Chapter 1 — Introduction | Boundary, environment, entities, attributes, activities, events, state variables, assumptions |
| Chapter 2 — Probability | Random patient attributes, travel times, service times, inventory-demand inputs |
| Chapter 3 — Queueing Simulation | Calling population, arrivals, queues, disciplines, service mechanisms, limited resources |
| Chapter 4 — Inventory Simulation | Inventory level, target M, review period N, order quantity Qi, lead time |
| Chapter 5 — Random-Number Generation | Reproducible generation of random inputs |
| Chapter 6 — Input Modeling | Selection and parameterization of input distributions |
| Chapter 7 — Output Analysis | Performance measures and comparison of repeated experiments |

## 17. Limitations

NAJDA is an academic operations-simulation model. It compares hypothetical policies under documented assumptions. It cannot establish what happened at the Warraq incident, evaluate any real hospital, recommend a destination for an actual patient, or replace decisions made by qualified emergency professionals.

---
**Task 02 completion criterion:** The boundary, entities, resources, activities, queues, state variables, events, patient flow, and assumptions are documented and internally consistent.
