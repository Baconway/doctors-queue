# Secondary Methodology Report — Discrete-Time Markov Chain (`dtmc_implementation.py`)

## 1. Model Adaptation & Discretization Verification
- **Reference Methodology:** Adapted from `other-implementation/` (*Finite-State Discrete-Time Markov Chain*) into a multi-server tandem clinic network over Morning (`09:00–11:00`) and Evening (`17:00–19:00`) peak surges.
- **Micro-Step Discretization ($\Delta t$):** Stage 1 uses $\Delta t = 3.0\text{ s}$ ($p = 0.046435$, $c^* q = 0.0616 < 1$); Stage 2 departments use $\Delta t = 5.0\text{ s}$, guaranteeing valid tridiagonal birth-death probabilities.
- **Dual Solver Cross-Check:** Linear Gaussian elimination on $(P^T - I)$ and exact detailed-balance product recurrences agree to `< 1e-14` across all stations.

## 2. Stage 1 (Registration Counters) DTMC Sizing & Dynamic Backup Policy
- **Lobby Capacity ($N_{\text{reg}}$):** `35` patients | **Clinic Peak Arrival Rate:** `55.722` patients/hr.

| Stage 1 Configuration | Servers | Utilization | Overload $\pi_N$ | $P(L_q > 5)$ | Mean $L_q$ | Mean $W_{q,1}$ | Total Reg Delay |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline Pooled** | `c = 5` | 90.2% | 0.34% | 39.3% | 5.96 | 6.44m | 11.32m |
| **Optimal Static Pooled** | **`c* = 6`** | **75.4%** | **0.0020%** | **7.1%** | **1.22** | **1.31m** | **6.18m** |
| **Dynamic Backup (`5 + 2` @ $L_q>5$)** | `eff = 5.24` | 90.5% | 0.000% | 11.8% | 1.86 | 2.00m | 6.87m |
| **Express Lane (*Online/Phone*)** | `c_exp = 3` | 61.5% | 0.0030% | 1.8% | 0.56 | 0.91m | **3.91m** |
| **Walk-in Full Lane** | `c_wlk = 3` | 88.2% | 1.3970% | 33.8% | 4.41 | 14.24m | 22.78m |

## 3. Stage 2 (Departmental Doctors) DTMC Sizing ($c^*_d$) & Dynamic On-Call Policy

| Department | Cap $N_d$ | Base $c$ | Base $P(L_q>5)$ | Base $\pi_N$ | Base $W_{q,2}$ | Optimal $c^*$ | Opt $P(L_q>5)$ | Opt $\pi_N$ | Opt $W_{q,2}$ | Opt Tandem Wait | Dynamic (`c+1` @ $L_q>5$) Wait |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Cardiology | 22 | 2 | 45.2% | 1.58% | 58.4m | **3** (+1) | **2.0%** | **0.001%** | **5.54m** | **11.72m** | 22.25m *(on 13.9%)* |
| Dermatology | 22 | 2 | 40.8% | 1.22% | 52.7m | **3** (+1) | **1.7%** | **0.001%** | **5.11m** | **11.29m** | 21.15m *(on 12.6%)* |
| ENT | 22 | 2 | 41.4% | 1.26% | 48.9m | **3** (+1) | **1.7%** | **0.001%** | **4.72m** | **10.90m** | 19.45m *(on 12.8%)* |
| General Medicine | 28 | 3 | 56.8% | 1.70% | 52.4m | **4** (+1) | **5.9%** | **0.004%** | **6.67m** | **12.85m** | 17.46m *(on 21.1%)* |
| Gynecology | 22 | 2 | 43.4% | 1.43% | 54.3m | **3** (+1) | **1.9%** | **0.001%** | **5.20m** | **11.38m** | 21.13m *(on 13.4%)* |
| Neurology | 22 | 2 | 46.9% | 1.73% | 58.4m | **3** (+1) | **2.1%** | **0.001%** | **5.50m** | **11.68m** | 21.87m *(on 14.4%)* |
| Orthopedics | 22 | 2 | 43.9% | 1.47% | 56.2m | **3** (+1) | **1.9%** | **0.001%** | **5.36m** | **11.54m** | 21.73m *(on 13.5%)* |
| Pediatrics | 22 | 2 | 38.5% | 1.06% | 51.7m | **3** (+1) | **1.6%** | **0.001%** | **5.08m** | **11.26m** | 21.31m *(on 11.9%)* |

- **Agreement & Tail Rigor:** Across all 8 specialties, DTMC optimal staffing requires **`25` peak doctors (`+8` over baseline `17`)** and **`6` registration counters**—pushing queue overflow risk $P(L_q > 5)$ well below the **20%** `other-implementation` trigger rule (down to `1.6%–5.9%`) and keeping total tandem waits at **`10.90–12.85 mins`** (`<= 39m` 100%-satisfaction zone).

## 4. Unique DTMC Advantages Demonstrated
1. **Supercritical Overload Stress Test (`125%` Peak Surge, $p > c_{\text{base}} q$):** In *General Medicine* under a 125% surge (`12.604` pat/hr, offered $\rho = 1.20 > 1.0$), steady-state $M/M/c$ and $G/G/c$ diverge to $\infty$, whereas the finite-state DTMC (`N=28`) remains exact—predicting **`16.64%` patient balking loss ($\pi_N$)** and a saturated queue of **`20.1` patients** until upgraded capacity (`c=5`) restores $\pi_N = 0.0050\%$.
2. **Exact Transient Peak-Load Lag ($\pi^{(t+1)} = \pi^{(t)} P$):** In *General Medicine*, baseline `c=3` builds up to **`8.32` queued patients** at the end of the 2-hour peak (`t=180m`) and still retains **`8.31` queued patients** 30 minutes into off-peak recovery (`t=210m`). Optimal `c*=4` caps end-of-peak queue at **`1.10` patients** and drains to **`1.08`** within 30 minutes.
3. **Dynamic Threshold Backup Staffing ($P_{\text{dyn}}$):** Activating `+1` on-call backup doctor only when $L_q > 5$ requires the backup physician just **`11.9%–21.1%`** of peak time while cutting expected waits by **>60%** relative to static baseline.
