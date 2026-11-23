# AGENTS.md — Peak-Hour Doctor & Service Counter Optimization Guide

## 1. Project Purpose & Core Objective

This project focuses on **healthcare capacity planning and queue optimization**: determining the optimal number of **service counters (registration/check-in desks)** and **doctors (consultation servers per department)** required during peak operating hours.

At the heart of clinic capacity optimization is a fundamental operational trade-off:
- **Cost of Under-Provisioning (Waiting Cost):** Excessive patient wait times, crowding in waiting areas, high rates of delay alerts, declining patient satisfaction, patient balking/reneging (leaving without being seen), and staff burnout from sustained over-utilization.
- **Cost of Over-Provisioning (Capacity Cost):** High payroll expenses, under-utilized consultation rooms, and idle service counters during off-peak transitions.

The goal is not to eliminate waiting entirely—which would require uneconomical over-staffing—but to find the **minimum staffing and counter allocation** that reliably satisfies clinical Service Level Agreements (SLAs) and patient satisfaction thresholds during peak demand windows.

---

## 2. Two-Stage Clinic Flow (Tandem Queue Architecture)

A patient's journey through an outpatient clinic is not a single queue, but a **tandem (multi-stage) queueing network** where the output of the first stage feeds directly into the second stage:

1. **Stage 1 — Registration & Service Counters (Front-Desk Queue):**
   - **Process:** A patient arrives at the clinic (`checkin_time`) and waits or is processed at a registration counter before being cleared for their medical department.
   - **Key Metric:** `registration_delay_mins`.
   - **Operational Drivers:** Arrival volume, check-in channel (`registration_type`: *Walk-in*, *Online*, *Phone*), and billing verification complexity (`payment_type`: *Cash*, *Insurance*, *Corporate*).
   - **Pooling Characteristic:** Service counters are typically **pooled resources**—any counter can register patients for any medical department, or counters can be segmented by channel (e.g., an express lane for pre-registered *Online*/*Phone* patients versus full registration for *Walk-in* or *Insurance*/*Corporate* patients).

2. **Stage 2 — Departmental Doctor Consultations (Clinical Queues):**
   - **Process:** Once registered, the patient enters the waiting queue for their specific medical specialty (`department`) and assigned or next-available physician (`doctor_name`), waits until entering the consultation room (`doctor_entry_time`), and undergoes consultation (`consultation_duration_mins`) until departure (`exit_time`).
   - **Key Metrics:** `doctor_wait_mins` (queueing delay in Stage 2) and `consultation_duration_mins` (service time in Stage 2).
   - **Operational Drivers:** Department-specific demand, consultation complexity, and the number of active doctors scheduled in that department during a given `Shift` (*Morning*, *Afternoon*, *Evening*).
   - **Pooling Characteristic:** Unlike registration counters, doctors are **specialized, unpooled resources**. A Cardiologist cannot absorb overflow from Orthopedics or Pediatrics; therefore, Stage 2 must be modeled as independent parallel queues per department.

3. **System-Wide Coupling & Bottleneck Shifting:**
   - **Total Waiting Time:**
     $$\text{Total Wait (`total\_wait\_mins`)} = \text{Registration Delay (`registration\_delay\_mins`)} + \text{Doctor Wait (`doctor\_wait\_mins`)}$$
   - **The Bottleneck Principle (`Bottleneck_Source`):** In a tandem queue, increasing capacity at Stage 1 (adding service counters) without addressing Stage 2 capacity will reduce front-desk delay (`Registration Delay`), but accelerate the rate at which patients flood departmental waiting rooms—merely shifting the bottleneck to `Doctor Delay`. Both stages must be balanced in tandem.

---

## 3. Foundational Queueing Theory Concepts

To size counters and doctor schedules rigorously, you must translate clinic operations into standard queueing theory variables.

### 3.1 Kendall's Notation ($A / S / c$)
Queueing systems are classified using the shorthand $A / S / c$ (often extended to $A / S / c / K / N / D$):
- **$A$ (Arrival Process):** Describes the probability distribution of times between consecutive patient arrivals.
  - $M$ (*Markovian / Poisson*): Arrivals occur randomly and independently at an average rate $\lambda$, meaning inter-arrival times follow an exponential distribution. Good baseline for unscheduled walk-ins.
  - $G$ (*General*): Arbitrary inter-arrival distribution, necessary when scheduled appointments mix with walk-ins or exhibit batch arrivals.
  - $M(t)$ (*Non-stationary Poisson*): Arrival rate $\lambda(t)$ varies systematically by time of day (`Shift`, `is_peak_hour`) and `day_of_week`.
- **$S$ (Service Time Distribution):** Describes the duration of registration processing or doctor consultation (`consultation_duration_mins`).
  - $M$: Exponentially distributed service times (high variability; analytical baseline).
  - $G$: General service time distribution characterized by its mean ($1/\mu$) and standard deviation ($\sigma_s$). Clinic consultations typically have a bounded minimum and right-skewed tail rather than a pure exponential distribution.
- **$c$ (Number of Parallel Servers):** The decision variable being optimized—either the number of open service counters ($c_{\text{reg}}$) in Stage 1 or the number of active doctors in department $d$ ($c_{\text{doc}, d}$) in Stage 2.
- **Queue Discipline ($D$):** Typically First-In-First-Out (FIFO), though clinics often use priority rules (e.g., pre-booked *Online*/*Phone* appointments prioritized over *Walk-in* arrivals, or urgent triage).

### 3.2 Core Mathematical Parameters
For any given time window (e.g., a peak hour within the Morning or Evening shift) and any given station (registration desk or specific medical department):

| Symbol | Concept | Definition & Formula | Healthcare Interpretation |
| :--- | :--- | :--- | :--- |
| $\lambda$ | **Arrival Rate** | Patients arriving per unit time (e.g., patients/hour) | Demand intensity entering registration or a specific department during peak hours |
| $T_s$ | **Mean Service Time** | Average duration to serve one patient | Mean handling time at a counter, or mean `consultation_duration_mins` with a doctor |
| $\mu$ | **Service Rate per Server** | $\mu = \frac{1}{T_s}$ (e.g., $\frac{60}{\text{mean minutes}}$ patients/hour) | Maximum theoretical throughput of **one** continuously busy doctor or counter |
| $c$ | **Server Count** | Positive integer ($c \in \{1, 2, 3, \dots\}$) | Number of open registration counters or active doctors on duty |
| $a$ | **Offered Load (Traffic Intensity)** | $a = \frac{\lambda}{\mu} = \lambda \cdot T_s$ (measured in *Erlangs*) | Minimum continuous capacity required just to match average incoming work |
| $\rho$ | **Server Utilization (Occupancy)** | $\rho = \frac{\lambda}{c \cdot \mu} = \frac{a}{c}$ | Fraction of peak-hour time each doctor or counter is actively occupied with patients |

### 3.3 The Stability Condition & Utilization Fallacy
A foundational law of queueing systems is the **steady-state stability condition**:
$$\rho = \frac{\lambda}{c \cdot \mu} < 1 \quad \Longleftrightarrow \quad c > \frac{\lambda}{\mu} = a$$

- **Why 100% Utilization Fails:** Whenever arrivals or consultation durations have randomness (variability > 0), operating at or near $\rho = 1.0$ (100% utilization) causes the queue length and waiting time to grow without bound.
- **The Nonlinear Elbow:** Average waiting time scales approximately with $\frac{\rho}{1 - \rho}$. Moving from $\rho = 0.70$ to $\rho = 0.85$ roughly doubles the wait factor; moving from $\rho = 0.85$ to $\rho = 0.95$ triples it again.
- **Practical Healthcare Target:** During peak hours, target utilization typically needs to remain below **75%–85%** for small departmental doctor pools ($c = 1 \text{ to } 4$) and **80%–90%** for larger pooled service counters to prevent severe delay cascades.

### 3.4 Little's Law
Little's Law holds for any stable queue regardless of arrival or service distributions:
$$L_q = \lambda \cdot W_q \quad \text{and} \quad L = \lambda \cdot W$$
- $W_q$: Average time a patient spends waiting in the queue (`registration_delay_mins` or `doctor_wait_mins`).
- $L_q$: Average number of patients waiting in the lobby/waiting room at any moment.
- $W = W_q + \frac{1}{\mu}$: Total turnaround time in that stage.
- $L$: Total number of patients present in that stage (waiting plus currently being served).
- **Operational Use:** Little's Law links time targets to physical space constraints. If a department receives $\lambda = 20$ patients/hour during peak hours and wants the waiting room crowd ($L_q$) not to exceed 10 seats, average wait time ($W_q$) must be kept at or below $10 / 20 = 0.5\text{ hours}$ (30 minutes).

### 3.5 Erlang-C ($M/M/c$) and Kingman's Approximation ($G/G/c$)
1. **The Erlang-C Model ($M/M/c$):**
   - Assumes Poisson arrivals and exponential service times across $c$ identical parallel servers.
   - Computes the exact probability $P(W_q > 0)$ that an arriving patient finds all $c$ doctors/counters busy and must wait, as well as the expected waiting time:
     $$\mathbb{E}[W_q]_{M/M/c} = \frac{P(W_q > 0)}{c \cdot \mu - \lambda}$$
   - Also provides the **tail probability** of waiting longer than an SLA threshold $t$:
     $$P(W_q > t) = P(W_q > 0) \cdot e^{-(c\mu - \lambda)t}$$
2. **Kingman's VUT Approximation ($G/G/c$):**
   - Real medical consultations and counter transactions rarely follow a pure exponential distribution (where the standard deviation equals the mean). Kingman's equation adjusts the $M/M/c$ waiting time for arbitrary variability:
     $$\mathbb{E}[W_q]_{G/G/c} \approx \left(\frac{C_a^2 + C_s^2}{2}\right) \cdot \mathbb{E}[W_q]_{M/M/c}$$
   - Here, $C_a = \frac{\sigma_a}{\text{mean inter-arrival time}}$ and $C_s = \frac{\sigma_s}{T_s}$ are the **Coefficients of Variation (CV)** of inter-arrival and service times.
   - **Key Insight (The VUT Principle):** Waiting time is the product of **V**ariability, **U**tilization, and **T**ime. You can reduce peak waiting times not only by adding doctors/counters (lowering **U**), but also by standardizing processes (lowering **V**, such as smoothing appointment arrivals or pre-validating insurance forms) or shortening average handling time (lowering **T**).

---

## 4. Peak-Hour Dynamics & Demand Characterization

Optimizing specifically for **peak hours** requires accounting for phenomena that simple daily averages conceal:

### 4.1 Non-Stationarity & The Peak-Load Lag Effect
- Clinic arrivals fluctuate sharply across the day (`Shift`: *Morning*, *Afternoon*, *Evening*) and within specific peak windows (`is_peak_hour = Yes`).
- **Averaging Trap:** Sizing staff based on a full-day average arrival rate will severely under-staff peak hours and over-staff quiet hours. Parameters ($\lambda_{\text{peak}}, \mu_{\text{peak}}$) must be estimated specifically within peak time buckets.
- **Transient Backlog & Lag:** Peak waiting time (`doctor_wait_mins`) often peaks *after* the peak arrival rate (`checkin_time`) begins to decline. If $\lambda(t)$ temporarily exceeds $c \cdot \mu$ during the start of a peak period, a backlog accumulates that takes additional time to drain even after arrival rates return to normal.

### 4.2 Pooling Efficiency vs. Fast-Track Segmentation (Service Counters)
- **Economies of Scale (Statistical Pooling):** A single pooled queue feeding $c$ counters always produces shorter average wait times than $c$ separate single-server queues with the same total arrival rate, because an idle counter can immediately help the next patient rather than staying idle while another line backs up.
- **When to Segment (Dedicated Fast Lanes):** Pooling is suboptimal only when **service time variance ($C_s^2$) is extreme across identifiable patient types**. For example, if *Walk-in* patients with *Corporate* or *Insurance* payment take 3–4 times longer at the counter than *Online* pre-registered *Cash* patients, mixing them allows one complex insurance check-in to block several quick check-ins. In that case, dedicating one counter as an "Express Check-In Lane" reduces overall mean wait time.

### 4.3 Departmental Granularity (Doctors)
- Because medical departments (*Orthopedics*, *Gynecology*, *Dermatology*, *General Medicine*, *Pediatrics*, *Cardiology*, *Neurology*) cannot share doctors, each department must be sized independently for its own peak arrival rate $\lambda_{d, \text{peak}}$ and its own consultation duration distribution $T_{s, d}$.
- Small departments ($c_d = 1 \text{ or } 2$ doctors) are far more sensitive to variability spikes than a large General Medicine pool, requiring either lower target utilization or stricter appointment smoothing during peak hours.

---

## 5. Optimization Frameworks for Sizing Doctors & Counters

When deciding the optimal integer number of servers $c^*$ during peak hours, four complementary optimization formulations are used:

### 5.1 SLA / Constraint-Based Optimization (Service-Level Sizing)
Find the **minimum number of servers $c^*$** that satisfies one or more operational constraints during peak hours:
1. **Expected Wait Target:**
   $$\min \, c \quad \text{subject to} \quad \mathbb{E}[W_q(c)] \le W_{\max}$$
   *(Example: Keep average `doctor_wait_mins` $\le 20$ minutes and average `registration_delay_mins` $\le 5$ minutes during peak hours.)*
2. **Tail / Percentile Wait Target (The 80/20 or 90/30 Rule):**
   $$\min \, c \quad \text{subject to} \quad P(W_q(c) \le \tau) \ge 1 - \alpha$$
   *(Example: Ensure at least 90% of peak-hour patients wait less than 30 minutes, keeping the `60+min` `Wait_Bucket` and `Delay Alert` flags below 5%.)*
3. **Patient Satisfaction Threshold:**
   Empirically model the relationship between `total_wait_mins` and `patient_satisfied` (*Yes*/*No*) to identify the critical wait-time tipping point $W_{\text{crit}}$ where satisfaction drops below the clinic's target, then size $c^*$ so peak waits remain below $W_{\text{crit}}$.

### 5.2 The Square-Root Staffing Rule (Halfin-Whitt Regime)
A foundational operations-research rule for sizing multi-server queues under high quality and efficiency (the Quality-and-Efficiency-Driven or QED regime):
$$c^* \approx a + \beta \sqrt{a} \quad \text{where } a = \frac{\lambda}{\mu}$$
- **$a$ (Base Capacity):** Covers the average workload.
- **$\beta \sqrt{a}$ (Safety Capacity):** Buffers against stochastic variability in arrivals and service durations. Here $\beta > 0$ is a service-grade constant tied to the desired probability of delay.
- **Takeaway:** Safety capacity grows with the **square root** of offered load, not linearly. If peak demand quadruples, required base capacity quadruples ($4a$), but required safety buffer only doubles ($2\beta\sqrt{a}$).

### 5.3 Economic Cost-Tradeoff Optimization
When financial weights can be assigned to staffing and patient delay, find $c^*$ that minimizes total expected hourly cost during peak periods:
$$\min_{c \in \mathbb{Z}^+} \; \text{TC}(c) = c \cdot C_{\text{server}} + \lambda_{\text{peak}} \cdot \mathbb{E}[W_q(c)] \cdot C_{\text{wait}}$$
- $C_{\text{server}}$: Hourly cost of operating one additional service counter or scheduling one additional doctor during peak hours.
- $C_{\text{wait}}$: Estimated cost per patient-hour of waiting (incorporating dissatisfaction penalty, lost goodwill, or overtime spillovers).
- Because $\mathbb{E}[W_q(c)]$ drops steeply when adding the first few servers above $a$ and then flattens out (diminishing marginal returns), $\text{TC}(c)$ is convex and has a well-defined global minimum.

### 5.4 Analytical Models vs. Discrete-Event Simulation (DES)
| Dimension | Analytical Queueing Models ($M/M/c$, $G/G/c$) | Discrete-Event Simulation (DES) |
| :--- | :--- | :--- |
| **Best Used For** | Rapid baseline sizing, sensitivity sweeps, and clear theoretical bounds per shift/department | Validating complex peak dynamics, transient queue build-up/drainage, and tandem Stage 1 $\rightarrow$ Stage 2 coupling |
| **Assumptions** | Assumes stationary arrival rate $\lambda$ within the analyzed window and steady-state equilibrium | Handles time-varying arrivals $\lambda(t)$, finite shift lengths, non-standard distributions, and priority rules |
| **Recommended Workflow** | Use **first** to narrow down candidate server counts $c^*$ for counters and departments | Use **second** to stress-test $c^*$ against actual historical arrival timestamps (`checkin_time`) |

---

## 6. Conceptual Roadmap Using Workspace Data (`data.csv`)

The dataset in this repository (`data.csv`) records patient-level visit histories across both stages of the clinic flow. Before any modeling or implementation, use the following conceptual mapping and staged roadmap:

### 6.1 Mapping Dataset Fields to Queueing Concepts
- **Temporal & Peak Stratification:**
  - `visit_date`, `day_of_week`, `checkin_time`, `Shift` (*Morning*, *Afternoon*, *Evening*), `is_peak_hour` (*Yes*/*No*) define the time buckets over which arrival rates $\lambda(t)$ and peak congestion must be stratified.
- **Stage 1 (Service Counter) Signals:**
  - `registration_type` (*Walk-in*, *Online*, *Phone*) and `payment_type` (*Cash*, *Insurance*, *Corporate*) explain structural differences in front-desk registration service times and delays.
  - `registration_delay_mins` measures the empirical Stage 1 time ($W_1$).
  - *Note on Stage 1 Timestamp Arithmetic:* Observe how `checkin_time`, `registration_delay_mins`, `doctor_wait_mins`, and `doctor_entry_time` relate (`doctor_entry_time - checkin_time = total_wait_mins = registration_delay_mins + doctor_wait_mins`). Since `registration_delay_mins` represents the total elapsed Stage 1 delay prior to joining the doctor queue, analyzing how it varies by arrival concurrency and registration/payment type is essential for sizing front-desk counters.
- **Stage 2 (Doctor Consultation) Signals:**
  - `department` and `doctor_name` identify the specialized server pools and historical active doctor counts per department.
  - `doctor_wait_mins` measures empirical Stage 2 waiting time ($W_{q, 2}$).
  - `consultation_duration_mins` (`exit_time - doctor_entry_time`) directly measures the individual service time $T_s$, enabling exact estimation of mean service rate $\mu_d = 60 / \overline{T}_{s, d}$ and service-time variability $C_{s, d}$ for each department $d$.
- **Outcome & Diagnostic Benchmarks:**
  - `total_wait_mins`, `Wait_Bucket` (*16-30 min*, *31-60 min*, *60+min*, etc.), `Wait_Flag` (*Normal* vs. *Delay Alert*), `Bottleneck_Source` (*Doctor Delay* vs. *Registration Delay*), and `patient_satisfied` (*Yes*/*No*) provide the empirical SLA targets and bottleneck labels.

### 6.2 Four-Phase Analysis Sequence
1. **Phase 1 — Bottleneck & Demand Diagnosis:**
   - Quantify the split in `Bottleneck_Source` and compare `registration_delay_mins` vs. `doctor_wait_mins` across peak (`is_peak_hour = Yes`) and off-peak hours.
   - Profile how `registration_delay_mins` scales across combinations of `registration_type` and `payment_type` (e.g., identifying if *Walk-in* + *Corporate*/*Insurance* creates front-desk bottlenecks).
   - Identify the wait-time threshold where `Wait_Flag` transitions from *Normal* to *Delay Alert* and where `patient_satisfied` degrades.
2. **Phase 2 — Parameter Estimation ($\lambda$, $\mu$, $C_s$, and Active Baseline $c$):**
   - For each `department` and `Shift` (and specifically during `is_peak_hour = Yes`), calculate the mean and standard deviation of `consultation_duration_mins` to derive $\mu_d$ and $C_{s, d}$.
   - Estimate peak arrival rate $\lambda_{d, \text{peak}}$ (carefully accounting for date coverage and peak-hour window definitions in `data.csv`) and inspect the number of distinct `doctor_name` servers active per department.
3. **Phase 3 — Analytical Capacity Sizing ($c^*$):**
   - Compute offered load $a_d = \lambda_{d, \text{peak}} / \mu_d$ and minimum stability capacity $c_{\min, d} = \lfloor a_d \rfloor + 1$.
   - Apply Erlang-C and Kingman's $G/G/c$ approximation (plus Square-Root Staffing) to determine the required doctors $c^*_{\text{doc}, d}$ per department and service counters $c^*_{\text{reg}}$ to eliminate `Delay Alert` conditions and meet target wait buckets.
4. **Phase 4 — Operational Levers Beyond Raw Headcount:**
   - **Counter Segmentation:** Evaluate whether separating *Walk-in* / *Insurance* / *Corporate* check-ins from pre-registered *Online* / *Phone* check-ins lowers Stage 1 wait variance.
   - **Shift Staggering:** Align additional peak doctors specifically to the peak arrival hours (`is_peak_hour = Yes`) rather than flat all-day shifts.
   - **Appointment Smoothing:** Shift discretionary demand from peak windows to adjacent off-peak hours to reduce peak arrival bursts ($C_a^2$).

---

## 7. Guidelines for Agents Working in This Repository

When assisting the user in subsequent steps of this project, adhere to these principles:
1. **Respect the Tandem Structure:** Never lump `registration_delay_mins` and `doctor_wait_mins` into a single undifferentiated queue model. Always model **Stage 1 (Service Counters)** as a pooled (or channel-segmented) front-desk queue and **Stage 2 (Doctors)** as department-specific parallel server queues.
2. **Check Stability First:** Before evaluating waiting times for any proposed staffing level $c$, always verify that server utilization $\rho = \frac{\lambda}{c \cdot \mu} < 1$ during peak hours.
3. **Account for Variability ($C_s$ and $C_a$):** Do not rely exclusively on deterministic averages ($\lambda$ vs. $c \cdot \mu$). Always incorporate service-time variance from `consultation_duration_mins` and arrival burstiness during peak windows.
4. **Distinguish Empirical Observation Density from True Arrival Rate:** When computing $\lambda$ from historical logs (`data.csv`), check how many calendar dates (`visit_date`) and peak hours are spanned so that arrival rates ($\text{patients per hour per clinic day}$) are properly normalized or parameterized for scenario scaling.
5. **Tie Recommendations to Measurable Outcomes:** Ground all capacity recommendations in concrete SLA metrics present in the domain: reducing `total_wait_mins`, eliminating `Delay Alert` occurrences (`Wait_Flag`), shifting visits out of the `60+min` `Wait_Bucket`, and improving `patient_satisfied` rates.
