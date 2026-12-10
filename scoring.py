"""
==============================================================================
FILE: scoring.py — Rule-Based Lead Scoring (0 to 100)
==============================================================================
What this file does (in simple English):
Instead of letting the AI guess a random score, this file calculates a clear,
consistent lead score from 0 to 100 and assigns a label ("hot", "warm", "cold").

Point Breakdown (Total = 100 max):
- Timeline:  +40 (within 1 month / urgent) | +25 (2-3 months) | +5 (later/unknown)
- Quantity:  +20 (2 or more units) | +10 (1 unit)
- Budget:    +20 (caller shared a budget)
- Company:   +10 (caller shared company name)
- Callback:  +10 (caller asked for callback / showed clear interest)

Labels:
- 70 to 100 -> "hot"  (ready to buy soon)
- 40 to 69  -> "warm" (interested, medium timeline)
- 0 to 39   -> "cold" (early research or not interested)
==============================================================================
"""

from typing import Optional, Tuple


def score_lead(
    timeline: Optional[str] = None,
    quantity: Optional[int | str] = None,
    budget_range: Optional[str] = None,
    company: Optional[str] = None,
    asked_callback: bool = False,
) -> Tuple[int, str]:
    """
    Computes a deterministic lead score (0-100) and qualification label ('hot', 'warm', 'cold').
    Supports English, Hindi, and Hinglish keywords.
    """
    score = 0

    # 1. Timeline scoring: faster purchase = higher points
    t_str = str(timeline or "").lower()
    if any(k in t_str for k in [
        "immediate", "urgent", "1 month", "one month", "asap", "this week", "within a month",
        "आज", "तत्काल", "तुरंत", "अभी", "इसी हफ्ते", "1 महीन", "एक महीन",
        "turant", "tatkal", "aaj", "abhi",
    ]):
        score += 40
    elif any(k in t_str for k in [
        "2 month", "3 month", "two month", "three month", "few months", "within 3 months",
        "2 महीन", "3 महीन", "दो महीन", "तीन महीन", "कुछ महीन",
    ]):
        score += 25
    elif t_str.strip():
        score += 5
    else:
        score += 5

    # 2. Quantity scoring: extract the first number from text (e.g. "5 units" -> 5)
    qty_num = 0
    if quantity is not None:
        try:
            import re
            nums = re.findall(r"\d+", str(quantity))
            if nums:
                qty_num = int(nums[0])
            elif "more" in str(quantity).lower() or "several" in str(quantity).lower() or "bulk" in str(quantity).lower():
                qty_num = 5  # Treat words like "bulk" or "several" as >= 2 units
        except Exception:
            qty_num = 0

    if qty_num >= 2:
        score += 20
    elif qty_num == 1:
        score += 10

    # 3. Budget shared: ignore placeholder words like "none" or "skip"
    b_str = str(budget_range or "").strip()
    if b_str and b_str.lower() not in ["none", "skip", "no", "not specified", "unknown"]:
        score += 20

    # 4. Company name provided: business buyers score higher than "personal"
    c_str = str(company or "").strip()
    if c_str and c_str.lower() not in ["none", "skip", "no", "unknown", "personal"]:
        score += 10

    # 5. Caller agreed to callback / showed clear buying interest
    if asked_callback:
        score += 10

    # Keep final score safely clamped between 0 and 100
    score = max(0, min(100, score))

    # Convert numeric score into a clear business label
    if score >= 70:
        label = "hot"
    elif score >= 40:
        label = "warm"
    else:
        label = "cold"

    return score, label
