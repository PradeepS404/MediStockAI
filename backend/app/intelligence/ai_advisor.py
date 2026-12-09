from __future__ import annotations

from typing import Any, Dict, List, Optional
import httpx

from app.config import get_settings


def _build_facts_bundle(
    snapshot: Dict[str, Any],
    predictions: List[Dict[str, Any]],
    redist_recs: List[Dict[str, Any]],
    proc_recs: List[Dict[str, Any]],
    expiry_data: Dict[str, Any],
    facility_id: str,
    medicine_id: str,
) -> Dict[str, Any]:
    pred = next(
        (p for p in predictions if p["facility_id"] == facility_id and p["medicine_id"] == medicine_id),
        None,
    )
    if not pred:
        raise ValueError("Prediction record not found for selected facility and medicine.")

    # All peer facilities holding this medicine
    peers = [
        p for p in predictions
        if p["medicine_id"] == medicine_id and p["facility_id"] != facility_id
    ]
    redist = next(
        (r for r in redist_recs if r["destination_facility_id"] == facility_id and r["medicine_id"] == medicine_id),
        None,
    )
    proc = next(
        (pr for pr in proc_recs if pr["facility_id"] == facility_id and pr["medicine_id"] == medicine_id),
        None,
    )
    exp_batches = [
        b for b in expiry_data.get("batches", [])
        if b["facility_id"] == facility_id and b["medicine_id"] == medicine_id
    ]

    return {
        "target_prediction": pred,
        "peer_facilities": peers,
        "redistribution": redist,
        "procurement": proc,
        "batches": exp_batches,
    }


def _deterministic_explanation(facts: Dict[str, Any], question: Optional[str] = None) -> Dict[str, Any]:
    pred = facts["target_prediction"]
    peers = facts["peer_facilities"]
    redist = facts["redistribution"]
    proc = facts["procurement"]
    batches = facts["batches"]

    fac_name = pred["facility_name"]
    med_name = pred["medicine_name"]
    unit = pred["unit_of_measurement"]
    avail = pred["available_stock"]
    phys = pred["physical_stock"]
    resv = pred["reserved_stock"]
    adc = pred["average_daily_consumption"]
    days_rem = pred["days_remaining"]
    safety = pred["safety_stock"]
    rop = pred["reorder_point"]

    # 1. Why shortage predicted & affected facility
    if avail == 0:
        shortage_summary = (
            f"{fac_name} currently has 0 available {unit} of {med_name} (active stockout). "
            f"With average consumption of {adc:.2f} {unit}/day, urgent replenishment is required."
        )
    elif adc <= 0:
        shortage_summary = (
            f"{fac_name} holds {avail} available {unit} of {med_name} with zero recent daily consumption "
            f"recorded. Stockout risk is currently low."
        )
    else:
        shortage_summary = (
            f"{fac_name} is predicted to run out of {med_name} within {days_rem:.1f} days "
            f"(expected stockout: {pred['expected_stockout_date']}). Only {avail} available {unit} remain "
            f"(Physical: {phys}, Reserved: {resv}) against a daily consumption rate of {adc:.2f} {unit}/day "
            f"and safety stock threshold of {safety} {unit}."
        )

    # 2. Root cause
    causes = []
    if avail <= safety:
        causes.append(f"available inventory ({avail}) has fallen below safety stock ({safety})")
    if avail <= rop:
        causes.append(f"current stock is below the reorder point ({rop} {unit} for {pred['supplier_lead_time_days']}d lead time)")
    if pred["trend_direction"] == "INCREASING":
        causes.append("recent consumption exhibits an upward demand trend")
    if resv > 0:
        causes.append(f"{resv} {unit} are reserved for pending allocations and excluded from available stock")
    if not causes:
        causes.append("inventory remains above reorder thresholds under current consumption")
    root_cause = "Risk factors: " + "; ".join(causes) + "."

    # 3. Alternative facilities
    peer_summaries = []
    for p in peers:
        peer_summaries.append(
            f"{p['facility_name']} holds {p['available_stock']} available {unit} "
            f"(safety stock: {p['safety_stock']}, ADC: {p['average_daily_consumption']:.2f}/day)"
        )
    alternatives_text = (
        "Peer network holdings: " + "; ".join(peer_summaries) + "."
        if peer_summaries
        else "No other active facilities hold this medicine."
    )

    # 4. Redistribution feasibility
    if redist:
        bs = redist["best_source"]
        redist_text = (
            f"{bs['source_facility_name']} holds {bs['source_available_stock']} available {unit}, "
            f"but only {bs['transferable_surplus']} {unit} are eligible for transfer after protecting "
            f"its safety stock ({bs['source_safety_stock']} {unit}) and transit demand "
            f"({bs['source_demand_during_transfer']} {unit} over {bs['transport_time_days']}d transit). "
            f"A transfer of {bs['recommended_quantity']} {unit} (Batch {bs['recommended_batch_number']}, "
            f"expires {bs['recommended_batch_expiry']}) is recommended, subject to authorization."
        )
        if bs["arrives_before_shortage"]:
            redist_text += (
                f" Transit ({bs['transport_time_days']}d) arrives before the projected shortage "
                f"and extends {fac_name}'s runway to {bs['post_transfer_destination_days']} days."
            )
        else:
            redist_text += (
                f" Note: Transit ({bs['transport_time_days']}d) exceeds remaining days ({days_rem}), "
                f"so redistribution alone will not prevent the initial gap."
            )
    else:
        redist_text = (
            f"No peer facility currently has eligible non-expired surplus above safety stock "
            f"and transit consumption requirements for {med_name}."
        )

    # 5. Procurement necessity
    if proc:
        if proc["decision_type"] == "REDISTRIBUTION_SUFFICIENT":
            proc_text = (
                f"External procurement is not immediately required because timely redistribution "
                f"of {proc['redistributable_quantity']} {unit} restores stock above the reorder point ({rop})."
            )
        else:
            proc_text = (
                f"Procurement of {proc['recommended_purchase_quantity']} {unit} "
                f"(estimated cost ${proc['estimated_cost']:.2f}, supplier lead time {proc['supplier_lead_time_days']}d, "
                f"suggested reorder date {proc['suggested_reorder_date']}) is recommended after accounting for "
                f"{proc['open_po_quantity']} open PO units and {proc['redistributable_quantity']} redistributable units."
            )
    else:
        proc_text = "No new purchase order is required at this time."

    # 6. Recommended action
    if redist and proc and proc["recommended_purchase_quantity"] > 0 and proc["decision_type"] == "HYBRID_REDISTRIBUTION_AND_PROCUREMENT":
        recommended_action = (
            f"1) Submit & approve redistribution of {redist['best_source']['recommended_quantity']} {unit} "
            f"from {redist['best_source']['source_facility_code']} immediately; "
            f"2) Issue Purchase Order for {proc['recommended_purchase_quantity']} {unit} to bridge long-term cycle demand."
        )
    elif redist:
        recommended_action = (
            f"Recommend initiating a transfer of {redist['best_source']['recommended_quantity']} {unit} "
            f"from {redist['best_source']['source_facility_name']} to {fac_name}, subject to Admin authorization."
        )
    elif proc and proc["recommended_purchase_quantity"] > 0:
        recommended_action = (
            f"Create and approve a Purchase Order for {proc['recommended_purchase_quantity']} {unit} "
            f"(${proc['estimated_cost']:.2f}) with {proc['suggested_supplier_name']}."
        )
    else:
        recommended_action = "Continue routine FEFO dispensing and daily consumption monitoring."

    # 7. Limitations & risks
    limitations = []
    if pred["data_sufficiency"] != "SUFFICIENT":
        limitations.append(f"Historical data is {pred['data_sufficiency'].lower()} ({pred['history_days']} days observed).")
    expiring_soon = [b for b in batches if 0 <= b["days_remaining"] <= 30]
    if expiring_soon:
        limitations.append(f"{len(expiring_soon)} batch(es) at {fac_name} expire within 30 days; enforce strict FEFO.")
    expired = [b for b in batches if b["days_remaining"] < 0]
    if expired:
        limitations.append(f"{len(expired)} expired batch(es) quarantined and excluded from usable supply.")
    if not limitations:
        limitations.append("All calculations assume stable clinical demand and normal road transit times.")

    calculation_breakdown = [
        {"label": "Available Stock Formula", "formula": f"Physical ({phys}) - Reserved ({resv})", "value": f"{avail} {unit}"},
        {"label": "Average Daily Consumption (ADC)", "formula": f"Weighted 30d MA/WMA/SES ({pred['forecast_method']})", "value": f"{adc:.2f} {unit}/day"},
        {"label": "Estimated Days Remaining", "formula": f"{avail} / {adc:.2f}" if adc > 0 else "Zero consumption guard", "value": f"{days_rem:.1f} days" if days_rem is not None else "N/A"},
        {"label": "Reorder Point", "formula": f"({adc:.2f} x {pred['supplier_lead_time_days']}d lead) + {safety} safety", "value": f"{rop} {unit}"},
    ]
    if redist:
        bs = redist["best_source"]
        calculation_breakdown.append({
            "label": f"Transferable Surplus ({bs['source_facility_code']})",
            "formula": f"Avail ({bs['source_available_stock']}) - Safety ({bs['source_safety_stock']}) - Transit Demand ({bs['source_adc']:.2f} x {bs['transport_time_days']}d)",
            "value": f"{bs['transferable_surplus']} {unit} eligible",
        })

    narrative = f"{shortage_summary} {redist_text} {proc_text}"
    if question:
        narrative = f"Regarding your query (\"{question}\"): {narrative}"

    return {
        "engine_mode": "deterministic-clinical-engine",
        "severity": pred["risk_category"],
        "facility_id": pred["facility_id"],
        "facility_name": fac_name,
        "medicine_id": pred["medicine_id"],
        "medicine_name": med_name,
        "narrative": narrative,
        "sections": {
            "why_predicted": shortage_summary,
            "affected_facility": fac_name,
            "root_cause": root_cause,
            "alternative_facilities": alternatives_text,
            "redistribution_feasibility": redist_text,
            "procurement_necessity": proc_text,
            "recommended_action": recommended_action,
            "limitations_and_risks": " ".join(limitations),
        },
        "calculation_breakdown": calculation_breakdown,
        "facts": {
            "available_stock": avail,
            "adc": adc,
            "days_remaining": days_rem,
            "safety_stock": safety,
            "reorder_point": rop,
            "recommended_transfer_qty": redist["best_source"]["recommended_quantity"] if redist else 0,
            "recommended_source_facility": redist["best_source"]["source_facility_name"] if redist else None,
            "recommended_procurement_qty": proc["recommended_purchase_quantity"] if proc else 0,
        },
    }


async def generate_ai_explanation(
    snapshot: Dict[str, Any],
    predictions: List[Dict[str, Any]],
    redist_recs: List[Dict[str, Any]],
    proc_recs: List[Dict[str, Any]],
    expiry_data: Dict[str, Any],
    facility_id: str,
    medicine_id: str,
    question: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate structured, number-verified natural language decision intelligence.
    Uses configured LLM API if available, otherwise falls back cleanly to deterministic generator.
    """
    facts = _build_facts_bundle(
        snapshot, predictions, redist_recs, proc_recs, expiry_data, facility_id, medicine_id
    )
    base = _deterministic_explanation(facts, question)
    settings = get_settings()

    api_key = settings.llm_api_key.strip()
    if not api_key:
        return base

    # Optional external LLM narrative polishing strictly constrained to calculated facts
    try:
        system_msg = (
            "You are MediStock AI's healthcare supply-chain advisor. "
            "Write a concise, authoritative clinical explanation using ONLY the exact calculated numbers provided. "
            "Never invent quantities, dates, or confidence percentages. Do not approve transfers or modify stock."
        )
        user_msg = (
            f"Question: {question or 'Explain the supply risk and optimal action.'}\n"
            f"Verified System Calculations:\n{base['sections']}\n"
            f"Math Breakdown: {base['calculation_breakdown']}\n"
            "Provide a clear 4-6 sentence executive explanation."
        )
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": settings.llm_model,
                    "messages": [
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": user_msg},
                    ],
                    "temperature": 0.2,
                    "max_tokens": 350,
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                llm_text = data["choices"][0]["message"]["content"].strip()
                if llm_text:
                    base["narrative"] = llm_text
                    base["engine_mode"] = f"llm-grounded ({settings.llm_model})"
    except Exception:
        # Seamless fallback to deterministic explanation
        pass

    return base

