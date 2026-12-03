"""
What this file does:
Implements the lead scoring algorithm for VoiceLead according to PRD Section 9.
Calculates a numerical score (0-100) and qualification label (hot, warm, cold)
based on timeline, quantity, budget, company, and callback interest.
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
    Computes lead score (0-100) and qualification label (hot, warm, cold).

    Scoring criteria from PRD Section 9:
    - Timeline within 1 month: +40. Within 3 months: +25. Later / unknown: +5.
    - Quantity 2 or more: +20. 1 unit: +10.
    - Budget shared: +20.
    - Company name given: +10.
    - Asked for callback / clear interest: +10.

    Labels:
    - Hot: 70+
    - Warm: 40-69
    - Cold: below 40
    """
    score = 0

    # 1. Timeline scoring (English + Hindi/Hinglish)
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

    # 2. Quantity scoring
    qty_num = 0
    if quantity is not None:
        try:
            # Extract first number found if string
            import re
            nums = re.findall(r"\d+", str(quantity))
            if nums:
                qty_num = int(nums[0])
            elif "more" in str(quantity).lower() or "several" in str(quantity).lower() or "bulk" in str(quantity).lower():
                qty_num = 5
        except Exception:
            qty_num = 0

    if qty_num >= 2:
        score += 20
    elif qty_num == 1:
        score += 10

    # 3. Budget shared
    b_str = str(budget_range or "").strip()
    if b_str and b_str.lower() not in ["none", "skip", "no", "not specified", "unknown"]:
        score += 20

    # 4. Company name provided
    c_str = str(company or "").strip()
    if c_str and c_str.lower() not in ["none", "skip", "no", "unknown", "personal"]:
        score += 10

    # 5. Asked for callback / clear interest
    if asked_callback:
        score += 10

    # Bound score between 0 and 100
    score = max(0, min(100, score))

    # Determine qualification label
    if score >= 70:
        label = "hot"
    elif score >= 40:
        label = "warm"
    else:
        label = "cold"

    return score, label
