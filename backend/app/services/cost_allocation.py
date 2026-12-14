"""Transport cost allocation (coordination estimate only, not a vehicle booking).

Individual Contribution = (Total Transport Cost x Farmer Load) / Total Group Load
Rounded to paise; the rounding remainder is assigned to the largest load so the
contributions always sum exactly to the total cost.
"""
from decimal import ROUND_HALF_UP, Decimal

PAISE = Decimal("0.01")


def allocate_costs(total_cost, loads: dict) -> dict:
    """loads: {member_key: load}. Returns {member_key: Decimal contribution}."""
    total_cost = Decimal(str(total_cost))
    loads = {k: Decimal(str(v)) for k, v in loads.items()}
    total_load = sum(loads.values(), Decimal("0"))
    if not loads or total_load <= 0:
        return {k: Decimal("0.00") for k in loads}
    shares = {
        k: (total_cost * v / total_load).quantize(PAISE, rounding=ROUND_HALF_UP)
        for k, v in loads.items()
    }
    remainder = total_cost.quantize(PAISE) - sum(shares.values(), Decimal("0"))
    if remainder != 0:
        largest = max(loads, key=lambda k: loads[k])
        shares[largest] += remainder
    return shares
