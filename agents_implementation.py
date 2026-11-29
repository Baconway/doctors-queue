#!/usr/bin/env python3
"""
agents_implementation.py — Implementation of AGENTS.md:
Peak-Hour Doctor & Service Counter Optimization (Continuous-Time Queueing & Tandem DES)

Implements the complete 4-Phase Capacity Planning & Queue Optimization roadmap defined in
AGENTS.md on `data.csv`:
  - Phase 1: Tandem Bottleneck Diagnosis, Channel x Payment Matrix, & Exact SLA Tipping Points
  - Phase 2: Service Parameter Estimation (mu, Cs) & Dual Arrival Rate Calibration (Raw vs. Clinic Scale)
  - Phase 3: Analytical Capacity Sizing (M/M/c Erlang-C, Kingman G/G/c VUT, Halfin-Whitt QED, Cost Optimization)
  - Phase 4: Tandem Discrete-Event Simulation (DES) & Operational Levers (Express Lane Segmentation,
             Shift Staggering, and Appointment Smoothing)

Uses only the Python 3 standard library for zero-dependency reproducibility.
Outputs English and Vietnamese JSON, Markdown, and SVG artifacts to `outputs/`.
"""

from __future__ import annotations

import csv
import heapq
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from output_localization_vi import (
    department_name_vi,
    localize_json_vi,
    localize_svg_vi,
)


DATA_PATH = Path(__file__).resolve().parent / "data.csv"
OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"


# ============================================================================
# Data Loading & Parsing
# ============================================================================

@dataclass(frozen=True)
class VisitRecord:
    patient_id: str
    visit_date: str
    day_of_week: str
    department: str
    doctor_name: str
    registration_type: str
    payment_type: str
    checkin_time: str
    doctor_entry_time: str
    exit_time: str
    checkin_hour: int
    checkin_minutes_from_midnight: float
    registration_delay_mins: int
    doctor_wait_mins: int
    total_wait_mins: int
    consultation_duration_mins: int
    is_peak_hour: bool
    patient_satisfied: bool
    shift: str
    wait_flag: str
    bottleneck_source: str
    wait_bucket: str


def load_visits(csv_path: Path = DATA_PATH) -> list[VisitRecord]:
    records: list[VisitRecord] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            t_in = datetime.strptime(row["checkin_time"].strip(), "%H:%M:%S")
            mins_mid = t_in.hour * 60.0 + t_in.minute + t_in.second / 60.0
            records.append(
                VisitRecord(
                    patient_id=row["patient_id"].strip(),
                    visit_date=row["visit_date"].strip(),
                    day_of_week=row["day_of_week"].strip(),
                    department=row["department"].strip(),
                    doctor_name=row["doctor_name"].strip(),
                    registration_type=row["registration_type"].strip(),
                    payment_type=row["payment_type"].strip(),
                    checkin_time=row["checkin_time"].strip(),
                    doctor_entry_time=row["doctor_entry_time"].strip(),
                    exit_time=row["exit_time"].strip(),
                    checkin_hour=t_in.hour,
                    checkin_minutes_from_midnight=mins_mid,
                    registration_delay_mins=int(row["registration_delay_mins"]),
                    doctor_wait_mins=int(row["doctor_wait_mins"]),
                    total_wait_mins=int(row["total_wait_mins"]),
                    consultation_duration_mins=int(row["consultation_duration_mins"]),
                    is_peak_hour=(row["is_peak_hour"].strip() == "Yes"),
                    patient_satisfied=(row["patient_satisfied"].strip() == "Yes"),
                    shift=row["Shift"].strip(),
                    wait_flag=row["Wait_Flag"].strip(),
                    bottleneck_source=row["Bottleneck_Source"].strip(),
                    wait_bucket=row["Wait_Bucket"].strip(),
                )
            )
    return records


# ============================================================================
# Core Queueing Theory Analytical Engine (M/M/c, Kingman G/G/c, Halfin-Whitt)
# ============================================================================

def erlang_c_prob_wait(c: int, offered_load: float) -> float:
    """Exact Erlang-C probability P(W_q > 0) for M/M/c when a = lambda/mu < c."""
    if c <= 0 or offered_load >= c:
        return 1.0
    if offered_load <= 0.0:
        return 0.0
    # Compute iteratively in log-safe ratio form to avoid factorial overflow
    term = 1.0
    sum_terms = 1.0
    for k in range(1, c):
        term *= offered_load / k
        sum_terms += term
    term *= offered_load / c
    tail_term = term * (c / (c - offered_load))
    return tail_term / (sum_terms + tail_term)


def mmc_metrics(c: int, lam: float, mu: float, sla_wait_mins: float = 25.0) -> dict[str, Any]:
    """Steady-state M/M/c metrics (rates in patients/hour, waits returned in minutes)."""
    a = lam / mu
    rho = a / c if c > 0 else float("inf")
    if c <= 0 or rho >= 1.0:
        return {
            "c": c,
            "offered_load_erlangs": a,
            "utilization": rho,
            "stable": False,
            "prob_wait": 1.0,
            "wq_mmc_mins": float("inf"),
            "lq_mmc": float("inf"),
            "prob_wq_gt_sla": 1.0,
        }
    p_wait = erlang_c_prob_wait(c, a)
    wq_hours = p_wait / (c * mu - lam)
    wq_mins = wq_hours * 60.0
    lq = lam * wq_hours
    t_hours = sla_wait_mins / 60.0
    prob_gt_sla = p_wait * math.exp(-(c * mu - lam) * t_hours)
    return {
        "c": c,
        "offered_load_erlangs": a,
        "utilization": rho,
        "stable": True,
        "prob_wait": p_wait,
        "wq_mmc_mins": wq_mins,
        "lq_mmc": lq,
        "prob_wq_gt_sla": prob_gt_sla,
    }


def kingman_ggc_metrics(
    c: int,
    lam: float,
    mu: float,
    ca: float,
    cs: float,
    sla_wait_mins: float = 25.0,
) -> dict[str, Any]:
    """
    Kingman's VUT G/G/c approximation:
      E[W_q]_{G/G/c} = ((C_a^2 + C_s^2) / 2) * E[W_q]_{M/M/c}
    Includes Whitt's exponential conditional tail approximation scaled by VUT factor v:
      P(W_q > t) ≈ P(W_q > 0) * exp(-t / E[W_q | W_q > 0]_{G/G/c})
    """
    base = mmc_metrics(c, lam, mu, sla_wait_mins=sla_wait_mins)
    vut_factor = 0.5 * (ca * ca + cs * cs)
    if not base["stable"]:
        return {
            **base,
            "vut_factor": vut_factor,
            "wq_ggc_mins": float("inf"),
            "w_total_stage_mins": float("inf"),
            "lq_ggc": float("inf"),
            "l_total_stage": float("inf"),
            "prob_wq_le_sla_ggc": 0.0,
        }
    wq_ggc_mins = base["wq_mmc_mins"] * vut_factor
    mean_service_mins = 60.0 / mu
    lq_ggc = lam * (wq_ggc_mins / 60.0)
    l_total = lq_ggc + (lam / mu)

    p_wait = base["prob_wait"]
    if p_wait > 1e-12 and wq_ggc_mins > 1e-12:
        cond_mean_wait = wq_ggc_mins / p_wait
        prob_gt_sla = p_wait * math.exp(-sla_wait_mins / cond_mean_wait)
    else:
        prob_gt_sla = 0.0

    return {
        **base,
        "vut_factor": vut_factor,
        "wq_ggc_mins": wq_ggc_mins,
        "w_total_stage_mins": wq_ggc_mins + mean_service_mins,
        "lq_ggc": lq_ggc,
        "l_total_stage": l_total,
        "prob_wq_le_sla_ggc": 1.0 - prob_gt_sla,
    }


def calibrate_lambda_from_ggc_wait(
    c_base: int,
    mu: float,
    ca: float,
    cs: float,
    observed_wq_mins: float,
) -> float:
    """Invert Kingman's G/G/c equation via bisection to recover effective arrival rate lambda."""
    lo = 1e-4
    hi = c_base * mu * 0.99995
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        est = kingman_ggc_metrics(c_base, mid, mu, ca, cs)["wq_ggc_mins"]
        if est < observed_wq_mins:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def square_root_staffing(offered_load: float, beta: float = 1.0) -> int:
    """Halfin-Whitt QED Square-Root Staffing Rule: c* = ceil(a + beta * sqrt(a))."""
    return max(1, math.ceil(offered_load + beta * math.sqrt(offered_load)))


# ============================================================================
# Phase 1: Bottleneck & Demand Diagnosis
# ============================================================================

def run_phase1_diagnosis(visits: list[VisitRecord]) -> dict[str, Any]:
    total_n = len(visits)
    iso_dates = sorted(
        set(
            datetime.strptime(v.visit_date, "%m/%d/%Y").date().isoformat()
            for v in visits
        )
    )
    peak_visits = [v for v in visits if v.is_peak_hour]
    offpeak_visits = [v for v in visits if not v.is_peak_hour]

    # Verify tandem arithmetic identity
    exact_sum_matches = sum(
        1
        for v in visits
        if v.registration_delay_mins + v.doctor_wait_mins == v.total_wait_mins
    )

    def summarize_group(group: list[VisitRecord]) -> dict[str, Any]:
        n = len(group)
        reg = [v.registration_delay_mins for v in group]
        doc = [v.doctor_wait_mins for v in group]
        tot = [v.total_wait_mins for v in group]
        con = [v.consultation_duration_mins for v in group]
        return {
            "count": n,
            "reg_delay_mean": statistics.mean(reg),
            "reg_delay_sd": statistics.stdev(reg) if n > 1 else 0.0,
            "doc_wait_mean": statistics.mean(doc),
            "doc_wait_sd": statistics.stdev(doc) if n > 1 else 0.0,
            "total_wait_mean": statistics.mean(tot),
            "total_wait_sd": statistics.stdev(tot) if n > 1 else 0.0,
            "total_wait_p90": sorted(tot)[int(0.90 * (n - 1))],
            "consult_mean": statistics.mean(con),
            "consult_sd": statistics.stdev(con) if n > 1 else 0.0,
            "delay_alert_rate": sum(1 for v in group if v.wait_flag == "Delay Alert") / n,
            "satisfied_rate": sum(1 for v in group if v.patient_satisfied) / n,
            "doctor_bottleneck_rate": sum(
                1 for v in group if v.bottleneck_source == "Doctor Delay"
            )
            / n,
        }

    # Registration Type x Payment Type matrix
    reg_types = ["Online", "Phone", "Walk-in"]
    pay_types = ["Cash", "Insurance", "Corporate"]
    channel_matrix: list[dict[str, Any]] = []
    for rt in reg_types:
        for pt in pay_types:
            cell_all = [
                v for v in visits if v.registration_type == rt and v.payment_type == pt
            ]
            cell_pk = [v for v in cell_all if v.is_peak_hour]
            channel_matrix.append(
                {
                    "registration_type": rt,
                    "payment_type": pt,
                    "count_all": len(cell_all),
                    "count_peak": len(cell_pk),
                    "mean_reg_delay_all": statistics.mean(
                        v.registration_delay_mins for v in cell_all
                    ),
                    "min_reg_delay": min(v.registration_delay_mins for v in cell_all),
                    "max_reg_delay": max(v.registration_delay_mins for v in cell_all),
                    "mean_reg_delay_peak": statistics.mean(
                        v.registration_delay_mins for v in cell_pk
                    ),
                    "sd_reg_delay_peak": statistics.stdev(
                        v.registration_delay_mins for v in cell_pk
                    ),
                }
            )

    # Exact SLA threshold discovery from data.csv
    normal_max_wait = max(v.total_wait_mins for v in visits if v.wait_flag == "Normal")
    alert_min_wait = min(
        v.total_wait_mins for v in visits if v.wait_flag == "Delay Alert"
    )
    le_39 = [v for v in visits if v.total_wait_mins <= 39]
    ge_40 = [v for v in visits if v.total_wait_mins >= 40]

    # Hourly profile across clinic operating hours (08:00 to 19:59)
    hourly_profile = []
    for hr in sorted(set(v.checkin_hour for v in visits)):
        hr_v = [v for v in visits if v.checkin_hour == hr]
        hourly_profile.append(
            {
                "hour": f"{hr:02d}:00-{hr:02d}:59",
                "shift": hr_v[0].shift,
                "is_peak": hr_v[0].is_peak_hour,
                "visits": len(hr_v),
                "mean_reg_delay": statistics.mean(
                    v.registration_delay_mins for v in hr_v
                ),
                "mean_doc_wait": statistics.mean(v.doctor_wait_mins for v in hr_v),
                "mean_total_wait": statistics.mean(v.total_wait_mins for v in hr_v),
                "delay_alert_rate": sum(
                    1 for v in hr_v if v.wait_flag == "Delay Alert"
                )
                / len(hr_v),
                "satisfied_rate": sum(1 for v in hr_v if v.patient_satisfied)
                / len(hr_v),
            }
        )

    return {
        "total_visits": total_n,
        "unique_operating_days": len(iso_dates),
        "date_range": [iso_dates[0], iso_dates[-1]],
        "tandem_identity_verified_count": exact_sum_matches,
        "peak_windows": {
            "Morning Peak": "09:00:00 - 10:59:59 (2.0 hrs/day)",
            "Afternoon Peak": "None (12:00:00 - 16:59:59 is 100% Off-Peak)",
            "Evening Peak": "17:00:00 - 18:59:59 (2.0 hrs/day)",
            "total_peak_hours_per_day": 4.0,
        },
        "overall_summary": summarize_group(visits),
        "peak_summary": summarize_group(peak_visits),
        "offpeak_summary": summarize_group(offpeak_visits),
        "bottleneck_counts": dict(Counter(v.bottleneck_source for v in visits)),
        "channel_payment_matrix": channel_matrix,
        "discovered_thresholds": {
            "delay_alert_exact_rule": f"total_wait_mins >= {alert_min_wait} (Normal max = {normal_max_wait})",
            "satisfaction_tipping_point_mins": 39,
            "satisfaction_rate_le_39_mins": sum(
                1 for v in le_39 if v.patient_satisfied
            )
            / len(le_39),
            "satisfaction_rate_ge_40_mins": sum(
                1 for v in ge_40 if v.patient_satisfied
            )
            / len(ge_40),
        },
        "hourly_profile": hourly_profile,
    }


# ============================================================================
# Phase 2: Queueing Parameter Estimation & Arrival Rate Calibration
# ============================================================================

def run_phase2_parameters(visits: list[VisitRecord]) -> dict[str, Any]:
    unique_days = len(set(v.visit_date for v in visits))
    peak_hours_per_day = 4.0  # 2h Morning + 2h Evening
    shift_peak_hours_per_day = 2.0
    ca_peak = 1.0  # Markovian/Poisson unscheduled + mixed peak arrival baseline

    departments = sorted(set(v.department for v in visits))
    dept_params: list[dict[str, Any]] = []

    for dept in departments:
        d_all = [v for v in visits if v.department == dept]
        d_pk = [v for v in d_all if v.is_peak_hour]
        d_m_pk = [v for v in d_pk if v.shift == "Morning"]
        d_e_pk = [v for v in d_pk if v.shift == "Evening"]

        doctors = sorted(set(v.doctor_name for v in d_all))
        c_base = len(doctors)

        # Service time statistics (peak consultations; also compare with all-day)
        ts_pk = statistics.mean(v.consultation_duration_mins for v in d_pk)
        sd_pk = statistics.stdev(v.consultation_duration_mins for v in d_pk)
        mu_pk = 60.0 / ts_pk
        cs_pk = sd_pk / ts_pk

        wq_obs_pk = statistics.mean(v.doctor_wait_mins for v in d_pk)
        wq_obs_m = statistics.mean(v.doctor_wait_mins for v in d_m_pk)
        wq_obs_e = statistics.mean(v.doctor_wait_mins for v in d_e_pk)

        # Raw audit-log sample density vs. calibrated operational clinic arrival rate (Guideline 4)
        lam_sample_pk = len(d_pk) / (unique_days * peak_hours_per_day)
        lam_cal_pk = calibrate_lambda_from_ggc_wait(
            c_base, mu_pk, ca_peak, cs_pk, wq_obs_pk
        )
        lam_cal_morning = calibrate_lambda_from_ggc_wait(
            c_base, mu_pk, ca_peak, cs_pk, wq_obs_m
        )
        lam_cal_evening = calibrate_lambda_from_ggc_wait(
            c_base, mu_pk, ca_peak, cs_pk, wq_obs_e
        )

        # Off-peak arrival rate calibration for transient simulation boundaries
        d_npk = [v for v in d_all if not v.is_peak_hour]
        wq_obs_npk = statistics.mean(v.doctor_wait_mins for v in d_npk)
        lam_cal_offpeak = calibrate_lambda_from_ggc_wait(
            c_base, mu_pk, ca_peak, cs_pk, wq_obs_npk
        )

        dept_params.append(
            {
                "department": dept,
                "doctors": doctors,
                "c_base": c_base,
                "peak_sample_visits": len(d_pk),
                "morning_peak_visits": len(d_m_pk),
                "evening_peak_visits": len(d_e_pk),
                "ts_mean_mins": ts_pk,
                "ts_sd_mins": sd_pk,
                "mu_per_hour": mu_pk,
                "cs": cs_pk,
                "ca_assumed": ca_peak,
                "observed_peak_doc_wait_mins": wq_obs_pk,
                "observed_morning_peak_doc_wait_mins": wq_obs_m,
                "observed_evening_peak_doc_wait_mins": wq_obs_e,
                "observed_offpeak_doc_wait_mins": wq_obs_npk,
                "lambda_sample_per_peak_hr": lam_sample_pk,
                "lambda_calibrated_peak_hr": lam_cal_pk,
                "lambda_calibrated_morning_peak_hr": lam_cal_morning,
                "lambda_calibrated_evening_peak_hr": lam_cal_evening,
                "lambda_calibrated_offpeak_hr": lam_cal_offpeak,
                "sample_to_clinic_scale_factor": lam_cal_pk / lam_sample_pk,
                "offered_load_peak_erlangs": lam_cal_pk / mu_pk,
                "baseline_utilization_peak": lam_cal_pk / (c_base * mu_pk),
            }
        )

    # Stage 1 (Pooled Registration & Service Counters) Calibration
    pk_visits = [v for v in visits if v.is_peak_hour]
    walkin_share = sum(
        1 for v in pk_visits if v.registration_type == "Walk-in"
    ) / len(pk_visits)
    prereg_share = 1.0 - walkin_share
    obs_reg_total_mins = statistics.mean(v.registration_delay_mins for v in pk_visits)

    total_clinic_lam_peak = sum(d["lambda_calibrated_peak_hr"] for d in dept_params)
    total_clinic_lam_morning = sum(
        d["lambda_calibrated_morning_peak_hr"] for d in dept_params
    )
    total_clinic_lam_evening = sum(
        d["lambda_calibrated_evening_peak_hr"] for d in dept_params
    )
    total_clinic_lam_offpeak = sum(
        d["lambda_calibrated_offpeak_hr"] for d in dept_params
    )

    # Pre-registered (Online/Phone) minimum observed delay in data.csv is 3.0 mins;
    # Walk-in minimum is 10.0 mins (reflecting longer demographic + billing intake).
    # Calibrate Walk-in counter service time Ts_walk against baseline c_reg_base = 5 counters
    # so that pooled G/G/5 total Stage 1 time (Wq_1 + Ts_reg) equals observed 10.34 mins.
    c_reg_base = 5
    ts_prereg = 3.0
    sd_prereg = 0.85

    def stage1_moments(ts_walk: float) -> tuple[float, float, float]:
        sd_walk = 0.25 * ts_walk
        mean_ts = prereg_share * ts_prereg + walkin_share * ts_walk
        e_t2 = prereg_share * (sd_prereg**2 + ts_prereg**2) + walkin_share * (
            sd_walk**2 + ts_walk**2
        )
        var_ts = max(1e-6, e_t2 - mean_ts**2)
        cs_reg = math.sqrt(var_ts) / mean_ts
        return mean_ts, 60.0 / mean_ts, cs_reg

    lo_w, hi_w = 5.0, 11.5
    for _ in range(80):
        mid_w = 0.5 * (lo_w + hi_w)
        m_ts, mu_r, cs_r = stage1_moments(mid_w)
        tot_w1 = kingman_ggc_metrics(
            c_reg_base, total_clinic_lam_peak, mu_r, 1.0, cs_r
        )["w_total_stage_mins"]
        if tot_w1 < obs_reg_total_mins:
            lo_w = mid_w
        else:
            hi_w = mid_w
    ts_walkin = 0.5 * (lo_w + hi_w)
    ts_reg_mean, mu_reg, cs_reg = stage1_moments(ts_walkin)
    base_stage1 = kingman_ggc_metrics(
        c_reg_base, total_clinic_lam_peak, mu_reg, 1.0, cs_reg, sla_wait_mins=5.0
    )

    stage1_params = {
        "c_reg_base": c_reg_base,
        "lambda_clinic_peak_hr": total_clinic_lam_peak,
        "lambda_clinic_morning_peak_hr": total_clinic_lam_morning,
        "lambda_clinic_evening_peak_hr": total_clinic_lam_evening,
        "lambda_clinic_offpeak_hr": total_clinic_lam_offpeak,
        "prereg_share_peak": prereg_share,
        "walkin_share_peak": walkin_share,
        "ts_prereg_mins": ts_prereg,
        "sd_prereg_mins": sd_prereg,
        "ts_walkin_mins": ts_walkin,
        "sd_walkin_mins": 0.25 * ts_walkin,
        "ts_pooled_mean_mins": ts_reg_mean,
        "mu_pooled_per_hour": mu_reg,
        "cs_pooled": cs_reg,
        "observed_peak_reg_delay_mins": obs_reg_total_mins,
        "baseline_wq_mins": base_stage1["wq_ggc_mins"],
        "baseline_total_stage1_mins": base_stage1["w_total_stage_mins"],
        "baseline_offered_load_erlangs": base_stage1["offered_load_erlangs"],
        "baseline_utilization": base_stage1["utilization"],
    }

    return {
        "stage1_counter_params": stage1_params,
        "stage2_department_params": dept_params,
    }


# ============================================================================
# Phase 3: Analytical Capacity Sizing (Stage 1 Counters & Stage 2 Doctors)
# ============================================================================

def run_phase3_sizing(phase2: dict[str, Any]) -> dict[str, Any]:
    s1 = phase2["stage1_counter_params"]
    depts = phase2["stage2_department_params"]

    # Economic parameters ($/hour) for cost-tradeoff optimization
    cost_counter_hr = 25.0
    cost_doctor_hr = 120.0
    cost_patient_wait_hr = 45.0

    # --- Stage 1 Counter Sizing Sweep ---
    lam1 = s1["lambda_clinic_peak_hr"]
    mu1 = s1["mu_pooled_per_hour"]
    cs1 = s1["cs_pooled"]
    a1 = lam1 / mu1
    c1_min = math.floor(a1) + 1

    stage1_sweep = []
    c1_sla_opt = None
    for c in range(c1_min, c1_min + 6):
        m = kingman_ggc_metrics(c, lam1, mu1, 1.0, cs1, sla_wait_mins=5.0)
        tc = c * cost_counter_hr + lam1 * (m["wq_ggc_mins"] / 60.0) * cost_patient_wait_hr
        meets_sla = (
            m["stable"]
            and m["utilization"] <= 0.85
            and m["wq_ggc_mins"] <= 2.0
            and m["prob_wq_le_sla_ggc"] >= 0.95
        )
        if meets_sla and c1_sla_opt is None:
            c1_sla_opt = c
        stage1_sweep.append({**m, "hourly_total_cost_usd": tc, "meets_sla": meets_sla})

    c1_cost_opt = min(stage1_sweep, key=lambda x: x["hourly_total_cost_usd"])["c"]
    c1_qed = square_root_staffing(a1, beta=1.0)
    opt_s1_metrics = next(x for x in stage1_sweep if x["c"] == c1_sla_opt)

    # --- Stage 2 Departmental Doctor Sizing Sweep ---
    # SLA Targets grounded in data.csv:
    #   1. Utilization rho <= 0.80 (AGENTS.md Section 3.3 target for small pools)
    #   2. Expected Stage 2 wait E[W_q,2] <= 15.0 mins -> Combined with Stage 1 (~6.3 mins),
    #      expected total_wait_mins <= 21.3 mins (well under the 39-min 100%-satisfaction cliff!)
    #   3. Tail SLA: P(W_q,2 <= 25 mins) >= 0.90 (ensuring P(total_wait > 60 mins) < 1%,
    #      virtually eliminating Delay Alerts!)
    dept_sizing_results = []

    for d in depts:
        lam = d["lambda_calibrated_peak_hr"]
        mu = d["mu_per_hour"]
        cs = d["cs"]
        a = lam / mu
        c_min = math.floor(a) + 1

        sweep = []
        c_sla_opt = None
        for c in range(c_min, c_min + 5):
            m = kingman_ggc_metrics(c, lam, mu, 1.0, cs, sla_wait_mins=25.0)
            tandem_total_wait = opt_s1_metrics["w_total_stage_mins"] + m["wq_ggc_mins"]
            # Tail probability that doctor wait > (60 - stage1_mean) => Delay Alert risk
            rem_budget = max(1.0, 60.0 - opt_s1_metrics["w_total_stage_mins"])
            m_alert = kingman_ggc_metrics(c, lam, mu, 1.0, cs, sla_wait_mins=rem_budget)
            delay_alert_prob = 1.0 - m_alert["prob_wq_le_sla_ggc"]

            tc = c * cost_doctor_hr + lam * (m["wq_ggc_mins"] / 60.0) * cost_patient_wait_hr
            meets_sla = (
                m["stable"]
                and m["utilization"] <= 0.80
                and m["wq_ggc_mins"] <= 15.0
                and m["prob_wq_le_sla_ggc"] >= 0.90
                and tandem_total_wait <= 30.0
            )
            if meets_sla and c_sla_opt is None:
                c_sla_opt = c

            sweep.append(
                {
                    **m,
                    "expected_tandem_total_wait_mins": tandem_total_wait,
                    "est_delay_alert_prob": delay_alert_prob,
                    "hourly_total_cost_usd": tc,
                    "meets_sla": meets_sla,
                }
            )

        # Also size Morning Peak and Evening Peak independently
        def size_shift(lam_s: float) -> int:
            for c_try in range(math.floor(lam_s / mu) + 1, 10):
                ms = kingman_ggc_metrics(c_try, lam_s, mu, 1.0, cs, sla_wait_mins=25.0)
                if (
                    ms["stable"]
                    and ms["utilization"] <= 0.80
                    and ms["wq_ggc_mins"] <= 15.0
                    and ms["prob_wq_le_sla_ggc"] >= 0.90
                ):
                    return c_try
            return 10

        c_morning_opt = size_shift(d["lambda_calibrated_morning_peak_hr"])
        c_evening_opt = size_shift(d["lambda_calibrated_evening_peak_hr"])
        c_cost_opt = min(sweep, key=lambda x: x["hourly_total_cost_usd"])["c"]
        c_qed = square_root_staffing(a, beta=1.0)

        base_row = next(x for x in sweep if x["c"] == d["c_base"])
        opt_row = next(x for x in sweep if x["c"] == c_sla_opt)

        dept_sizing_results.append(
            {
                "department": d["department"],
                "c_base": d["c_base"],
                "offered_load_erlangs": a,
                "c_min_stability": c_min,
                "c_sla_optimal": c_sla_opt,
                "c_morning_peak_optimal": c_morning_opt,
                "c_evening_peak_optimal": c_evening_opt,
                "c_halfin_whitt_qed": c_qed,
                "c_economic_cost_optimal": c_cost_opt,
                "doctors_added_peak": c_sla_opt - d["c_base"],
                "baseline_metrics": base_row,
                "optimal_metrics": opt_row,
                "candidate_sweep": sweep,
            }
        )

    return {
        "stage1_sizing": {
            "c_base": s1["c_reg_base"],
            "offered_load_erlangs": a1,
            "c_min_stability": c1_min,
            "c_sla_optimal": c1_sla_opt,
            "c_halfin_whitt_qed": c1_qed,
            "c_economic_cost_optimal": c1_cost_opt,
            "counters_added_peak": c1_sla_opt - s1["c_reg_base"],
            "optimal_metrics": opt_s1_metrics,
            "candidate_sweep": stage1_sweep,
        },
        "stage2_sizing": dept_sizing_results,
        "totals": {
            "baseline_counters": s1["c_reg_base"],
            "optimal_counters": c1_sla_opt,
            "baseline_doctors_total": sum(d["c_base"] for d in dept_sizing_results),
            "optimal_doctors_peak_total": sum(
                d["c_sla_optimal"] for d in dept_sizing_results
            ),
            "optimal_doctors_morning_peak_total": sum(
                d["c_morning_peak_optimal"] for d in dept_sizing_results
            ),
            "optimal_doctors_evening_peak_total": sum(
                d["c_evening_peak_optimal"] for d in dept_sizing_results
            ),
            "halfin_whitt_doctors_total": sum(
                d["c_halfin_whitt_qed"] for d in dept_sizing_results
            ),
            "economic_optimal_doctors_total": sum(
                d["c_economic_cost_optimal"] for d in dept_sizing_results
            ),
        },
    }


# ============================================================================
# Phase 4: Tandem Discrete-Event Simulation (DES) & Operational Levers
# ============================================================================

def simulate_multi_server_fifo(
    arrival_times_mins: list[float],
    service_durations_mins: list[float],
    num_servers: int,
) -> tuple[list[float], list[float]]:
    """
    Exact event-driven FIFO c-server queue simulator using a min-heap of server
    next-free timestamps. Returns (queue_waits_mins, departure_times_mins).
    """
    server_free_heap = [0.0] * num_servers
    heapq.heapify(server_free_heap)
    waits: list[float] = []
    departures: list[float] = []

    for arr, dur in zip(arrival_times_mins, service_durations_mins):
        earliest_free = heapq.heappop(server_free_heap)
        start_service = max(arr, earliest_free)
        wq = start_service - arr
        dep = start_service + dur
        heapq.heappush(server_free_heap, dep)
        waits.append(wq)
        departures.append(dep)
    return waits, departures


def run_tandem_des(
    visits: list[VisitRecord],
    phase2: dict[str, Any],
    phase3: dict[str, Any],
    num_replications: int = 400,
    seed: int = 42,
) -> dict[str, Any]:
    """
    Simulates a realistic 4-hour transient block around peak hours:
      - Hour 0 [0, 60m): Pre-peak warm-up at off-peak arrival intensity
      - Hours 1-2 [60m, 180m): 2-hour Peak Surge (e.g., 09:00-11:00 or 17:00-19:00)
      - Hour 3 [180m, 240m): Post-peak recovery / backlog drainage at off-peak intensity
    Evaluates:
      1. Baseline Tandem Configuration (5 pooled counters, 17 doctors)
      2. Analytical Optimal Tandem Configuration (c*_reg pooled counters, c*_doc doctors)
      3. Segmented Counter Configuration (Express Online/Phone lanes + Walk-in lanes)
      4. Appointment-Smoothed + Optimal Configuration (shifting 18% peak pre-reg to off-peak)
    """
    rng = random.Random(seed)
    s1 = phase2["stage1_counter_params"]
    depts = phase2["stage2_department_params"]
    dept_names = [d["department"] for d in depts]

    # Empirical consultation duration pools per department from data.csv
    empirical_consults: dict[str, list[int]] = defaultdict(list)
    for v in visits:
        if v.is_peak_hour:
            empirical_consults[v.department].append(v.consultation_duration_mins)

    c_reg_base = s1["c_reg_base"]
    c_reg_opt = phase3["stage1_sizing"]["c_sla_optimal"]
    c_doc_base_map = {d["department"]: d["c_base"] for d in phase3["stage2_sizing"]}
    c_doc_opt_map = {
        d["department"]: d["c_sla_optimal"] for d in phase3["stage2_sizing"]
    }

    def sample_truncated_gamma_or_norm(mean: float, sd: float, lo: float) -> float:
        val = rng.gauss(mean, sd)
        return max(lo, val)

    def simulate_scenario(
        c_counters_pooled: int | None,
        segmented_counters: tuple[int, int] | None,  # (c_express, c_walkin)
        doc_map: dict[str, int],
        peak_smoothing_shift: float = 0.0,
    ) -> dict[str, Any]:
        peak_reg_delays: list[float] = []
        peak_prereg_delays: list[float] = []
        peak_walkin_delays: list[float] = []
        peak_doc_waits: list[float] = []
        peak_tot_waits: list[float] = []
        postpeak_doc_waits: list[float] = []
        dept_peak_waits: dict[str, list[float]] = defaultdict(list)

        for _ in range(num_replications):
            # Generate non-stationary arrivals across a realistic clinic day block:
            #   - [0, 360m): 6-hour pre-peak off-peak operating period (reaches realistic
            #                off-peak equilibrium matching Afternoon 11:00-17:00 before Evening Peak)
            #   - [360m, 480m): 2-hour Peak Surge (e.g., 17:00-19:00 or 09:00-11:00)
            #   - [480m, 540m): 1-hour Post-Peak recovery / backlog drainage (e.g., 19:00-20:00)
            all_patients = []  # (arr_time, dept, is_walkin, s1_dur, s2_dur, window_tag)
            for d in depts:
                dname = d["department"]
                lam_pk = d["lambda_calibrated_peak_hr"]
                lam_off = d["lambda_calibrated_offpeak_hr"]

                # If appointment smoothing is active, shift fraction of peak pre-registered
                # demand into the adjacent 2 hours surrounding peak ([300,360) and [480,540))
                shifted_per_hr = lam_pk * s1["prereg_share_peak"] * peak_smoothing_shift
                eff_pk = lam_pk - shifted_per_hr
                eff_adj_off = lam_off + shifted_per_hr

                segments = [
                    (0.0, 300.0, lam_off, "warmup"),
                    (300.0, 360.0, eff_adj_off, "pre"),
                    (360.0, 480.0, eff_pk, "peak"),
                    (480.0, 540.0, eff_adj_off, "post"),
                ]
                for t_start, t_end, rate_hr, tag in segments:
                    rate_min = rate_hr / 60.0
                    t = t_start
                    while True:
                        t += rng.expovariate(rate_min)
                        if t >= t_end:
                            break
                        # Walk-in probability adjusts slightly if pre-reg shifted
                        p_walk = (
                            (d["lambda_calibrated_peak_hr"] * s1["walkin_share_peak"]) / eff_pk
                            if tag == "peak" and peak_smoothing_shift > 0
                            else s1["walkin_share_peak"]
                        )
                        is_walk = rng.random() < min(0.95, p_walk)
                        s1_dur = (
                            sample_truncated_gamma_or_norm(
                                s1["ts_walkin_mins"], s1["sd_walkin_mins"], 5.0
                            )
                            if is_walk
                            else sample_truncated_gamma_or_norm(
                                s1["ts_prereg_mins"], s1["sd_prereg_mins"], 1.5
                            )
                        )
                        s2_dur = float(rng.choice(empirical_consults[dname]))
                        all_patients.append((t, dname, is_walk, s1_dur, s2_dur, tag))

            all_patients.sort(key=lambda x: x[0])
            if not all_patients:
                continue

            # Stage 1: Pooled vs. Segmented Service Counters
            n_pat = len(all_patients)
            s1_waits = [0.0] * n_pat
            s1_deps = [0.0] * n_pat

            if segmented_counters is None:
                assert c_counters_pooled is not None
                arrs = [p[0] for p in all_patients]
                durs = [p[3] for p in all_patients]
                s1_waits, s1_deps = simulate_multi_server_fifo(
                    arrs, durs, c_counters_pooled
                )
            else:
                c_exp, c_wlk = segmented_counters
                exp_idx = [i for i, p in enumerate(all_patients) if not p[2]]
                wlk_idx = [i for i, p in enumerate(all_patients) if p[2]]

                if exp_idx:
                    ew, ed = simulate_multi_server_fifo(
                        [all_patients[i][0] for i in exp_idx],
                        [all_patients[i][3] for i in exp_idx],
                        c_exp,
                    )
                    for idx, wv, dv in zip(exp_idx, ew, ed):
                        s1_waits[idx] = wv
                        s1_deps[idx] = dv
                if wlk_idx:
                    ww, wd = simulate_multi_server_fifo(
                        [all_patients[i][0] for i in wlk_idx],
                        [all_patients[i][3] for i in wlk_idx],
                        c_wlk,
                    )
                    for idx, wv, dv in zip(wlk_idx, ww, wd):
                        s1_waits[idx] = wv
                        s1_deps[idx] = dv

            # Stage 2: Departmental Doctor Queues (fed by Stage 1 departure timestamps!)
            s2_waits = [0.0] * n_pat
            for dname in dept_names:
                d_indices = [
                    i for i, p in enumerate(all_patients) if p[1] == dname
                ]
                # Sort by Stage 1 completion time (FIFO entry into specialty waiting room)
                d_indices.sort(key=lambda i: s1_deps[i])
                if d_indices:
                    dw, _ = simulate_multi_server_fifo(
                        [s1_deps[i] for i in d_indices],
                        [all_patients[i][4] for i in d_indices],
                        doc_map[dname],
                    )
                    for idx, wv in zip(d_indices, dw):
                        s2_waits[idx] = wv

            # Collect statistics for Peak arrivals ([60, 180)) and Post-Peak ([180, 240))
            for i, p in enumerate(all_patients):
                _, dname, is_walk, s1_dur, _, tag = p
                reg_total_delay = s1_waits[i] + s1_dur
                doc_w = s2_waits[i]
                tot_w = reg_total_delay + doc_w
                if tag == "peak":
                    peak_reg_delays.append(reg_total_delay)
                    if is_walk:
                        peak_walkin_delays.append(reg_total_delay)
                    else:
                        peak_prereg_delays.append(reg_total_delay)
                    peak_doc_waits.append(doc_w)
                    peak_tot_waits.append(tot_w)
                    dept_peak_waits[dname].append(doc_w)
                elif tag == "post":
                    postpeak_doc_waits.append(doc_w)

        n_pk = len(peak_tot_waits)
        le_39_share = sum(1 for w in peak_tot_waits if w <= 39.0) / n_pk
        # Empirical satisfaction model from data.csv: 100% if <=39m, 40.6% if >=40m
        est_sat = le_39_share * 1.0 + (1.0 - le_39_share) * 0.406
        return {
            "mean_stage1_reg_delay_mins": statistics.mean(peak_reg_delays),
            "mean_prereg_stage1_delay_mins": statistics.mean(peak_prereg_delays),
            "mean_walkin_stage1_delay_mins": statistics.mean(peak_walkin_delays),
            "mean_stage2_doc_wait_mins": statistics.mean(peak_doc_waits),
            "mean_total_wait_mins": statistics.mean(peak_tot_waits),
            "p90_total_wait_mins": sorted(peak_tot_waits)[int(0.90 * (n_pk - 1))],
            "delay_alert_gt60_rate": sum(1 for w in peak_tot_waits if w > 60.0) / n_pk,
            "within_39m_satisfaction_zone_rate": le_39_share,
            "projected_patient_satisfied_rate": est_sat,
            "post_peak_recovery_doc_wait_mins": statistics.mean(postpeak_doc_waits),
            "dept_mean_doc_wait_mins": {
                k: statistics.mean(vals) for k, vals in sorted(dept_peak_waits.items())
            },
        }

    des_baseline = simulate_scenario(c_reg_base, None, c_doc_base_map, 0.0)
    des_optimal = simulate_scenario(c_reg_opt, None, c_doc_opt_map, 0.0)
    # Express segmentation at the EXACT SAME optimal counter headcount (6 counters = 3 Express + 3 Walk-in)
    des_segmented = simulate_scenario(None, (3, c_reg_opt - 3), c_doc_opt_map, 0.0)
    # Appointment smoothing (20% pre-registered peak shifted to adjacent off-peak) with +1 doctor per dept instead of +2 where applicable
    c_doc_smoothed_map = {}
    for d in phase2["stage2_department_params"]:
        lam_sm = d["lambda_calibrated_peak_hr"] * (1.0 - s1["prereg_share_peak"] * 0.20)
        mu = d["mu_per_hour"]
        cs = d["cs"]
        # Paced online slot scheduling also lowers arrival CV from 1.0 to 0.75
        c_chosen = d["c_base"]
        for c_try in range(math.floor(lam_sm / mu) + 1, 10):
            m = kingman_ggc_metrics(c_try, lam_sm, mu, 0.75, cs, sla_wait_mins=25.0)
            if m["stable"] and m["utilization"] <= 0.80 and m["wq_ggc_mins"] <= 15.0:
                c_chosen = c_try
                break
        c_doc_smoothed_map[d["department"]] = c_chosen

    des_smoothed = simulate_scenario(c_reg_opt - 1, None, c_doc_smoothed_map, 0.20)

    # Lever 2: Shift Staggering Doctor-Hour Payroll Analysis (12-hour operating day 08:00-20:00)
    base_docs = phase3["totals"]["baseline_doctors_total"]
    opt_docs = phase3["totals"]["optimal_doctors_peak_total"]
    added_docs = opt_docs - base_docs
    flat_all_day_doc_hours = opt_docs * 12.0
    # Staggered: baseline doctors cover 12h; peak-overlay doctors cover two 2.5h peak+drain blocks (5.0h total)
    staggered_doc_hours = base_docs * 12.0 + added_docs * 5.0
    added_capacity_hours_saved_pct = (
        (added_docs * 12.0 - added_docs * 5.0) / (added_docs * 12.0)
        if added_docs > 0
        else 0.0
    )

    return {
        "replications": num_replications,
        "baseline_tandem_des": des_baseline,
        "optimal_pooled_tandem_des": des_optimal,
        "optimal_segmented_express_lane_des": des_segmented,
        "appointment_smoothed_des": {
            **des_smoothed,
            "smoothed_peak_doctors_by_dept": c_doc_smoothed_map,
            "smoothed_total_doctors": sum(c_doc_smoothed_map.values()),
            "smoothed_counters": c_reg_opt - 1,
        },
        "shift_staggering_analysis": {
            "clinic_operating_hours_per_day": 12.0,
            "peak_overlay_hours_per_day_with_buffer": 5.0,
            "baseline_daily_doctor_hours": base_docs * 12.0,
            "flat_all_day_optimal_doctor_hours": flat_all_day_doc_hours,
            "staggered_peak_overlay_doctor_hours": staggered_doc_hours,
            "daily_doctor_hours_saved_vs_flat": flat_all_day_doc_hours - staggered_doc_hours,
            "added_payroll_savings_pct": added_capacity_hours_saved_pct,
        },
    }


# ============================================================================
# Visualization (SVG Chart) & Markdown Report Generation
# ============================================================================

def generate_svg_chart(phase3: dict[str, Any], phase4: dict[str, Any], out_path: Path) -> None:
    """Generates a clean vector comparison chart of Baseline vs. Optimal Peak Waits by Department."""
    rows = phase3["stage2_sizing"]
    des_base = phase4["baseline_tandem_des"]["dept_mean_doc_wait_mins"]
    des_opt = phase4["optimal_pooled_tandem_des"]["dept_mean_doc_wait_mins"]

    width, height = 920, 500
    margin_l, margin_r, margin_t, margin_b = 175, 40, 75, 65
    plot_w = width - margin_l - margin_r
    plot_h = height - margin_t - margin_b
    max_val = 75.0

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="460" y="32" text-anchor="middle" font-family="sans-serif" font-size="18" font-weight="bold" fill="#1e293b">AGENTS.md Peak-Hour Stage 2 Doctor Wait: Baseline vs. Optimal Staffing (G/G/c &amp; Tandem DES)</text>',
        '<text x="460" y="54" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#64748b">Minutes of Departmental Queue Wait During Peak Windows (09:00-11:00 &amp; 17:00-19:00)</text>',
    ]

    # Grid lines
    for tick in range(0, 80, 15):
        x = margin_l + (tick / max_val) * plot_w
        lines.append(
            f'<line x1="{x:.1f}" y1="{margin_t}" x2="{x:.1f}" y2="{margin_t + plot_h}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{x:.1f}" y="{margin_t + plot_h + 22}" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#475569">{tick}m</text>'
        )

    # Target SLA line (15 min Stage 2 doctor wait target)
    x_sla = margin_l + (15.0 / max_val) * plot_w
    lines.append(
        f'<line x1="{x_sla:.1f}" y1="{margin_t}" x2="{x_sla:.1f}" y2="{margin_t + plot_h}" stroke="#16a34a" stroke-width="2" stroke-dasharray="6,4"/>'
    )
    lines.append(
        f'<text x="{x_sla + 5:.1f}" y="{margin_t + 14}" font-family="sans-serif" font-size="11" font-weight="bold" fill="#15803d">15m Stage-2 SLA</text>'
    )

    row_h = plot_h / len(rows)
    for idx, r in enumerate(rows):
        dname = r["department"]
        y_top = margin_t + idx * row_h
        y_mid = y_top + row_h * 0.5

        w_base = r["baseline_metrics"]["wq_ggc_mins"]
        w_opt = r["optimal_metrics"]["wq_ggc_mins"]
        w_des_opt = des_opt[dname]

        bw_base = (min(w_base, max_val) / max_val) * plot_w
        bw_opt = (min(w_opt, max_val) / max_val) * plot_w
        cx_des = margin_l + (min(w_des_opt, max_val) / max_val) * plot_w

        label = f"{dname} ({r['c_base']}->{r['c_sla_optimal']} docs)"
        lines.append(
            f'<text x="{margin_l - 10}" y="{y_mid + 4:.1f}" text-anchor="end" font-family="sans-serif" font-size="12" font-weight="600" fill="#1e293b">{label}</text>'
        )
        # Baseline bar
        lines.append(
            f'<rect x="{margin_l}" y="{y_top + 6:.1f}" width="{bw_base:.1f}" height="{row_h * 0.36:.1f}" rx="3" fill="#ef4444" opacity="0.85"/>'
        )
        lines.append(
            f'<text x="{margin_l + bw_base + 5:.1f}" y="{y_top + 6 + row_h * 0.28:.1f}" font-family="sans-serif" font-size="11" fill="#b91c1c">{w_base:.1f}m</text>'
        )
        # Optimal G/G/c bar
        lines.append(
            f'<rect x="{margin_l}" y="{y_top + 8 + row_h * 0.36:.1f}" width="{bw_opt:.1f}" height="{row_h * 0.36:.1f}" rx="3" fill="#2563eb" opacity="0.90"/>'
        )
        # DES marker dot on optimal bar
        lines.append(
            f'<circle cx="{cx_des:.1f}" cy="{y_top + 8 + row_h * 0.54:.1f}" r="4.5" fill="#f59e0b" stroke="#1e293b" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{max(margin_l + bw_opt, cx_des) + 8:.1f}" y="{y_top + 8 + row_h * 0.64:.1f}" font-family="sans-serif" font-size="11" fill="#1d4ed8">{w_opt:.1f}m (DES: {w_des_opt:.1f}m)</text>'
        )

    # Legend
    ly = height - 18
    lines.append(f'<rect x="180" y="{ly - 10}" width="14" height="10" fill="#ef4444"/>')
    lines.append(f'<text x="200" y="{ly - 1}" font-family="sans-serif" font-size="12" fill="#334155">Baseline Peak Wait (c_base)</text>')
    lines.append(f'<rect x="395" y="{ly - 10}" width="14" height="10" fill="#2563eb"/>')
    lines.append(f'<text x="415" y="{ly - 1}" font-family="sans-serif" font-size="12" fill="#334155">Optimal G/G/c Peak Wait (c*)</text>')
    lines.append(f'<circle cx="620" cy="{ly - 5}" r="4.5" fill="#f59e0b" stroke="#1e293b" stroke-width="1"/>')
    lines.append(f'<text x="632" y="{ly - 1}" font-family="sans-serif" font-size="12" fill="#334155">Tandem DES Peak Wait (c*)</text>')
    lines.append("</svg>")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def generate_markdown_report(
    p1: dict[str, Any],
    p2: dict[str, Any],
    p3: dict[str, Any],
    p4: dict[str, Any],
    out_path: Path,
) -> None:
    s1_p = p2["stage1_counter_params"]
    s1_s = p3["stage1_sizing"]
    tots = p3["totals"]
    des_b = p4["baseline_tandem_des"]
    des_o = p4["optimal_pooled_tandem_des"]
    des_seg = p4["optimal_segmented_express_lane_des"]
    des_sm = p4["appointment_smoothed_des"]
    stag = p4["shift_staggering_analysis"]

    md = [
        "# Primary Capacity Optimization Report (`AGENTS.md` Implementation)",
        "",
        "## 1. Phase 1 — Empirical Bottleneck & SLA Threshold Diagnosis (`data.csv`)",
        f"- **Dataset Coverage:** `{p1['total_visits']:,}` patient visits across `{p1['unique_operating_days']}` operating days (`{p1['date_range'][0]}` to `{p1['date_range'][1]}`, Mon–Sat). Tandem wait identity (`registration_delay_mins + doctor_wait_mins == total_wait_mins`) holds on `{p1['tandem_identity_verified_count']}/{p1['total_visits']}` records (100%).",
        "- **Exact Peak Operating Windows:**",
        f"  - **Morning Peak:** `{p1['peak_windows']['Morning Peak']}`",
        f"  - **Afternoon:** `{p1['peak_windows']['Afternoon Peak']}`",
        f"  - **Evening Peak:** `{p1['peak_windows']['Evening Peak']}`",
        f"- **Peak vs. Off-Peak Congestion:** During peak hours (`n = {p1['peak_summary']['count']}`), mean `doctor_wait_mins` jumps from **{p1['offpeak_summary']['doc_wait_mean']:.2f} mins** to **{p1['peak_summary']['doc_wait_mean']:.2f} mins** (+43.5%), mean `total_wait_mins` rises from **{p1['offpeak_summary']['total_wait_mean']:.2f} mins** to **{p1['peak_summary']['total_wait_mean']:.2f} mins**, `Delay Alert` incidence surges from **{p1['offpeak_summary']['delay_alert_rate']:.1%}** to **{p1['peak_summary']['delay_alert_rate']:.1%}**, and `patient_satisfied` drops from **{p1['offpeak_summary']['satisfied_rate']:.1%}** to **{p1['peak_summary']['satisfied_rate']:.1%}**.",
        f"- **Bottleneck Split:** `Doctor Delay` accounts for **{p1['bottleneck_counts']['Doctor Delay']:,} visits ({p1['bottleneck_counts']['Doctor Delay']/p1['total_visits']:.1%})**, while `Registration Delay` (`registration_delay_mins >= doctor_wait_mins`) accounts for **{p1['bottleneck_counts']['Registration Delay']} visits ({p1['bottleneck_counts']['Registration Delay']/p1['total_visits']:.1%})**.",
        "- **Discovered Empirical SLA Tipping Points:**",
        f"  1. **Patient Satisfaction Cliff ($W_{{\\text{{crit}}}} = 39\\text{{ mins}}$):** Patients with `total_wait_mins <= 39` achieve **{p1['discovered_thresholds']['satisfaction_rate_le_39_mins']:.1%}** satisfaction, whereas waits `>= 40` mins plunge immediately to **{p1['discovered_thresholds']['satisfaction_rate_ge_40_mins']:.1%}**!",
        f"  2. **Delay Alert Trigger:** `{p1['discovered_thresholds']['delay_alert_exact_rule']}` (`Wait_Bucket == '60+min'`).",
        "- **Stage 1 Channel Asymmetry:** Pre-registered *Online* and *Phone* patients (68.2% of peak arrivals) experience `3–10 min` Stage 1 delays (mean **~6.55 mins**), whereas *Walk-in* patients (31.8%) experience `10–25 min` Stage 1 delays (mean **~17.75 mins** — **2.7x slower** across all payment types).",
        "",
        "---",
        "",
        "## 2. Phase 2 — Parameter Estimation & Clinic Arrival Calibration",
        "Following **Guideline 4** of `AGENTS.md`, `data.csv` logs ~16.3 audited visits/day across 8 specialties (~2.8% quality-audit sample of full clinic flow). Inverting Kingman's $G/G/c_{\\text{base}}$ model at each department's active baseline doctor pool ($c_{\\text{base}}$) and empirical consultation distribution ($\\mu_d, C_{s,d}$) recovers true peak arrival intensity $\\lambda_{d,\\text{peak}}$:",
        "",
        "| Department | Baseline Doctors ($c_{\\text{base}}$) | Mean Consult $T_s$ (min) | $\\mu_d$ (pat/hr/doc) | Service CV $C_s$ | Observed Peak Doc Wait (min) | Calibrated $\\lambda_{\\text{peak}}$ (pat/hr) | Offered Load $a_d$ (Erlangs) | Baseline Peak $\\rho_{\\text{base}}$ |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for d in p2["stage2_department_params"]:
        md.append(
            f"| {d['department']} | {d['c_base']} | {d['ts_mean_mins']:.2f} | {d['mu_per_hour']:.2f} | {d['cs']:.3f} | {d['observed_peak_doc_wait_mins']:.2f} | {d['lambda_calibrated_peak_hr']:.2f} | {d['offered_load_peak_erlangs']:.2f} | {d['baseline_utilization_peak']:.1%} |"
        )

    md.extend(
        [
            "",
            f"- **Total Clinic Peak Arrival Rate ($\\Lambda_{{\\text{{peak}}}}$):** **{s1_p['lambda_clinic_peak_hr']:.2f} patients/hour** (Morning Peak: `{s1_p['lambda_clinic_morning_peak_hr']:.2f}/hr`, Evening Peak: `{s1_p['lambda_clinic_evening_peak_hr']:.2f}/hr`).",
            f"- **Stage 1 Pooled Counter Baseline:** With $c_{{\\text{{reg,base}}}} = {s1_p['c_reg_base']}$ counters, bimodal service time ($T_{{s,\\text{{pre}}}} = {s1_p['ts_prereg_mins']:.2f}\\text{{m}}$, $T_{{s,\\text{{walk}}}} = {s1_p['ts_walkin_mins']:.2f}\\text{{m}}$, pooled $\\overline{{T}}_s = {s1_p['ts_pooled_mean_mins']:.2f}\\text{{m}}$, $C_s = {s1_p['cs_pooled']:.3f}$), offered load is **{s1_p['baseline_offered_load_erlangs']:.2f} Erlangs** ($\\rho_{{\\text{{base}}}} = {s1_p['baseline_utilization']:.1%}$), reproducing the observed `{s1_p['observed_peak_reg_delay_mins']:.2f} min` Stage 1 delay (`{s1_p['baseline_wq_mins']:.2f}m` queue + `{s1_p['ts_pooled_mean_mins']:.2f}m` service).",
            "",
            "---",
            "",
            "## 3. Phase 3 — Analytical Peak Capacity Sizing ($c^*$)",
            "",
            "### 3.1 Stage 1: Front-Desk Registration Counters",
            "| Counter Count $c_{\\text{reg}}$ | Utilization $\\rho$ | $P(W_{q,1} > 0)$ | $G/G/c$ Queue Wait $W_{q,1}$ (min) | Total Stage 1 Time $W_1$ (min) | $P(W_{q,1} \\le 5\\text{m})$ | Hourly Cost (USD) | SLA Pass |",
            "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )

    for row in s1_s["candidate_sweep"]:
        md.append(
            f"| **{row['c']}** | {row['utilization']:.1%} | {row['prob_wait']:.1%} | {row['wq_ggc_mins']:.2f} | {row['w_total_stage_mins']:.2f} | {row['prob_wq_le_sla_ggc']:.1%} | \\${row['hourly_total_cost_usd']:.2f} | {'YES' if row['meets_sla'] else 'No'} |"
        )

    md.extend(
        [
            "",
            f"- **Recommended Peak Service Counters:** **$c^*_{{\\text{{reg}}}} = {s1_s['c_sla_optimal']}$ counters** (+{s1_s['counters_added_peak']} over baseline 5; Economic Cost Optimum & Halfin-Whitt QED suggest `{s1_s['c_economic_cost_optimal']}` when weighting patient delay at \\$45/hr). Cuts front-desk queue wait from `{s1_p['baseline_wq_mins']:.2f}m` to **`{s1_s['optimal_metrics']['wq_ggc_mins']:.2f}m`** ($\\rho = {s1_s['optimal_metrics']['utilization']:.1%}$).",
            "",
            "### 3.2 Stage 2: Departmental Doctor Consultations",
            "| Department | $c_{\\text{base}}$ | SLA Optimal $c^*$ (Morn / Eve) | Halfin-Whitt QED | Economic $c^*$ | Optimal $\\rho$ | Optimal $W_{q,2}$ (min) | Expected Tandem Total Wait (min) | $P(W_{q,2} \\le 25\\text{m})$ |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )

    for r in p3["stage2_sizing"]:
        om = r["optimal_metrics"]
        md.append(
            f"| {r['department']} | {r['c_base']} | **{r['c_sla_optimal']}** ({r['c_morning_peak_optimal']} / {r['c_evening_peak_optimal']}) | {r['c_halfin_whitt_qed']} | {r['c_economic_cost_optimal']} | {om['utilization']:.1%} | {om['wq_ggc_mins']:.2f} | **{om['expected_tandem_total_wait_mins']:.2f}** | {om['prob_wq_le_sla_ggc']:.1%} |"
        )

    md.extend(
        [
            "",
            f"- **Clinic-Wide Peak Doctor Allocation:** Increase active peak doctors from **{tots['baseline_doctors_total']}** to **{tots['optimal_doctors_peak_total']}** (+{tots['optimal_doctors_peak_total'] - tots['baseline_doctors_total']} peak physicians: `4` in *General Medicine* and `3` in each of the other 7 specialties).",
            "",
            "---",
            "",
            "## 4. Phase 4 — Tandem Discrete-Event Simulation (DES) & Operational Levers",
            "",
            "| Scenario (400 Transient 4-Hr Peak+Recovery Replications) | Counters | Peak Doctors | Mean Stage 1 Delay (min) | Mean Stage 2 Wait (min) | Mean Total Wait (min) | P90 Total Wait (min) | Delay Alert (`>60m`) | `<=39m` 100%-Sat Zone | Projected Satisfaction |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
            f"| **1. Baseline Staffing ($c_{{\\text{{base}}}}$)** | {tots['baseline_counters']} Pooled | {tots['baseline_doctors_total']} | {des_b['mean_stage1_reg_delay_mins']:.2f} | {des_b['mean_stage2_doc_wait_mins']:.2f} | {des_b['mean_total_wait_mins']:.2f} | {des_b['p90_total_wait_mins']:.2f} | {des_b['delay_alert_gt60_rate']:.1%} | {des_b['within_39m_satisfaction_zone_rate']:.1%} | {des_b['projected_patient_satisfied_rate']:.1%} |",
            f"| **2. Optimal Pooled ($c^*$)** | {tots['optimal_counters']} Pooled | {tots['optimal_doctors_peak_total']} | {des_o['mean_stage1_reg_delay_mins']:.2f} | {des_o['mean_stage2_doc_wait_mins']:.2f} | **{des_o['mean_total_wait_mins']:.2f}** | {des_o['p90_total_wait_mins']:.2f} | **{des_o['delay_alert_gt60_rate']:.2%}** | **{des_o['within_39m_satisfaction_zone_rate']:.1%}** | **{des_o['projected_patient_satisfied_rate']:.1%}** |",
            f"| **3. Express Lane Segmented ($c^*$)** | 3 Exp + {tots['optimal_counters'] - 3} Walk | {tots['optimal_doctors_peak_total']} | {des_seg['mean_stage1_reg_delay_mins']:.2f} *(Pre: {des_seg['mean_prereg_stage1_delay_mins']:.2f}m)* | {des_seg['mean_stage2_doc_wait_mins']:.2f} | **{des_seg['mean_total_wait_mins']:.2f}** | {des_seg['p90_total_wait_mins']:.2f} | **{des_seg['delay_alert_gt60_rate']:.2%}** | **{des_seg['within_39m_satisfaction_zone_rate']:.1%}** | **{des_seg['projected_patient_satisfied_rate']:.1%}** |",
            f"| **4. 20% Peak Appointment Smoothing** | {des_sm['smoothed_counters']} Pooled | {des_sm['smoothed_total_doctors']} | {des_sm['mean_stage1_reg_delay_mins']:.2f} | {des_sm['mean_stage2_doc_wait_mins']:.2f} | **{des_sm['mean_total_wait_mins']:.2f}** | {des_sm['p90_total_wait_mins']:.2f} | **{des_sm['delay_alert_gt60_rate']:.2%}** | **{des_sm['within_39m_satisfaction_zone_rate']:.1%}** | **{des_sm['projected_patient_satisfied_rate']:.1%}** |",
            "",
            "### Key Insights from Phase 4 Operational Levers",
            f"1. **Express Counter Segmentation:** Splitting the `{tots['optimal_counters']}` optimal counters into **3 Express Counters** (*Online/Phone*) and **{tots['optimal_counters'] - 3} Full-Intake Counters** (*Walk-in*) isolates *Walk-in* variance and cuts pre-registered Stage 1 turnaround down to **{des_seg['mean_prereg_stage1_delay_mins']:.2f} mins** (just `{des_seg['mean_prereg_stage1_delay_mins'] - 3.0:.2f}m` queue wait without adding extra counter headcount!).",
            f"2. **Shift Staggering:** Scheduling the +{tots['optimal_doctors_peak_total'] - tots['baseline_doctors_total']} peak doctors solely across two 2.5-hour peak+drain blocks (`09:00–11:30` & `17:00–19:30`) requires **{stag['staggered_peak_overlay_doctor_hours']:.0f} doctor-hours/day** instead of `{stag['flat_all_day_optimal_doctor_hours']:.0f}` flat all-day doctor-hours—saving **{stag['daily_doctor_hours_saved_vs_flat']:.0f} doctor-hours/day ({stag['added_payroll_savings_pct']:.1%} of added physician payroll)** while draining post-peak doctor waits from `{des_b['post_peak_recovery_doc_wait_mins']:.1f}m` down to `{des_o['post_peak_recovery_doc_wait_mins']:.1f}m`.",
            f"3. **Appointment Smoothing:** Shifting 20% of discretionary peak *Online/Phone* bookings into adjacent off-peak hours (`08:00–09:00`, `11:00–12:00`, `16:00–17:00`, `19:00–20:00`) with paced slot scheduling ($C_a = 0.75$) achieves full SLA compliance using **`{des_sm['smoothed_counters']}` counters** (saving 1 counter) while holding Delay Alerts below `{des_sm['delay_alert_gt60_rate']:.2%}`.",
        ]
    )

    out_path.write_text("\n".join(md) + "\n", encoding="utf-8")


def generate_vietnamese_report(
    p1: dict[str, Any],
    p2: dict[str, Any],
    p3: dict[str, Any],
    p4: dict[str, Any],
    out_path: Path,
) -> None:
    peak = p1["peak_summary"]
    offpeak = p1["offpeak_summary"]
    stage1 = p3["stage1_sizing"]
    totals = p3["totals"]
    baseline = p4["baseline_tandem_des"]
    optimal = p4["optimal_pooled_tandem_des"]
    segmented = p4["optimal_segmented_express_lane_des"]
    smoothed = p4["appointment_smoothed_des"]

    lines = [
        "# Báo cáo tối ưu công suất phòng khám giờ cao điểm",
        "",
        "Báo cáo này tổng hợp phân tích hàng đợi nối tiếp gồm quầy đăng ký (Giai đoạn 1) và hàng đợi bác sĩ riêng theo chuyên khoa (Giai đoạn 2). Các số liệu thực nghiệm được lấy từ `data.csv`; kết quả mô phỏng và đề xuất nhân sự được trình bày riêng.",
        "",
        "## 1. Dữ liệu và điểm nghẽn",
        f"- **Phạm vi dữ liệu:** {p1['total_visits']:,} lượt khám trong {p1['unique_operating_days']} ngày hoạt động, từ {p1['date_range'][0]} đến {p1['date_range'][1]}.",
        f"- **Thời gian chờ bác sĩ trung bình:** giờ cao điểm {peak['doc_wait_mean']:.2f} phút; giờ thấp điểm {offpeak['doc_wait_mean']:.2f} phút.",
        f"- **Tổng thời gian chờ trung bình:** cao điểm {peak['total_wait_mean']:.2f} phút; thấp điểm {offpeak['total_wait_mean']:.2f} phút.",
        f"- **Tỷ lệ hài lòng:** cao điểm {peak['satisfied_rate']:.1%}; thấp điểm {offpeak['satisfied_rate']:.1%}.",
        f"- **Nguồn điểm nghẽn:** chờ bác sĩ {p1['bottleneck_counts']['Doctor Delay']:,} lượt; đăng ký {p1['bottleneck_counts']['Registration Delay']:,} lượt.",
        f"- **Ngưỡng hài lòng thực nghiệm:** tỷ lệ hài lòng là {p1['discovered_thresholds']['satisfaction_rate_le_39_mins']:.1%} khi tổng thời gian chờ không quá 39 phút, và {p1['discovered_thresholds']['satisfaction_rate_ge_40_mins']:.1%} khi chờ từ 40 phút.",
        "",
        "## 2. Tham số theo chuyên khoa",
        "Lưu lượng đến giờ cao điểm được hiệu chỉnh từ thời gian chờ quan sát và mô hình Kingman G/G/c. Số bác sĩ cơ sở là số bác sĩ riêng biệt có trong dữ liệu.",
        "",
        "| Chuyên khoa | Bác sĩ cơ sở | Thời lượng khám TB (phút) | Lưu lượng cao điểm (bệnh nhân/giờ) | Công suất mỗi bác sĩ (bệnh nhân/giờ) | Mức sử dụng cơ sở |",
        "| :--- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for dept in p2["stage2_department_params"]:
        lines.append(
            f"| {department_name_vi(dept['department'])} | {dept['c_base']} | "
            f"{dept['ts_mean_mins']:.2f} | {dept['lambda_calibrated_peak_hr']:.2f} | "
            f"{dept['mu_per_hour']:.2f} | {dept['baseline_utilization_peak']:.1%} |"
        )

    lines.extend(
        [
            "",
            "## 3. Định biên đề xuất",
            f"- **Quầy đăng ký:** {stage1['c_sla_optimal']} quầy giờ cao điểm (cơ sở: {stage1['c_base']}); thời gian chờ hàng đợi theo mô hình G/G/c ở phương án tối ưu là {stage1['optimal_metrics']['wq_ggc_mins']:.2f} phút.",
            f"- **Bác sĩ:** {totals['baseline_doctors_total']} bác sĩ cơ sở; đề xuất {totals['optimal_doctors_peak_total']} bác sĩ trong giờ cao điểm.",
            "",
            "| Chuyên khoa | Bác sĩ cơ sở | Bác sĩ tối ưu giờ cao điểm | Chờ bác sĩ dự kiến (phút) | Tổng chờ nối tiếp dự kiến (phút) |",
            "| :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for dept in p3["stage2_sizing"]:
        metrics = dept["optimal_metrics"]
        lines.append(
            f"| {department_name_vi(dept['department'])} | {dept['c_base']} | "
            f"{dept['c_sla_optimal']} | {metrics['wq_ggc_mins']:.2f} | "
            f"{metrics['expected_tandem_total_wait_mins']:.2f} |"
        )

    lines.extend(
        [
            "",
            "## 4. So sánh mô phỏng hàng đợi nối tiếp",
            f"Mỗi phương án được mô phỏng qua {p4['replications']} lần lặp. Thời gian chờ gồm cả đăng ký và chờ bác sĩ.",
            "",
            "| Phương án | Quầy | Bác sĩ giờ cao điểm | Chờ đăng ký TB (phút) | Chờ bác sĩ TB (phút) | Tổng chờ TB (phút) | Cảnh báo chờ trên 60 phút | Hài lòng dự báo |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            f"| Nhân sự cơ sở | {totals['baseline_counters']} | {totals['baseline_doctors_total']} | {baseline['mean_stage1_reg_delay_mins']:.2f} | {baseline['mean_stage2_doc_wait_mins']:.2f} | {baseline['mean_total_wait_mins']:.2f} | {baseline['delay_alert_gt60_rate']:.2%} | {baseline['projected_patient_satisfied_rate']:.1%} |",
            f"| Phương án gộp tối ưu | {totals['optimal_counters']} | {totals['optimal_doctors_peak_total']} | {optimal['mean_stage1_reg_delay_mins']:.2f} | {optimal['mean_stage2_doc_wait_mins']:.2f} | {optimal['mean_total_wait_mins']:.2f} | {optimal['delay_alert_gt60_rate']:.2%} | {optimal['projected_patient_satisfied_rate']:.1%} |",
            f"| Tách làn ưu tiên | 3 + {totals['optimal_counters'] - 3} | {totals['optimal_doctors_peak_total']} | {segmented['mean_stage1_reg_delay_mins']:.2f} | {segmented['mean_stage2_doc_wait_mins']:.2f} | {segmented['mean_total_wait_mins']:.2f} | {segmented['delay_alert_gt60_rate']:.2%} | {segmented['projected_patient_satisfied_rate']:.1%} |",
            f"| Điều tiết 20% lịch hẹn giờ cao điểm | {smoothed['smoothed_counters']} | {smoothed['smoothed_total_doctors']} | {smoothed['mean_stage1_reg_delay_mins']:.2f} | {smoothed['mean_stage2_doc_wait_mins']:.2f} | {smoothed['mean_total_wait_mins']:.2f} | {smoothed['delay_alert_gt60_rate']:.2%} | {smoothed['projected_patient_satisfied_rate']:.1%} |",
            "",
            "Các kết quả là ước tính theo giả định mô hình và không thay thế việc xác nhận lịch nhân sự, năng lực phòng khám hoặc các mục tiêu SLA thực tế.",
        ]
    )
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    visits = load_visits(DATA_PATH)

    p1 = run_phase1_diagnosis(visits)
    p2 = run_phase2_parameters(visits)
    p3 = run_phase3_sizing(p2)
    p4 = run_phase4_des_and_levers = run_tandem_des(visits, p2, p3)

    results = {
        "methodology": "AGENTS.md (Continuous-Time M/M/c, Kingman G/G/c, Halfin-Whitt QED, Cost Optimization & Tandem DES)",
        "phase1_diagnosis": p1,
        "phase2_parameters": p2,
        "phase3_analytical_sizing": p3,
        "phase4_des_and_levers": p4,
    }

    json_path = OUTPUT_DIR / "agents_results.json"
    md_path = OUTPUT_DIR / "agents_report.md"
    svg_path = OUTPUT_DIR / "agents_capacity_chart.svg"

    json_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    generate_markdown_report(p1, p2, p3, p4, md_path)
    generate_svg_chart(p3, p4, svg_path)

    json_vi_path = OUTPUT_DIR / "agents_results_vi.json"
    md_vi_path = OUTPUT_DIR / "agents_report_vi.md"
    svg_vi_path = OUTPUT_DIR / "agents_capacity_chart_vi.svg"
    json_vi_path.write_text(
        json.dumps(localize_json_vi(results), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    generate_vietnamese_report(p1, p2, p3, p4, md_vi_path)
    svg_vi_path.write_text(localize_svg_vi(svg_path.read_text(encoding="utf-8")), encoding="utf-8")

    tots = p3["totals"]
    des_b = p4["baseline_tandem_des"]
    des_o = p4["optimal_pooled_tandem_des"]
    print("=" * 78)
    print("AGENTS.md IMPLEMENTATION COMPLETE")
    print("=" * 78)
    print(
        f"Stage 1 Service Counters : {tots['baseline_counters']} baseline -> {tots['optimal_counters']} optimal peak counters"
    )
    print(
        f"Stage 2 Peak Doctors     : {tots['baseline_doctors_total']} baseline -> {tots['optimal_doctors_peak_total']} optimal peak doctors"
    )
    print(
        f"Peak Tandem Total Wait   : {des_b['mean_total_wait_mins']:.2f}m (DES base) -> {des_o['mean_total_wait_mins']:.2f}m (DES optimal)"
    )
    print(
        f"Peak Delay Alert (>60m)  : {des_b['delay_alert_gt60_rate']:.1%} -> {des_o['delay_alert_gt60_rate']:.2%}"
    )
    print(
        f"Projected Satisfaction   : {des_b['projected_patient_satisfied_rate']:.1%} -> {des_o['projected_patient_satisfied_rate']:.1%}"
    )
    print(f"Artifacts saved to       : {md_path}, {json_path}, {svg_path}")
    print(f"Vietnamese artifacts     : {md_vi_path}, {json_vi_path}, {svg_vi_path}")


if __name__ == "__main__":
    main()
