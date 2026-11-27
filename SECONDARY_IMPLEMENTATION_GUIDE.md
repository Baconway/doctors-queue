# SECONDARY_IMPLEMENTATION_GUIDE.md — Peak-Hour Doctor & Service Counter Optimization via Discrete-Time Markov Chains (DTMC)

## 1. Purpose, Origin & Methodological Contrast

This guide adapts the reference methodology in `other-implementation/` (*"Mô hình hàng đợi vào giờ cao điểm bằng Chuỗi Markov thời gian rời rạc — Discrete-Time Markov Chain (DTMC)"*)—originally formulated for a peak-hour cashier/service counter—into a complete, two-stage capacity optimization framework for the outpatient clinic assignment and historical visit dataset (`data.csv`).

### 1.1 How DTMC Complements `AGENTS.md`
While `AGENTS.md` models peak-hour clinic congestion using **continuous-time analytical queueing approximations** ($M/M/c$ Erlang-C, Kingman's $G/G/c$ VUT equation, Halfin-Whitt square-root staffing) paired with continuous-time Discrete-Event Simulation (DES), this secondary framework discretizes peak operating windows into uniform micro-intervals $\Delta t$ and models each station as a **finite-state, discrete-time birth-death Markov chain**.

| Dimension | Primary Guide (`AGENTS.md`) | Secondary Guide (`SECONDARY_IMPLEMENTATION_GUIDE.md` / DTMC) |
| :--- | :--- | :--- |
| **Time Domain** | Continuous time $t \in \mathbb{R}_{\ge 0}$ | Discrete time steps $t \in \{0, 1, 2, \dots, K\}$ of width $\Delta t$ |
| **Buffer / Waiting Space** | Infinite waiting buffer ($S = \{0, 1, 2, \dots\}$) | Explicit finite physical capacity $S = \{0, 1, \dots, N\}$ (lobby or waiting-room seat cap) |
| **Overloaded Peak Regimes ($\lambda \ge c\mu$)** | Steady-state formulas diverge ($\rho \ge 1 \implies W_q \to \infty$); requires DES | Always admits a unique stationary distribution $\pi$ ($\pi P = \pi$), directly quantifying **balking/blocking loss ($\pi_N$)** even when $p > c \cdot q$ |
| **Transient Peak Lag** | Simulated via event-calendar DES | Computed **analytically and deterministically** step-by-step via $\pi^{(t+1)} = \pi^{(t)} P$ across Morning (`09:00–11:00`) and Evening (`17:00–19:00`) peak windows |
| **Dynamic Server Rules** | Static shift staffing $c^*$ & appointment smoothing | Explicit **state-distribution tail triggers** (e.g., open a backup counter or on-call doctor if $\sum_{i=c+K_{\text{trig}}+1}^{N} \pi_i > \alpha$) |

---

## 2. Adapting the Cashier DTMC to the Two-Stage Clinic Network

In `other-implementation/`, a single cashier serves arriving customers within a bounded queue space $N$. To solve the outpatient clinic staffing problem on `data.csv` without violating clinic physics, we extend the baseline DTMC in two structural ways:

1. **Multi-Server Parallel Generalization ($c \ge 1$):**
   - **Stage 1 (Registration & Service Counters):** $c_{\text{reg}}$ pooled parallel counters (or channel-segmented Express vs. Walk-in counters) share a front-desk lobby of maximum capacity $N_{\text{reg}}$.
   - **Stage 2 (Departmental Doctor Consultations):** Eight unpooled, specialized DTMC sub-models—one for each medical specialty in `data.csv` (*Cardiology*, *Dermatology*, *ENT*, *General Medicine*, *Gynecology*, *Neurology*, *Orthopedics*, *Pediatrics*)—each with $c_{\text{doc}, d}$ parallel doctors and departmental waiting-room capacity $N_d$.

2. **Tandem Stage 1 $\rightarrow$ Stage 2 Coupling:**
   - Every patient entering Stage 2 must first clear Stage 1 registration without balking at a full front-desk lobby.
   - If Stage 1 experiences arrival probability $p_{\text{reg}} = \Lambda_{\text{peak}} \Delta t$ and blocking probability $\pi_{N_{\text{reg}}}^{(1)}$, the **effective cleared throughput** feeding Stage 2 is:
     $$\Lambda_{\text{cleared}} = \frac{p_{\text{reg}}}{\Delta t}\left(1 - \pi_{N_{\text{reg}}}^{(1)}\right)$$
   - Department $d$ receives share $w_d = \lambda_{d, \text{peak}} / \Lambda_{\text{peak}}$ of cleared patients, yielding departmental per-step arrival probability:
     $$p_d = w_d \cdot p_{\text{reg}} \left(1 - \pi_{N_{\text{reg}}}^{(1)}\right)$$
   - Total patient waiting time across the tandem network is the sum of Stage 1 and Stage 2 delays:
     $$\text{Total Wait (\texttt{total\_wait\_mins})} = \text{Registration Delay (\texttt{registration\_delay\_mins})} + \text{Doctor Wait (\texttt{doctor\_wait\_mins})}$$

---

## 3. Core Peak-Hour DTMC Mathematical Formulation

### 3.1 Time Discretization & Fundamental Peak-Hour Assumptions
Consider a peak operating window of duration $T_{\text{peak}}$ (in `data.csv`, **Morning Peak** spans `09:00–11:00` and **Evening Peak** spans `17:00–19:00`, so $T_{\text{peak}} = 2\text{ hours} = 7{,}200\text{ seconds}$ per shift):

1. **Micro-Step Partitioning ($\Delta t$):**
   Divide the peak window into $K = T_{\text{peak}} / \Delta t$ equal time steps of length $\Delta t$ (e.g., $\Delta t = 5\text{ seconds}$ or $10\text{ seconds}$ for Stage 2 departments, and $\Delta t = 2\text{ seconds}$ or $5\text{ seconds}$ for high-volume pooled Stage 1 counters).
   - $\Delta t$ must be chosen sufficiently small that the probability of two or more arrivals or service completions within a single step is $O(\Delta t^2) \approx 0$, and strict single-step probability bounds hold:
     $$0 < p < 1 \quad \text{and} \quad 0 < c \cdot q < 1$$
2. **Bernoulli Arrival Stream ($p$):**
   Given peak arrival rate $\lambda$ (patients per hour) and $\Delta t$ expressed in hours ($\Delta t_{\text{hr}} = \Delta t_{\text{sec}} / 3600$):
   $$p = \lambda \cdot \Delta t_{\text{hr}}$$
   represents the probability that **1 new patient** arrives during a single step $\Delta t$ (with $1 - p$ probability of 0 arrivals).
3. **State-Dependent Multi-Server Completion Probability ($q_i$):**
   Given mean service duration $T_s$ (minutes), the per-server hourly service rate is $\mu = 60 / T_s$, so **1 busy server** completes service in step $\Delta t$ with probability:
   $$q = \mu \cdot \Delta t_{\text{hr}}$$
   When $i$ patients are present in a station staffed by $c$ parallel servers (counters or doctors), $\min(i, c)$ servers are simultaneously active, yielding the effective single-step completion probability:
   $$q_i = \min(i, c) \cdot q \quad \text{for } i \in \{0, 1, \dots, N\}$$
   *(Note: Setting $c = 1$ recovers the exact single-cashier equations $q_i = q$ for $i \ge 1$ from `other-implementation/`.)*
4. **Finite System Capacity ($N$) & Balking Boundary:**
   Each station has a maximum capacity $N \ge c$ (including up to $c$ patients currently in consultation/registration and up to $N - c$ patients seated in the queue). If an arrival occurs when $X_t = N$ and no service completes in that step, the system cannot exceed $N$ and the excess arrival balks (or triggers overflow handling).

---

### 3.2 State Space ($S$)
Let $X_t$ denote the total number of patients present at a station (Stage 1 lobby or Stage 2 department $d$) at discrete step $t \in \{0, 1, 2, \dots\}$:
$$S = \{0, 1, 2, \dots, N\}$$
- **$X_t = 0$:** Station completely empty; all $c$ counters/doctors are idle.
- **$X_t = i$ ($1 \le i \le c$):** $i$ patients are actively being served, $0$ patients are waiting in queue, and $c - i$ servers remain available.
- **$X_t = i$ ($c < i < N$):** All $c$ servers are busy, and $i - c$ patients are waiting in the queue.
- **$X_t = N$:** Station is at full physical capacity ($c$ in service + $N - c$ waiting); new arrivals risk balking/overflow.

---

### 3.3 State Transition Probabilities (Discrete Birth-Death Process)
At each step $\Delta t$, state $i$ can only transition to adjacent states $i + 1$, $i - 1$, or remain at $i$:

1. **From the Empty State ($i = 0$, where $q_0 = 0$):**
   - **Upward transition ($0 \to 1$):** One patient arrives:
     $$P_{0, 1} = p$$
   - **Self-transition ($0 \to 0$):** No patient arrives:
     $$P_{0, 0} = 1 - p$$

2. **From Intermediate States ($1 \le i \le N - 1$, with $q_i = \min(i, c) \cdot q$):**
   - **Net increase by 1 ($i \to i + 1$):** One new patient arrives **AND** no active server finishes:
     $$P_{i, i+1} = p(1 - q_i)$$
   - **Net decrease by 1 ($i \to i - 1$):** No new patient arrives **AND** an active server finishes 1 patient:
     $$P_{i, i-1} = (1 - p)q_i$$
   - **Unchanged count ($i \to i$):** Either (0 arrive and 0 finish) **OR** (1 arrives and 1 finishes in the same step):
     $$P_{i, i} = (1 - p)(1 - q_i) + p q_i$$

3. **From the Full-Capacity Boundary ($i = N$, with $q_N = c \cdot q$):**
   Because total occupancy cannot exceed $N$:
   - **Net decrease by 1 ($N \to N - 1$):** No new arrival enters and 1 patient finishes service:
     $$P_{N, N-1} = (1 - p)q_N$$
   - **Remains at capacity ($N \to N$):** All complementary outcomes:
     $$P_{N, N} = 1 - (1 - p)q_N$$

Every row of $P$ is non-negative (since $0 < p < 1$ and $0 < c \cdot q < 1$) and sums identically to $1$:
$$P_{i, i-1} + P_{i, i} + P_{i, i+1} = (1-p)q_i + (1-p)(1-q_i) + pq_i + p(1-q_i) = (1-p) + p = 1$$

---

### 3.4 Tridiagonal Transition Matrix ($P$)
Collecting $P_{i,j}$ over $i, j \in \{0, 1, \dots, N\}$ produces an $(N+1) \times (N+1)$ **tridiagonal stochastic matrix**:

$$P = \begin{pmatrix}
1 - p & p & 0 & 0 & \cdots & 0 \\
(1-p)q_1 & (1-p)(1-q_1) + pq_1 & p(1-q_1) & 0 & \cdots & 0 \\
0 & (1-p)q_2 & (1-p)(1-q_2) + pq_2 & p(1-q_2) & \cdots & 0 \\
\vdots & \vdots & \ddots & \ddots & \ddots & \vdots \\
0 & 0 & \cdots & (1-p)q_{N-1} & (1-p)(1-q_{N-1}) + pq_{N-1} & p(1-q_{N-1}) \\
0 & 0 & \cdots & 0 & (1-p)q_N & 1 - (1-p)q_N
\end{pmatrix}$$

---

## 4. Stationary ($\pi$) & Transient ($\pi^{(t)}$) Peak-Hour Performance Analysis

### 4.1 Stationary Equilibrium Vector $\pi$
Because $S = \{0, \dots, N\}$ is finite and $P$ is irreducible and aperiodic whenever $0 < p < 1$ and $0 < c \cdot q < 1$, the Markov chain possesses a **unique stationary distribution** $\pi = (\pi_0, \pi_1, \dots, \pi_N)$—**even when peak traffic exceeds server capacity ($p > c \cdot q$)**—satisfying:
$$\pi P = \pi \quad \text{and} \quad \sum_{i=0}^{N} \pi_i = 1$$

In addition to solving the linear system $\pi (P - I) = 0$ with $\sum_{i=0}^{N} \pi_i = 1$, the tridiagonal birth-death structure yields an exact closed-form product recurrence via detailed balance ($\pi_i P_{i, i+1} = \pi_{i+1} P_{i+1, i}$):
$$\pi_1 = \frac{p}{(1 - p)q_1} \pi_0, \qquad \pi_i = \pi_{i-1} \cdot \frac{p(1 - q_{i-1})}{(1 - p)q_i} \quad (i = 2, \dots, N)$$
with $\pi_0 = \left(1 + \sum_{i=1}^{N} \prod_{k=1}^{i} \frac{P_{k-1, k}}{P_{k, k-1}}\right)^{-1}$. Cross-checking the linear solver against the detailed-balance product form provides built-in numerical verification.

### 4.2 Transient Peak-Window Evolution $\pi^{(t)}$
A 2-hour clinic surge (`09:00–11:00` or `17:00–19:00`) may not start in peak equilibrium and may leave a residual queue after `11:00` or `19:00`. Given initial pre-peak distribution $\pi^{(0)}$ (e.g., off-peak steady state at `08:00–09:00` or empty clinic), the exact state distribution after $t$ steps is:
$$\pi^{(t+1)} = \pi^{(t)} P_{\text{peak}} \quad (t = 0, 1, \dots, K_{\text{peak}} - 1)$$
Followed during the post-peak recovery hour by:
$$\pi^{(t+1)} = \pi^{(t)} P_{\text{off-peak}} \quad (t = K_{\text{peak}}, \dots, K_{\text{peak}} + K_{\text{recovery}} - 1)$$
This captures **transient queue build-up and post-peak backlog drainage** without Monte Carlo noise.

### 4.3 Operational KPIs Derived from $\pi$

| Operational Metric | DTMC Formula (Multi-Server $c \ge 1$) | Single-Server ($c = 1$) Special Case | Clinic Capacity Interpretation |
| :--- | :--- | :--- | :--- |
| **Overload / Balking Probability** | $\pi_N$ | $\pi_N$ | Fraction of peak time the lobby/waiting room hits capacity $N$, causing patient turn-aways |
| **Any-Server Busy Rate** | $1 - \pi_0$ | $1 - \pi_0$ | Fraction of time at least one counter/doctor is occupied |
| **Per-Server Utilization ($\rho_{\text{eff}}$)** | $\frac{1}{c}\sum_{i=0}^{N} \min(i, c)\pi_i$ | $1 - \pi_0$ | Average fraction of peak shift each scheduled counter/doctor is actively serving patients |
| **All-Servers-Busy Probability** | $P_{\text{busy}} = \sum_{i=c}^{N} \pi_i$ | $1 - \pi_0$ | Probability all $c$ servers are occupied |
| **Mean Patients at Station ($L$)** | $L = \sum_{i=0}^{N} i \cdot \pi_i$ | $\sum_{i=0}^{N} i \cdot \pi_i$ | Total crowd present (in service + seated waiting) |
| **Mean Queue Length ($L_q$)** | $L_q = \sum_{i=c}^{N} (i - c)\pi_i = L - \overline{B}$ | $L - (1 - \pi_0)$ | Average number of patients waiting in chairs prior to service |
| **Effective Throughput ($\lambda_{\text{eff}}$)** | $\lambda_{\text{eff}} = \frac{p}{\Delta t_{\text{hr}}}(1 - \pi_N)$ | $\frac{p}{\Delta t_{\text{hr}}}(1 - \pi_N)$ | Actual patients/hour admitted without balking |
| **Mean Queueing Wait ($W_q$)** | $W_q = \frac{L_q}{\lambda_{\text{eff}}}$ *(or $\approx \frac{L_q}{p/\Delta t_{\text{hr}}}$ if $\pi_N \approx 0$)* | $\approx \frac{L - (1 - \pi_0)}{p / \Delta t_{\text{hr}}}$ | Average time spent waiting in queue before entering consultation or counter |
| **Queue Tail Overflow Risk** | $P(L_q > k) = \sum_{i=c+k+1}^{N} \pi_i$ | $\sum_{i=k+2}^{N} \pi_i$ | Probability waiting line exceeds $k$ patients (used to trigger backup servers) |

---

## 5. Sizing Optimization & Dynamic Backup Server Policies

### 5.1 Static Peak Staffing Optimization ($c^*$)
For Stage 1 ($c_{\text{reg}}$) and each Stage 2 specialty $d$ ($c_{\text{doc}, d}$), select the **minimum integer server count $c^*$** satisfying four peak-hour SLA constraints derived from `data.csv` and `other-implementation/`:
1. **Zero-Balking Capacity Constraint:** $\pi_N(c) \le 0.005$ ($< 0.5\%$ full-room blocking).
2. **Queue Tail Trigger Constraint (from `other-implementation/` Section 6):**
   $$P(L_q > K_{\text{thresh}}) = \sum_{i = c + K_{\text{thresh}} + 1}^{N} \pi_i(c) \le 0.20 \quad (\text{with } K_{\text{thresh}} = 5\text{ waiting patients})$$
3. **Patient Satisfaction & Delay-Alert Constraint (from `data.csv`):**
   Empirical inspection of `data.csv` shows two sharp thresholds:
   - `patient_satisfied == 'Yes'` holds for **100.0%** of patients when `total_wait_mins <= 39` minutes, plunging to **40.6%** at `>= 40` minutes.
   - `Wait_Flag == 'Delay Alert'` (`Wait_Bucket == '60+min'`) triggers strictly when `total_wait_mins > 60` minutes.
   Therefore, tandem expected waits must satisfy $W_{1}(c^*_{\text{reg}}) + W_{q, 2, d}(c^*_{\text{doc}, d}) \le 30\text{ minutes}$ (leaving a $\ge 9$-minute buffer below the 39-minute satisfaction cliff and eliminating $>60$-minute Delay Alerts).
4. **Sustainable Peak Occupancy:** Per-server utilization $\rho_{\text{eff}}(c^*) \le 0.85$ for pooled Stage 1 counters and $\rho_{\text{eff}}(c^*) \le 0.80$ for specialized Stage 2 doctors.

### 5.2 Dynamic Backup Server Activation Policy (State-Dependent DTMC)
Following Section 6 of `other-implementation/` (*"Cơ chế mở thêm quầy phụ"*), instead of running all $c^*$ servers continuously when demand fluctuates, a clinic can staff $c_{\text{base}}$ core servers and hold $c_{\text{backup}}$ reserve servers (cross-trained receptionists for Stage 1, or tele-triage / floating physicians for Stage 2) governed by a **state-threshold transition matrix $P_{\text{dyn}}$**:
- For $i \le c_{\text{base}} + K_{\text{trig}}$: active server cap is $c_{\text{base}}$, so $q_i = \min(i, c_{\text{base}}) \cdot q$.
- For $i > c_{\text{base}} + K_{\text{trig}}$: backup server(s) engage immediately, raising completion probability to $q_i = \min(i, c_{\text{base}} + c_{\text{backup}}) \cdot q$.

Because $P_{\text{dyn}}$ remains a valid tridiagonal DTMC on $S = \{0, \dots, N\}$, its exact stationary distribution $\pi_{\text{dyn}}$, backup duty fraction $\sum_{i > c_{\text{base}} + K_{\text{trig}}} \pi_{\text{dyn}, i}$, and expected wait $W_{q, \text{dyn}}$ can be solved analytically!

---

## 6. Four-Phase DTMC Implementation Sequence on `data.csv`

1. **Phase 1 — Empirical Threshold & Demand Calibration (`data.csv`):**
   - Extract Morning Peak (`09:00–11:00`) and Evening Peak (`17:00–19:00`) profiles, verify `Wait_Flag` (`> 60 min`) and `patient_satisfied` (`<= 39 min`) thresholds, and calibrate clinic-scale peak arrival rates $\lambda_{d, \text{peak}}$ and $\Lambda_{\text{peak}}$ from baseline active doctor counts $c_{\text{base}, d}$ and observed waits (resolving the audit-sample observation density vs. full clinic flow distinction).
2. **Phase 2 — Discretization ($\Delta t$) & Baseline DTMC Diagnosis:**
   - Select $\Delta t$ so $p < 1$ and $c_{\max} q < 1$; construct $(N+1) \times (N+1)$ tridiagonal matrices $P$ for Stage 1 counters (pooled and Express/Walk-in segmented) and all 8 Stage 2 departments under baseline $c_{\text{base}}$.
   - Quantify baseline peak overload ($\pi_N$), queue tail risk $P(L_q > 5)$, and tandem expected waits.
3. **Phase 3 — Multi-Server DTMC Sizing ($c^*$) & Dynamic Backup Triggers:**
   - Sweep $c \in \{1, 2, \dots, c_{\max}\}$ across Stage 1 and Stage 2 DTMCs to identify optimal static staffing $c^*$ and evaluate dynamic threshold backup policies ($P_{\text{dyn}}$) and overloaded stress scenarios ($p > c_{\text{base}} q$).
4. **Phase 4 — Transient Matrix Propagation & Discrete-Time Trajectory Simulation:**
   - Propagate $\pi^{(t+1)} = \pi^{(t)} P$ across pre-peak, 2-hour peak, and post-peak recovery windows, and run seeded discrete-time Markov chain sample-path simulations to visualize queue evolution and verify agreement with analytical DTMC and `AGENTS.md` solutions.
