"""Poisson Jitter Scheduler (Mục 5.4.B spec): khoảng nghỉ phân phối mũ, tổng khớp thời lượng + khung giờ nghỉ đêm."""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np


def poisson_delays(n: int, total_seconds: float, rng: np.random.Generator) -> np.ndarray:
    if n <= 0:
        return np.zeros(0)
    if total_seconds <= 0:
        return np.zeros(n)
    scale = total_seconds / n
    delays = rng.exponential(scale=scale, size=n)
    total = float(delays.sum())
    if total <= 0:
        return np.full(n, scale)
    return delays * (total_seconds / total)


def remaining_duration_seconds(duration_minutes: float, total_target: int, remaining: int) -> float:
    """Khi chạy tiếp sau tạm dừng: chỉ rải phần còn lại theo tỷ lệ số phản hồi chưa gửi."""
    if total_target <= 0 or remaining <= 0:
        return 0.0
    return duration_minutes * 60.0 * min(remaining, total_target) / total_target


def quiet_wait_seconds(
    now: datetime,
    quiet_start_hour: int = 0,
    quiet_end_hour: int = 6,
    *,
    jitter_seconds: float = 0.0,
) -> float:
    """Nếu `now` nằm trong khung giờ khuya [quiet_start_hour, quiet_end_hour) → trả số giây cần chờ đến sáng."""
    if quiet_start_hour == quiet_end_hour:
        return 0.0
    hour = now.hour
    if quiet_start_hour < quiet_end_hour:
        in_quiet = quiet_start_hour <= hour < quiet_end_hour
    else:
        # Khung vắt qua nửa đêm (VD 23:00 → 06:00)
        in_quiet = hour >= quiet_start_hour or hour < quiet_end_hour
    if not in_quiet:
        return 0.0

    wake = now.replace(hour=quiet_end_hour, minute=0, second=0, microsecond=0)
    if wake <= now:
        wake += timedelta(days=1)
    return max(0.0, (wake - now).total_seconds() + max(0.0, jitter_seconds))
