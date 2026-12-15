# NAJDA – Conceptual System Model

**Task:** 02 – Conceptual Modeling  
**Version:** 1.0  
**Project type:** Academic discrete-event simulation  
**Implementation:** Python + SimPy  
**Status:** Initial conceptual model; parameters will be finalized during implementation.

---

## 1. Purpose of the Conceptual Model

This document describes what the NAJDA simulation represents before the system is translated into Python code. It defines the system boundary, entities, attributes, activities, resources, queues, state variables, events, inputs, outputs, and simplifying assumptions.

The model represents a **fictional network of hospitals responding to one simulated mass-casualty incident**. The Warraq incident is the project's inspiration only. NAJDA does not reconstruct that event and does not assess the performance of any real hospital, ambulance service, or emergency-response team. All operational data in the initial model will be synthetic.

## 2. System Definition

The simulated system begins when an emergency incident is reported and the model generates the patients associated with that incident. It represents the dispatch of ambulances, transportation of patients, selection of a destination hospital, and the processing of patients through hospital emergency services.

The model also tracks selected medical supplies at each hospital and represents inventory consumption and replenishment.

**Main study question:** How do different ambulance-dispatch and hospital-allocation policies affect patient waiting time, response time, hospital workload, resource utilization, and inventory shortages in a simulated emergency network?

## 3. System Boundary and Environment

### 3.1 Inside the system boundary

- One simulated emergency incident.
- A generated group of patients with synthetic attributes.
- A configurable ambulance fleet.
- A fictional incident location and fictional hospital locations.
- Three configurable hospitals in the initial version.
- Ambulance dispatch, scene travel, pickup, hospital transport, and return-to-base time.
- Hospital selection using configurable allocation strategies.
- Hospital arrival, triage queue, treatment queue, and limited staff/treatment capacity.
- Consumption of selected generic medical supplies during simulated treatment.
- Periodic inventory review and replenishment with a configurable lead time.
- Event logging, performance measurement, and comparison of experiments.

### 3.2 Outside the system boundary

- Real emergency-call and government dispatch systems.
- Real GPS tracking, live road traffic, and road-network routing.
- Real patient records or personally identifiable information.
- Medical diagnosis, treatment recommendations, or clinical decision-making.
- Real hospital operating capacity, actual ambulance availability, or verified operational data.
- Detailed clinical outcomes and long-term patient recovery.
- Detailed modelling of every hospital department.

### 3.3 Environment inputs

The environment provides the incident occurrence, the synthetic incident-to-hospital travel-time assumptions, and replenishment deliveries after their modelled lead times. These are represented as inputs to the simulation; they are not connected to live external services.

## 4. Model Classification

| Characteristic | NAJDA model |
|---|---|
| System type | Open system: patients and supply deliveries enter, while completed cases leave the modelled process |
| Behaviour | Stochastic: arrivals, patient attributes, travel times, service times, and selected supply demands may vary |
| Time representation | Dynamic: the system state changes as simulation time advances |
| Event structure | Discrete-event: state changes occur at identifiable events such as arrival, service start, and service completion |
| Run type | Terminating simulation with a configurable observation horizon; the initial target is 120 simulated minutes |

## 5. Main Entities and Attributes

Entities are the objects of interest that move through, or are represented within, the system. Attributes describe their properties.

| Entity | Important attributes | Purpose in the model |
|---|---|---|
| Incident | `incident_id`, `location_id`, `report_time`, `patient_count` | Represents the simulated emergency event |
| Patient | `patient_id`, `incident_id`, `priority`, `required_service`, `creation_time`, `assigned_hospital`, `status` | Moves through ambulance and hospital processes |
| Ambulance | `ambulance_id`, `current_status`, `current_location`, `available_time` | Transports one patient per trip in the initial model |
| Hospital | `hospital_id`, `location_id`, `supported_services`, configured capacities | Represents a destination and its available service resources |
| Supply item | `item_id`, `on_hand`, `on_order`, `target_level`, `review_period`, `lead_time` | Tracks a generic medical-supply item at a hospital |
| Replenishment order | `order_id`, `hospital_id`, `item_id`, `quantity`, `order_time`, `expected_arrival_time` | Represents an order placed to replenish inventory |

Patient priority and required-service values are **synthetic operational labels** used to test queue and allocation policies. They are not clinical assessments or treatment instructions.

## 6. Resources

Resources have limited capacity. A process may need to request a resource and wait until it becomes available.

| Resource | Where it is used | Capacity source |
|---|---|---|
| Ambulances | Dispatch and transportation | Configurable fleet size |
| Triage staff | Initial hospital assessment queue | Configured staff count per hospital |
| Emergency doctors | Treatment queue | Configured doctor count per hospital |
| Treatment spaces | Emergency treatment | Configured treatment-space count per hospital |

For the initial model, ICU beds and inter-hospital transfers are not part of the core patient pathway. They may be added only after the base model works and is verified.

## 7. Activities and Processes

Activities consume simulated time and may require one or more resources.

| Activity | Description | Main time input |
|---|---|---|
| Incident reporting and patient generation | Creates the incident and its synthetic patient group | Incident configuration / generation rule |
| Ambulance dispatch | Assigns an available ambulance to a waiting patient | Dispatch rule and ambulance availability |
| Travel to incident scene | Ambulance travels from its current location to the incident | Synthetic travel-time input |
| Scene pickup | Patient is assigned to the ambulance | Configured pickup duration |
| Destination selection | Allocation policy selects an eligible hospital | Hospital capabilities, estimated travel time, and current load |
| Travel to hospital | Ambulance transports the patient to the selected hospital | Synthetic travel-time input |
| Hospital triage | Patient waits for and receives an initial assessment | Triage service-time distribution |
| Emergency treatment | Patient waits for and receives the modelled service | Treatment service-time distribution |
| Ambulance return | Ambulance returns to its base and becomes available again | Synthetic return-time input |
| Inventory review | Hospital checks inventory position at scheduled review times | Review period `N` |
| Replenishment | Ordered supply arrives after the configured delay | Lead-time input |

## 8. Queueing-System Design

Each hospital has two service stages in the initial model:

1. **Triage queue:** patients wait for an available triage staff member.
2. **Emergency treatment queue:** patients wait for an available doctor and treatment space.

The initial queue discipline is priority-based using the synthetic patient priority value. FIFO is used among patients with equal priority. Queue capacities and resource capacities are configurable; a finite queue capacity will be used only if it is explicitly enabled in the experiment configuration. The hospital waiting capacity is configured by `max_waiting` (see §12): it caps the *projected pre-treatment population* committed to the hospital — patients allocated and in transit, physically waiting in either queue, or receiving triage service — retaining each patient's single capacity slot from allocation until treatment admission. `None` means unlimited.

The ambulance dispatch process also has a waiting list for patients who have not yet been assigned an available ambulance. Its dispatch order follows the configured priority rule, with FIFO for equal priorities.

The exact probability distributions and their parameters will be selected in the input-modelling task. The conceptual model does not assume that every process must follow an exponential distribution.

## 9. System State Variables

State variables capture the minimum information needed to describe the system at a point in simulation time.

| State variable | Meaning |
|---|---|
| `waiting_for_ambulance` | Number of patients waiting for an ambulance |
| `available_ambulances` | Number of ambulances currently available |
| `ambulances_in_use` | Number of ambulances dispatched or travelling |
| `hospital_triage_queue[h]` | Number of patients waiting for triage at hospital `h` |
| `hospital_treatment_queue[h]` | Number of patients waiting for treatment at hospital `h` |
| `busy_triage_staff[h]` | Number of triage staff currently busy |
| `busy_doctors[h]` | Number of doctors currently busy |
| `occupied_treatment_spaces[h]` | Number of treatment spaces currently occupied |
| `inventory_on_hand[h, item]` | Available quantity of an item at hospital `h` |
| `inventory_on_order[h, item]` | Quantity ordered but not yet received |
| `patient_status[patient_id]` | Current process stage for each patient |

Here, `h` identifies a hospital and `item` identifies a generic medical-supply category.

## 10. Events

An event is an instantaneous occurrence that can change the state of the system.

### 10.1 Exogenous events

These originate outside the modelled operational process or are supplied as external inputs:

- Emergency incident reported.
- Scheduled or generated external supply delivery becomes available.

### 10.2 Endogenous events

These are caused by processes taking place inside the model:

- Patient created from the incident.
- Ambulance assigned and dispatched.
- Ambulance arrives at the scene.
- Patient picked up.
- Hospital destination selected.
- Ambulance arrives at a hospital.
- Triage starts and completes.
- Emergency treatment starts and completes.
- Ambulance returns to base and becomes available.
- Inventory review occurs and an order is placed.
- Inventory is consumed or a shortage is recorded.

## 11. High-Level Patient Flow

```mermaid
flowchart TD
    A[Incident reported] --> B[Generate incident and synthetic patients]
    B --> C[Patients wait for an available ambulance]
    C --> D[Assign ambulance]
    D --> E[Travel to incident scene]
    E --> F[Pick up patient]
    F --> G[Select eligible hospital using allocation policy]
    G --> H[Transport patient to hospital]
    H --> I[Join hospital triage queue]
    I --> J[Triage service]
    J --> K[Join emergency treatment queue]
    K --> L[Emergency treatment]
    L --> M[Record supplies consumed and performance metrics]
    M --> N[Complete modelled emergency service]
    E --> O[Ambulance returns to base after transport]
    O --> C
```

The diagram shows the main patient pathway. The ambulance return process runs independently after the patient has been delivered to the hospital. Inventory review and replenishment run as separate background processes for each hospital.

## 12. Hospital Allocation Logic – Conceptual Rules

The allocation engine receives a patient and the available hospital information. It first removes hospitals that do not support the patient's synthetic required-service category or cannot accept the patient under the experiment's capacity rules. It then applies the selected strategy to the eligible hospitals.

The initial strategies to compare are:

- **Nearest eligible hospital:** choose the eligible hospital with the shortest estimated travel time.
- **Least-loaded eligible hospital:** choose the eligible hospital with the lowest configured load measure.
- **Nearest capable hospital:** from the same eligible set (supports the required service and below its configured `max_waiting` waiting limit), choose the nearest hospital that currently has both a free doctor and a free treatment space. This immediate pair is a strategy-specific preference: the other strategies may select a hospital whose treatment resources are all occupied, provided waiting capacity remains.

Two distinct measurements must not be conflated. The **physical waiting count** is the number of patients physically present in the triage and treatment queues (patients in service excluded); it is what `current_load` (below) and queue-length reporting use. The **projected pre-treatment count** used for allocation eligibility additionally includes each allocated patient's reservation while that patient is not yet represented in a physical queue — in transit or receiving triage service. Each patient contributes exactly **one** projected slot from allocation until treatment admission (in transit → triage queue → triage service → treatment queue), after which the reservation is released; a patient is never counted twice. `max_waiting` therefore caps this projected population (`None` = unlimited, `0` = no allocation), not merely the instantaneous physical queues — the historical field name is retained for backward compatibility even though the enforced quantity is broader than physical waiting alone. The cap is enforced atomically on the supported production allocation path (a reservation is created at allocation time in the simulation, before transport). Direct hospital admissions that bypass allocation acquire no reservation and are not independently guarded by this mechanism; they are counted only once physically waiting.

If no hospital is eligible, the model records an unallocated case. It must not silently assign the patient to an incapable or full hospital. The handling of this case will be defined and tested during implementation.

### Hospital load measure (least_loaded)

The **least-loaded eligible hospital** strategy uses the following bottleneck resource pressure definition, `current_load`. Let `BT` be the busy triage staff count, `QT` the triage queue length, `BD` the busy doctors count, `BS` the occupied treatment spaces, `QH` the shared treatment admission queue length, and `T`, `D`, `S` the configured triage staff, doctor, and treatment-space capacities (all guaranteed positive by configuration validation):

```python
triage_pressure = (BT + QT) / T
doctor_pressure = (BD + QH) / D
space_pressure = (BS + QH) / S

current_load = max(
    triage_pressure,
    doctor_pressure,
    space_pressure,
)
```

Semantics:

- Each pressure component measures occupied capacity plus waiting demand for that resource, normalized by that resource's own capacity.
- A patient waiting for treatment requires both a doctor and a treatment space, so `QH` contributes to both the doctor-pressure and space-pressure components. The components are evaluated independently and combined by maximum; they are never added together.
- `current_load` represents **bottleneck resource pressure**, not measured utilization. Utilization is a time-averaged quantity reported separately; this load is a snapshot at the allocation instant.
- The score is non-negative and may exceed `1.0` when demand (occupancy plus queue) exceeds a resource's capacity.
- As a snapshot decision measure for `least_loaded`, it does not predict service duration, future arrivals, or travel time. When hospitals have equal load, the existing travel-time tie-break applies.

Worked example: with `T=2, D=3, S=4` and `BT=1, QT=1, BD=1, BS=1, QH=2`, the pressures are triage `2/2 = 1.0`, doctor `3/3 = 1.0`, and space `3/4 = 0.75`, so `current_load = 1.0`. In an asymmetric overload with `T=2, D=3, S=4`, `BD=3, BS=3, QH=4`, doctor pressure is `7/3 ≈ 2.333` and space pressure is `7/4 = 1.75`, so `current_load = 2.333` (the doctor is the bottleneck).

## 13. Inventory Logic – Conceptual Rules

Each hospital maintains its own inventory for selected generic medical supplies. Treatment consumes a configured quantity of supplies. Inventory is reviewed every `N` simulation-time units. At review time, the model calculates an order quantity `Q_i` to raise the inventory position toward the target level `M`, taking on-hand and on-order quantities into account.

An order is received after its configured lead time. If a treatment requests more stock than is available, the model records the shortage according to the inventory rule selected for that experiment. Exact cost values and shortage-handling rules will be defined in the inventory implementation task.

The implemented shortage rule is **lost sales**: consumption is capped at on-hand stock, the unmet remainder is recorded as shortage units, treatment continues, and no backorder is carried. Inventory conservation therefore reads `final_on_hand = initial_on_hand + delivered − fulfilled_consumption` and `requested = fulfilled + shortage` per item. The **zero-on-hand duration** is reported separately from shortage units: an item is in a zero-stock interval whenever `on_hand == 0` — beginning at t=0 if initial stock is zero, or when consumption reduces stock to zero — and the interval closes when a receipt raises on-hand above zero; repeated demands while at zero do not open additional intervals. The reported duration is the cumulative length of such intervals (an interval still open at the horizon is measured through the horizon), per item per hospital. It is distinct from cumulative unmet demand (shortage units).

All inventory transitions at one simulated timestamp follow a fixed phase order, enforced by a per-hospital inventory clock/barrier rather than process creation order: **(1)** receipts from orders placed earlier, **(2)** treatment consumption demands (in treatment-admission order), **(3)** periodic reviews and new orders, **(4)** zero-lead deliveries created by those reviews. A receipt due at *t* is therefore available to demand at *t*; demand at *t* is applied before the review at *t* computes its order; and a zero-lead order created at *t* cannot retroactively fulfil demand already processed at *t*. The simulation horizon is exclusive: transitions scheduled exactly at the horizon H are not processed.

## 14. Inputs and Outputs

### 14.1 Main inputs

- Number of patients generated by the incident.
- Patient priority and required-service mix.
- Ambulance fleet size and travel-time assumptions.
- Number of hospitals and their supported services.
- Triage staff, doctors, and treatment-space capacities.
- Triage and treatment service-time distributions.
- Inventory starting levels, target levels `M`, review periods `N`, and lead times.
- Allocation strategy and random seed.

### 14.2 Main outputs

- Number of patients generated, transported, treated, and left unallocated.
- Time from incident report to hospital arrival.
- Waiting time in ambulance, triage, and treatment queues.
- Total time in the modelled system.
- Queue lengths over time.
- Utilization of ambulances, triage staff, doctors, and treatment spaces.
- Inventory levels, replenishment orders, and shortage quantities/durations.
- Comparison of the allocation strategies across repeated simulation runs.

### 14.3 KPI definitions (implemented)

All durations are in simulated minutes, counts are unitless, and utilizations are dimensionless ratios in [0,1]. Population categories are disjoint: **generated** = all pre-generated patients; **entered** = patients released into the simulation (`waiting_ambulance` timestamp present); **not_yet_released** = generated − entered; **completed** / **unallocated** = terminal outcomes; **still_in_system** = entered − completed − unallocated. Invariants: `generated = entered + not_yet_released` and `entered = completed + unallocated + still_in_system`.

- **Ambulance wait** (completed observations): `ambulance_assigned − waiting_ambulance` over patients with both timestamps. **Triage wait:** `triage_start − triage_wait_start`. **Treatment wait:** `treatment_start − treatment_wait_start` (wait starts at triage completion; stops only when doctor *and* space are granted). **Response time:** `hospital_arrival − incident_report_time` over patients who arrived (any other definition would differ by the report→creation offset). **Time in system:** `treatment_end − created` over completed patients only.
- **Censored counts** (incomplete at the horizon, never mixed into completed samples and never estimated): a stage wait is censored when its start timestamp exists but its end timestamp does not (entered patients only for ambulance/response); response-time pending = entered, non-terminal, no hospital arrival (`completed`/`unallocated` are the only terminal states); system-time censoring = entered, non-terminal, no `treatment_end`. Counts may overlap across stages.
- **Queue lengths:** reconstructed membership over half-open intervals `[entry, exit)` from the timestamps above (ambulance: waiting→assigned, global; triage: wait-start→triage-start per hospital; treatment: wait-start→treatment-start per hospital). Only timestamps **strictly before** the exclusive horizon H are processed; each series begins at (0, 0) (post-transition value if events occur at 0) and ends at (H, final length), with same-timestamp deltas grouped into one point. Consequently the area under a queue curve equals the sum of horizon-truncated individual waits: `∫₀ᴴ Q(t) dt = Σ Wᵢ⁽ᴴ⁾`.
- **Transport stages:** `patients_to_scene` (assigned, not yet at scene), `patients_at_scene` (at scene, not yet picked up), `patients_picked_up` (current `picked_up` status — transient), `patients_picked_up_total` (cumulative pickup events), `patients_to_hospital` (status `in_transit`). The legacy `in_transit` KPI is their status-union alias retained for compatibility.
- **Treatment backlog:** a hospital has backlog when its treatment queue is nonempty, regardless of resources; it is *blocked by doctors* / *blocked by spaces* when the queue is nonempty and available doctors/spaces are zero. The legacy `hospitals_at_capacity` key retains its original published meaning (backlog **and** no available treatment space) for backward compatibility; use the blocked-by-distinct keys for resource-specific diagnosis.
- **Utilization:** total busy resource-time ÷ (capacity × H) per resource class (ambulances; triage staff; doctors; treatment spaces), with still-active intervals at the horizon counted only up to H. This time-averaged measure is distinct from allocation `current_load` (§12), a snapshot bottleneck pressure that may exceed 1.
- **Statistics:** within-run patient summaries are **descriptive only** (`ci95_*` are `None`): patients in one replication are correlated, so no independent-sample confidence interval is presented. Sample variance uses `ddof=1` (0 for n<2), percentiles use explicit linear interpolation, empty samples return the documented 0.0 sentinel distinguished by `n=0`. Inferential intervals over *independent replication means* belong to repeated-experiment analysis (Task 11), where the generic summary helper retains its Student-t CI capability.

### 14.4 Experiments and queueing-theory validation

Independent replications (`run_replications`) deep-copy the complete base configuration and change **only** the seed (`base.seed + i`, i = 0..n−1), so every custom hospital, ambulance, inventory, distribution, incident, and movement setting survives; the caller’s base object is never mutated and replications share no mutable nested state. `compare_strategies` either builds default configurations from its scalar parameters (existing behaviour, seed+i per strategy — the same seed sequence for every strategy) or, when an explicit `base_config` is supplied, deep-copies it per replication changing only strategy and seed. A replication that raises fails the whole call: failures are never skipped or replaced with zeroes. Inferential confidence intervals are computed **only** over independent replication-level summaries with a Student-t interval (`mean ± t₀.₉₇₅,ₙ₋₁ · s/√n`, sample variance `ddof=1`); within-run patient observations remain descriptive (§14.3).

Queueing-theory validation uses a controlled M/M/c harness (`mmc_verification`), not the full emergency model: Poisson arrivals (λ), exponential service (μ), c identical parallel servers, FCFS, no abandonment/blocking/preemption, stable load ρ = λ/(cμ) < 1. With `a = λ/μ`, Erlang-C gives `P₀ = [Σ_{k<c} aᵏ/k! + aᶜ/(c!(1−ρ))]⁻¹`, `P(wait) = [aᶜ/(c!(1−ρ))]·P₀`, `Wq = P(wait)/(cμ−λ)`, `Lq = λWq`, `W = Wq + 1/μ`, `L = λW`. Estimates are measured over an explicit observation window `[warmup, H]` (warm-up arrivals excluded from wait/system samples; busy-time, queue-length and number-in-system areas clipped to the window; the horizon is exclusive), and Little’s law `L ≈ λW`, `Lq ≈ λWq` is checked against the *observed* in-window arrival rate. Right-censoring is reported explicitly per replication: `n_arrivals_window = n_wait_completed + n_wait_censored = n_system_completed + n_system_censored`, where censored waits/system times never enter completed means (a completion at exactly H is censored, since H is exclusive). Optional deterministic `arrival_times`/`service_times` inputs drive the same harness for exact boundary verification. Multi-replication validation (20 independent seeds per model, warm-up discarded) confirms theory within replication-level 95% t-intervals for utilisation, Wq, W, Lq and L in both M/M/1 and M/M/c. Tolerances are relative bands justified by replication sampling variability over long horizons — never exact equality. This validates the queue/resource mechanism against steady-state theory; it does not claim the full multi-stage NAJDA model (priority dispatch, two-stage hospital flow, allocation, inventory) is itself an M/M/c system, nor does it validate against real-world hospital data (all inputs are synthetic).

## 15. Initial Simplifying Assumptions

1. The model contains one incident in its initial version.
2. The initial network contains three fictional hospitals; the number is configurable.
3. All patient and hospital data are synthetic and documented in configuration files.
4. Each ambulance carries one patient per trip in the initial version.
5. Ambulance travel times are predefined or generated from synthetic inputs; no live road network is used.
6. Each hospital has one triage stage followed by one emergency-treatment stage.
7. Patient priority is an input label generated for the experiment, not a medical diagnosis.
8. Patients with equal priority follow FIFO order.
9. Staff and treatment spaces have fixed capacities during one experiment run.
10. The initial observation horizon is 120 simulated minutes; it can be changed in configuration.
11. Inventory items are generic supply categories with synthetic consumption and replenishment parameters.
12. Inter-hospital transfers, ICU pathways, detailed treatment protocols, and clinical outcomes are deferred extensions.

## 16. Course Alignment

| Course topic | Conceptual-model application |
|---|---|
| Chapter 1 – Introduction | System boundary, environment, entities, attributes, activities, events, state variables, and modelling assumptions |
| Chapter 2 – Probability | Random patient attributes, travel times, service times, and inventory demand inputs |
| Chapter 3 – Queuing Simulation | Calling population, arrival process, queues, queue discipline, service mechanisms, and limited resources |
| Chapter 4 – Inventory Simulation | Inventory level, target level `M`, review period `N`, order quantity `Q_i`, and lead time |
| Chapter 5 – Random-Number Generation | Reproducible generation of random inputs |
| Chapter 6 – Input Modeling | Selection and parameterization of input distributions |
| Chapter 7 – Output Analysis | Performance measures and comparison of repeated experiments |

## 17. What This Model Does Not Claim

NAJDA is an academic operations-simulation model. It can compare hypothetical policies under documented assumptions. It cannot establish what actually happened at the Warraq incident, evaluate the real readiness of any named hospital, recommend where a real patient should be sent, or replace decisions made by qualified emergency professionals.

---

**Completion criterion for Task 02:** The system boundary, entities, resources, activities, queues, state variables, events, patient flow, and initial assumptions are documented and internally consistent. Use this document as the conceptual reference when reviewing the implementation. The single source of truth for remaining implementation tasks is [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md).
