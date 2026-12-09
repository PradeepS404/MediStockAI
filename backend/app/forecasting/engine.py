from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression


def _effective_safety_stock(inv: Dict[str, Any], med: Dict[str, Any], multiplier: float = 1.0) -> int:
    base = inv.get("safety_stock_override")
    if base is None:
        base = med.get("safety_stock_level", 20)
    return max(0, int(round(base * multiplier)))


def compute_predictions(
    snapshot: Dict[str, Any],
    facility_id: Optional[str] = None,
    medicine_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Calculate predictive stockout intelligence across (facility, medicine) pairs
    using historical consumption, moving averages, exponential smoothing,
    and linear trend regression when sufficient history exists.
    """
    today = date.today()
    settings = snapshot.get("settings", {})
    crit_days = int(settings.get("risk_critical_days", 3))
    high_days = int(settings.get("risk_high_days", 7))
    med_days = int(settings.get("risk_medium_days", 14))
    safety_mult = float(settings.get("safety_stock_multiplier", 1.0))
    min_hist_days = 7

    facilities_map = {f["id"]: f for f in snapshot["facilities"]}
    medicines_map = {m["id"]: m for m in snapshot["medicines"]}

    # Confirmed incoming PO quantities (Approved or Ordered, not yet Received)
    incoming_by_key: Dict[tuple, int] = {}
    for po in snapshot.get("purchase_orders", []):
        if po["status"] in ("Approved", "Ordered"):
            k = (po["facility_id"], po["medicine_id"])
            incoming_by_key[k] = incoming_by_key.get(k, 0) + max(
                0, po["ordered_quantity"] - po.get("received_quantity", 0)
            )

    # Group consumption records by (facility_id, medicine_id) in O(N)
    daily_by_key: Dict[tuple, Dict[date, float]] = {}
    cons_records = snapshot.get("consumption_records", [])
    if cons_records:
        cons_df = pd.DataFrame(cons_records)
        cons_df["consumed_date"] = pd.to_datetime(cons_df["consumed_date"]).dt.date
        daily_agg = (
            cons_df.groupby(["facility_id", "medicine_id", "consumed_date"])["quantity"]
            .sum()
            .reset_index()
        )
        for row in daily_agg.itertuples(index=False):
            daily_by_key.setdefault((row.facility_id, row.medicine_id), {})[row.consumed_date] = float(row.quantity)

    results: List[Dict[str, Any]] = []
    window_start_30 = today - timedelta(days=30)

    for inv in snapshot.get("inventory", []):
        fid = inv["facility_id"]
        mid = inv["medicine_id"]
        if facility_id and facility_id != "all" and fid != facility_id:
            continue
        if medicine_id and mid != medicine_id:
            continue
        fac = facilities_map.get(fid)
        med = medicines_map.get(mid)
        if not fac or not med or fac.get("status") != "active" or med.get("status") != "active":
            continue

        physical = int(inv["physical_quantity"])
        reserved = int(inv["reserved_quantity"])
        available = max(0, physical - reserved)
        safety_stock = _effective_safety_stock(inv, med, safety_mult)
        lead_time = int(med.get("default_lead_time_days", 5))
        incoming_qty = incoming_by_key.get((fid, mid), 0)

        # Slice historical series for this (fid, mid)
        date_map = daily_by_key.get((fid, mid), {})
        history_span_days = 0
        if date_map:
            first_dt = min(date_map.keys())
            history_span_days = max(1, (today - first_dt).days)

        # Build dense daily series over min(30, max(history_span_days, 1)) days for forecasting
        lookback_days = min(30, history_span_days) if history_span_days > 0 else 0
        series_values: List[float] = []
        if lookback_days > 0:
            for d_i in range(lookback_days, 0, -1):
                d = today - timedelta(days=d_i)
                series_values.append(date_map.get(d, 0.0))

        total_window_cons = float(sum(series_values)) if series_values else 0.0
        adc_ma = round(total_window_cons / lookback_days, 2) if lookback_days > 0 else 0.0

        # Weighted moving average (linearly increasing weights toward recent days)
        if len(series_values) >= 3:
            weights = np.arange(1, len(series_values) + 1, dtype=float)
            wma = float(np.dot(series_values, weights) / weights.sum())
        else:
            wma = adc_ma

        # Simple Exponential Smoothing (alpha = 0.25)
        if series_values:
            ses = series_values[0]
            alpha = 0.25
            for val in series_values[1:]:
                ses = alpha * val + (1.0 - alpha) * ses
        else:
            ses = 0.0

        # Trend analysis via scikit-learn LinearRegression when >= 14 days exist
        trend_direction = "STABLE"
        forecast_method = "Moving Average"
        adc_effective = adc_ma

        if len(series_values) >= 14 and total_window_cons > 0:
            x = np.arange(len(series_values)).reshape(-1, 1)
            y = np.array(series_values)
            reg = LinearRegression().fit(x, y)
            slope = float(reg.coef_[0])
            if slope > 0.03:
                trend_direction = "INCREASING"
            elif slope < -0.03:
                trend_direction = "DECREASING"
            # Blend 60% MA + 25% WMA + 15% SES for robust clinical demand estimate
            adc_effective = round(0.60 * adc_ma + 0.25 * wma + 0.15 * ses, 2)
            forecast_method = "Hybrid MA / WMA / Exponential Smoothing + Linear Trend"
        elif len(series_values) >= 7 and total_window_cons > 0:
            adc_effective = round(0.7 * adc_ma + 0.3 * wma, 2)
            forecast_method = "Moving Average + WMA"
        elif total_window_cons == 0:
            adc_effective = 0.0
            forecast_method = "Rule-Based Zero Consumption Guard"

        # Data sufficiency check
        if history_span_days == 0 and total_window_cons == 0:
            data_sufficiency = "NO_CONSUMPTION"
        elif history_span_days < min_hist_days:
            data_sufficiency = "INSUFFICIENT"
        else:
            data_sufficiency = "SUFFICIENT"

        # Zero-consumption protection
        if adc_effective <= 0:
            days_remaining: Optional[float] = None
            expected_stockout_date: Optional[str] = None
        else:
            days_remaining = round(available / adc_effective, 1)
            expected_stockout_date = (today + timedelta(days=int(round(days_remaining)))).isoformat()

        reorder_point = int(round((adc_effective * lead_time) + safety_stock))
        review_period_days = 14
        target_stock = (adc_effective * (lead_time + review_period_days)) + safety_stock
        rec_replenish = max(0, int(round(target_stock - available - incoming_qty)))

        # Risk classification
        if available == 0:
            risk_category = "CRITICAL"
        elif days_remaining is not None and days_remaining <= crit_days:
            risk_category = "CRITICAL"
        elif days_remaining is not None and days_remaining <= high_days:
            risk_category = "HIGH"
        elif days_remaining is not None and days_remaining <= med_days:
            risk_category = "MEDIUM"
        elif available < safety_stock and adc_effective > 0:
            risk_category = "MEDIUM"
        else:
            risk_category = "LOW"

        # Stock status label for inventory health distribution
        if available == 0:
            stock_status = "Out of Stock"
        elif risk_category == "CRITICAL" or available <= med["minimum_stock_level"] * 0.5:
            stock_status = "Critical Stock"
        elif risk_category in ("HIGH", "MEDIUM") or available <= safety_stock:
            stock_status = "Low Stock"
        else:
            stock_status = "Healthy Stock"

        # Clear human-readable reasoning referencing exact numbers
        if available == 0:
            reason = (
                f"Out of stock (0 available {med['unit_of_measurement']}). "
                f"Historical demand is {adc_effective:.2f}/day; immediate replenishment required."
            )
        elif adc_effective <= 0:
            reason = (
                f"Available stock is {available} {med['unit_of_measurement']} with 0 recorded daily consumption "
                f"over the observation window. Stockout date is not applicable."
            )
        else:
            reason = (
                f"Available stock of {available} {med['unit_of_measurement']} at an average daily consumption "
                f"of {adc_effective:.2f}/day yields {days_remaining:.1f} days remaining "
                f"(safety stock: {safety_stock}, reorder point: {reorder_point})."
            )
        if data_sufficiency == "INSUFFICIENT":
            reason += f" Warning: Only {history_span_days} days of historical data available (< {min_hist_days} days minimum)."

        # 14-day projection curve points for charts (Today, 3d, 7d, 14d)
        projection_points = []
        for horizon in (0, 3, 7, 14):
            proj_cons = round(adc_effective * horizon, 1)
            proj_rem = round(max(0.0, available - proj_cons), 1)
            projection_points.append({
                "horizon_days": horizon,
                "label": "Today" if horizon == 0 else f"{horizon} days",
                "projected_consumption": proj_cons,
                "projected_remaining_stock": proj_rem,
            })

        results.append({
            "facility_id": fid,
            "facility_code": fac["code"],
            "facility_name": fac["name"],
            "medicine_id": mid,
            "medicine_code": med["medicine_code"],
            "medicine_name": med["name"],
            "generic_name": med["generic_name"],
            "category": med["category"],
            "unit_of_measurement": med["unit_of_measurement"],
            "physical_stock": physical,
            "reserved_stock": reserved,
            "available_stock": available,
            "safety_stock": safety_stock,
            "minimum_stock_level": med["minimum_stock_level"],
            "incoming_quantity": incoming_qty,
            "average_daily_consumption": adc_effective,
            "adc_moving_avg": adc_ma,
            "adc_wma": round(wma, 2),
            "adc_ses": round(ses, 2),
            "history_days": history_span_days,
            "data_sufficiency": data_sufficiency,
            "days_remaining": days_remaining,
            "expected_stockout_date": expected_stockout_date,
            "reorder_point": reorder_point,
            "recommended_replenishment_qty": rec_replenish,
            "supplier_lead_time_days": lead_time,
            "trend_direction": trend_direction,
            "forecast_method": forecast_method,
            "risk_category": risk_category,
            "stock_status": stock_status,
            "reason": reason,
            "projection_points": projection_points,
        })

    severity_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    results.sort(
        key=lambda r: (
            severity_rank.get(r["risk_category"], 9),
            r["days_remaining"] if r["days_remaining"] is not None else 9999.0,
        )
    )
    return results
