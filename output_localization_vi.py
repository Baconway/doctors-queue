"""Vietnamese labels and presentation helpers for model output artifacts."""

from __future__ import annotations

import html
import re
from typing import Any


_KEYS = {
    "added": "them",
    "active": "dang_hoat_dong",
    "afternoon": "buoi_chieu",
    "analysis": "phan_tich",
    "and": "va",
    "appointment": "lich_hen",
    "arrival": "luong_den",
    "assumed": "gia_dinh",
    "avg": "trung_binh",
    "backup": "du_phong",
    "balk": "bo_ve",
    "base": "co_so",
    "baseline": "co_so",
    "bottleneck": "diem_nghen",
    "by": "boi",
    "calibrated": "hieu_chinh",
    "candidate": "phuong_an",
    "capacity": "cong_suat",
    "ca": "cv_den",
    "c": "so_kenh",
    "cash": "tien_mat",
    "channel": "kenh",
    "clinic": "phong_kham",
    "consult": "kham",
    "corporate": "doanh_nghiep",
    "cost": "chi_phi",
    "count": "so_luong",
    "counter": "quay",
    "counters": "quay",
    "cs": "cv_phuc_vu",
    "daily": "hang_ngay",
    "date": "ngay",
    "day": "ngay",
    "days": "ngay",
    "delay": "tre",
    "department": "khoa",
    "des": "mo_phong_su_kien_roi_rac",
    "diagnosis": "chan_doan",
    "doc": "bac_si",
    "doctor": "bac_si",
    "doctors": "bac_si",
    "economic": "kinh_te",
    "effective": "hieu_dung",
    "erlangs": "erlang",
    "evening": "buoi_toi",
    "expected": "ky_vong",
    "express": "uu_tien",
    "flat": "co_dinh",
    "flag": "co",
    "hour": "gio",
    "hourly": "theo_gio",
    "hours": "gio",
    "in": "trong",
    "income": "dau_vao",
    "insurance": "bao_hiem",
    "is": "la",
    "l": "so_luong_trong_he_thong",
    "lambda": "lambda",
    "lane": "lan",
    "load": "tai",
    "lq": "hang_cho",
    "max": "toi_da",
    "mean": "trung_binh",
    "meets": "dat",
    "methodology": "phuong_phap",
    "min": "toi_thieu",
    "minutes": "phut",
    "mins": "phut",
    "morning": "buoi_sang",
    "mu": "mu",
    "optimal": "toi_uu",
    "offered": "tai_cung_cap",
    "offpeak": "thap_diem",
    "operating": "hoat_dong",
    "overlay": "bo_sung",
    "p": "p",
    "p90": "phan_vi_90",
    "payment": "thanh_toan",
    "peak": "cao_diem",
    "pct": "phan_tram",
    "per": "moi",
    "phase": "giai_doan",
    "phase1": "giai_doan_1",
    "phase2": "giai_doan_2",
    "phase3": "giai_doan_3",
    "phase4": "giai_doan_4",
    "phone": "dien_thoai",
    "pi": "pi",
    "pooled": "dung_chung",
    "post": "sau",
    "pre": "truoc",
    "prereg": "dang_ky_truoc",
    "prob": "xac_suat",
    "probability": "xac_suat",
    "projected": "du_bao",
    "qed": "qed",
    "rate": "ty_le",
    "recovery": "phuc_hoi",
    "reg": "dang_ky",
    "registration": "dang_ky",
    "replications": "lan_lap",
    "sample": "mau",
    "satisfaction": "hai_long",
    "satisfied": "hai_long",
    "saved": "da_luu",
    "savings": "tiet_kiem",
    "scale": "quy_mo",
    "sd": "do_lech_chuan",
    "segmented": "phan_luong",
    "service": "phuc_vu",
    "shift": "ca",
    "sizing": "dinh_bien",
    "smoothed": "da_dieu_tiet",
    "sla": "sla",
    "stage": "giai_doan",
    "stage1": "giai_doan_1",
    "stage2": "giai_doan_2",
    "stable": "on_dinh",
    "staggered": "xep_lich_lech",
    "staggering": "xep_lich_lech",
    "summary": "tong_quan",
    "sweep": "quet_phuong_an",
    "t": "t",
    "tandem": "noi_tiep",
    "thresholds": "nguong",
    "tipping": "diem_ngoat",
    "total": "tong",
    "totals": "tong_so",
    "ts": "thoi_gian_phuc_vu",
    "type": "loai",
    "unique": "duy_nhat",
    "usd": "usd",
    "utilization": "muc_su_dung",
    "verified": "da_kiem_chung",
    "visits": "luot_kham",
    "vs": "so_voi",
    "vut": "vut",
    "wait": "cho",
    "walkin": "khach_den_truc_tiep",
    "w": "thoi_gian",
    "window": "khung_gio",
    "windows": "khung_gio",
    "whitt": "whitt",
    "with": "voi",
    "wq": "thoi_gian_cho",
    "yes": "co",
    "no": "khong",
    "0": "0",
    "5": "5",
    "39": "39",
    "39m": "39_phut",
    "40": "40",
    "125pct": "125_phan_tram",
    "180m": "180_phut",
    "210m": "210_phut",
    "30m": "30_phut",
    "L": "so_luong_trong_he_thong",
    "Lq": "so_luong_hang_cho",
    "sec": "giay",
    "t": "t",
    "image9": "image9",
    "cardiology": "tim_mach",
    "dermatology": "da_lieu",
    "ent": "tai_mui_hong",
    "general": "tong_quat",
    "medicine": "noi",
    "gynecology": "phu_khoa",
    "neurology": "than_kinh",
    "orthopedics": "chan_thuong_chinh_hinh",
    "pediatrics": "nhi_khoa",
    "doctor delay": "cho_bac_si",
    "registration delay": "tre_dang_ky",
}

_KEYS.update(
    {
        "alert": "canh_bao", "all": "toan_bo", "analytical": "giai_tich",
        "any": "bat_ky", "at": "tai", "average": "trung_binh",
        "buffer": "vung_dem", "busy": "ban", "counts": "so_luong",
        "curve": "duong_cong", "delta": "delta", "dept": "khoa",
        "departments": "khoa", "discovered": "phat_hien", "diff": "chenh_lech",
        "distributions": "phan_phoi", "dtmc": "dtmc", "dynamic": "dong",
        "end": "ket_thuc", "exact": "chinh_xac", "est": "uoc_tinh",
        "factor": "he_so", "finite": "huu_han", "fraction": "ty_phan",
        "ge": "lon_hon_bang", "ggc": "ggc", "gt": "lon_hon",
        "gt60": "tren_60_phut", "halfin": "halfin", "hr": "gio",
        "identity": "dang_thuc", "le": "nho_hon_bang", "levers": "giai_phap",
        "lobby": "sanh_cho", "matrix": "ma_tran", "mc": "mc",
        "metadata": "sieu_du_lieu", "metrics": "chi_so", "mmc": "mmc",
        "monte": "monte", "observed": "quan_sat", "of": "cua",
        "optimization": "toi_uu_hoa", "other": "khac", "overall": "tong_the",
        "overload": "qua_tai", "parameters": "tham_so", "params": "tham_so",
        "patient": "benh_nhan", "payroll": "quy_luong", "point": "diem",
        "policy": "chinh_sach", "postpeak": "sau_cao_diem", "profile": "ho_so",
        "q": "q", "queue": "hang_doi", "range": "pham_vi",
        "reference": "tham_chieu", "representative": "dai_dien",
        "room": "phong", "rho": "rho", "rule": "quy_tac",
        "server": "kenh_phuc_vu", "servers": "kenh_phuc_vu",
        "share": "ty_trong", "simulation": "mo_phong", "single": "don",
        "solver": "bo_giai", "specifications": "thong_so",
        "stability": "on_dinh", "state": "trang_thai", "stationary": "dung",
        "step": "buoc", "stress": "ap_luc", "surge": "dot_tang",
        "system": "he_thong", "test": "kiem_thu", "throughput": "thong_luong",
        "time": "thoi_gian", "timeline": "dong_thoi_gian", "trajectory": "quy_dao",
        "transient": "qua_do", "unadjusted": "chua_dieu_chinh",
        "upgraded": "da_nang_cap", "verification": "kiem_chung",
        "waiting": "cho_doi", "within": "trong", "zone": "vung",
    }
)

_VALUES = {
    "Afternoon": "Buổi chiều",
    "Afternoon Peak": "Cao điểm buổi chiều",
    "Morning": "Buổi sáng",
    "Morning Peak": "Cao điểm buổi sáng",
    "Evening": "Buổi tối",
    "Evening Peak": "Cao điểm buổi tối",
    "None (12:00:00 - 16:59:59 is 100% Off-Peak)": "Không có (12:00:00–16:59:59 hoàn toàn là giờ thấp điểm)",
    "Cardiology": "Tim mạch",
    "Dermatology": "Da liễu",
    "ENT": "Tai Mũi Họng",
    "General Medicine": "Nội tổng quát",
    "Gynecology": "Phụ khoa",
    "Neurology": "Thần kinh",
    "Orthopedics": "Chấn thương chỉnh hình",
    "Pediatrics": "Nhi khoa",
    "Doctor Delay": "Chờ bác sĩ",
    "Registration Delay": "Trễ đăng ký",
    "Cash": "Tiền mặt",
    "Corporate": "Doanh nghiệp",
    "Insurance": "Bảo hiểm",
    "Online": "Trực tuyến",
    "Phone": "Điện thoại",
    "Walk-in": "Đến trực tiếp",
    "AGENTS.md (Continuous-Time M/M/c, Kingman G/G/c, Halfin-Whitt QED, Cost Optimization & Tandem DES)": "AGENTS_VI.md (Mô hình M/M/c thời gian liên tục, Kingman G/G/c, Halfin-Whitt QED, tối ưu chi phí và mô phỏng nối tiếp)",
    "SECONDARY_IMPLEMENTATION_GUIDE.md (Finite-State Discrete-Time Markov Chain — DTMC)": "SECONDARY_IMPLEMENTATION_GUIDE_VI.md (Chuỗi Markov thời gian rời rạc hữu hạn — DTMC)",
}

_SVG_LABELS = {
    "AGENTS.md Peak-Hour Stage 2 Doctor Wait: Baseline vs. Optimal Staffing (G/G/c & Tandem DES)": "Thời gian chờ bác sĩ Giai đoạn 2 giờ cao điểm: phương án cơ sở và phương án tối ưu (G/G/c và mô phỏng nối tiếp)",
    "Minutes of Departmental Queue Wait During Peak Windows (09:00-11:00 & 17:00-19:00)": "Thời gian chờ tại hàng đợi chuyên khoa trong giờ cao điểm (09:00-11:00 và 17:00-19:00)",
    "15m Stage-2 SLA": "SLA Giai đoạn 2: 15 phút",
    "Baseline Peak Wait (c_base)": "Thời gian chờ cao điểm - cơ sở (c_base)",
    "Optimal G/G/c Peak Wait (c*)": "Thời gian chờ cao điểm tối ưu G/G/c (c*)",
    "Tandem DES Peak Wait (c*)": "Thời gian chờ cao điểm mô phỏng nối tiếp (c*)",
    "DTMC Peak-Hour Queue Evolution & Stationary State Distribution (General Medicine)": "Diễn biến hàng đợi giờ cao điểm và phân phối trạng thái dừng DTMC (Nội tổng quát)",
    "Left: Transient matrix propagation pi^(t+1) = pi^(t)P across 2h peak surge | Right: Stationary distribution pi_i (S = {0..N})": "Trái: lan truyền ma trận quá độ pi^(t+1) = pi^(t)P trong cao điểm 2 giờ | Phải: phân phối trạng thái dừng pi_i (S = {0..N})",
    "Peak Surge Window (120m)": "Khung cao điểm (120 phút)",
    "Baseline c=3 (Peak Lag)": "Cơ sở c=3 (tồn đọng sau cao điểm)",
    "Optimal c*=4": "Tối ưu c*=4",
    "-- Monte Carlo (c*=4)": "-- Mô phỏng Monte Carlo (c*=4)",
    "State i (Total Patients in Department: Orange = c=3, Blue = c*=4)": "Trạng thái i (Tổng bệnh nhân tại khoa: cam = c=3, xanh = c*=4)",
}


def _key_name(key: str) -> str:
    if key in _VALUES:
        return _VALUES[key].lower().replace(" ", "_")
    return "_".join(_KEYS.get(part, _KEYS.get(part.lower(), part)) for part in key.split("_"))


def localize_json_vi(value: Any) -> Any:
    """Translate JSON field names and human-readable category values."""
    if isinstance(value, dict):
        return {_key_name(key): localize_json_vi(item) for key, item in value.items()}
    if isinstance(value, list):
        return [localize_json_vi(item) for item in value]
    if isinstance(value, str):
        if value in _VALUES:
            return _VALUES[value]
        match = re.fullmatch(r"total_wait_mins >= (\d+) \(Normal max = (\d+)\)", value)
        if match:
            return f"Tổng thời gian chờ từ {match.group(1)} phút (mức bình thường tối đa: {match.group(2)} phút)"
    return value


def localize_svg_vi(svg: str) -> str:
    """Translate visible SVG labels while preserving chart geometry and styling."""
    departments = {
        "Cardiology": "Tim mạch",
        "Dermatology": "Da liễu",
        "ENT": "Tai Mũi Họng",
        "General Medicine": "Nội tổng quát",
        "Gynecology": "Phụ khoa",
        "Neurology": "Thần kinh",
        "Orthopedics": "Chấn thương chỉnh hình",
        "Pediatrics": "Nhi khoa",
    }

    def translate_node(match: re.Match[str]) -> str:
        text = html.unescape(match.group(2))
        translated = _SVG_LABELS.get(text)
        if translated is None:
            translated = text
            translated = translated.replace(
                "Baseline c=3 (Peak Lag)", "Cơ sở c=3 (tồn đọng sau cao điểm)"
            )
            translated = translated.replace("Optimal c*=4", "Tối ưu c*=4")
            translated = translated.replace("Monte Carlo", "mô phỏng Monte Carlo")
            for source, target in departments.items():
                translated = translated.replace(source, target)
            translated = re.sub(r"\((\d+)->(\d+) docs\)", r"(\1→\2 bác sĩ)", translated)
            translated = re.sub(
                r"(\d+(?:\.\d+)?)m\b",
                lambda item: f"{item.group(1)} phút",
                translated,
            )
        return f"{match.group(1)}{html.escape(translated, quote=False)}{match.group(3)}"

    return re.sub(r"(<text\b[^>]*>)(.*?)(</text>)", translate_node, svg, flags=re.DOTALL)


def department_name_vi(name: str) -> str:
    return _VALUES.get(name, name)
