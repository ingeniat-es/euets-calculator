"""EU ETS Allocation Engine — allowance calculation methods."""
from __future__ import annotations
from decimal import Decimal

from euets_calculator.engines.ets_engine import get_phase_in_factor

# MODELING ASSUMPTIONS (audit note): EU ETS does not define "free" or "market"
# maritime allocation ratios of these magnitudes; these are internal planning
# parameters, NOT regulatory values.
FREE_ALLOWANCE_RATIO = Decimal("0.85")
MARKET_ALLOWANCE_RATIO = Decimal("0.95")


class AllocationEngine:
    """Calculates EU ETS allowance allocations by method.

    IMPORTANT: the "free" and "market" allocation methods use
    FREE_ALLOWANCE_RATIO (0.85) and MARKET_ALLOWANCE_RATIO (0.95)
    respectively -- these are internal PLANNING PARAMETERS, not values
    defined anywhere in EU ETS maritime regulation. EU ETS does not
    define "free" or "market" maritime allocation ratios; shipping
    companies purchase/surrender allowances directly, there is no
    free-allocation mechanism analogous to stationary installations under
    the ETS. Treat results from these two methods as planning scenarios,
    not regulatory allocations -- see the module-level comment above
    FREE_ALLOWANCE_RATIO/MARKET_ALLOWANCE_RATIO for the full note.
    """

    def calculate_allocation(
        self,
        total_allowances: Decimal,
        method: str,
        year: int,
        coverage_factor: Decimal | None = None,
    ) -> Decimal:
        if total_allowances < 0:
            raise ValueError("total_allowances cannot be negative")
        
        allowed_methods = ("linear", "free", "market")
        if method not in allowed_methods:
            raise ValueError(f"Invalid allocation method: {method}. Must be one of {allowed_methods}")
        
        # Official EU ETS maritime phase-in (shared with the ETS engine;
        # raises for years before 2024).
        phase_in = get_phase_in_factor(year)

        cf = coverage_factor if coverage_factor is not None else Decimal("1.0")
        
        if method == "linear":
            return (total_allowances * phase_in * cf).quantize(Decimal("0.0001"))
        elif method == "free":
            return (total_allowances * phase_in * cf * FREE_ALLOWANCE_RATIO).quantize(Decimal("0.0001"))
        elif method == "market":
            return (total_allowances * phase_in * cf * MARKET_ALLOWANCE_RATIO).quantize(Decimal("0.0001"))
        
        return Decimal("0")


class CharterpartyAllocationEngine:
    """Allocates EU ETS and FuelEU costs to charterparties."""

    def allocate_ets(
        self,
        ets_result,
        cp_type: str,
        clause_type: str,
        charter_start_date,
        charter_end_date,
        off_hire_days: int = 0,
        db_value: float | None = None,
        custom_clause: dict | None = None,
        eua_price: Decimal | None = None,
    ) -> "AllocationResult":
        from euets_calculator.schemas.allocation import AllocationResult
        if eua_price is None:
            eua_price = ets_result.eua_price_eur_per_tCO2
        # BAREBOAT: the bareboat charterer is deemed owner/operator and
        # bears 100% of the EU ETS cost, regardless of clause (audit fix —
        # cp_type was previously accepted but ignored).
        if cp_type == "BAREBOAT":
            return self._allocate_bareboat(ets_result, eua_price)
        elif clause_type == "BIMCO_SHORTNM":
            return self._allocate_shortnm(ets_result, charter_start_date, charter_end_date, off_hire_days, eua_price)
        elif clause_type == "BIMCO_SHIPMAN":
            return self._allocate_shipman(ets_result, db_value, eua_price)
        elif clause_type == "CUSTOM":
            return self._allocate_custom(ets_result, custom_clause, eua_price)
        else:
            return self._allocate_none(ets_result)

    def _allocate_shortnm(self, ets_result, start, end, off_hire_days, eua_price):
        from euets_calculator.schemas.allocation import AllocationResult
        import hashlib
        import json
        from datetime import datetime, timezone
        total_days = (end - start).days + 1
        charterer_days = max(0, total_days - off_hire_days)
        charterer_pct = Decimal(charterer_days) / Decimal(total_days) if total_days > 0 else Decimal("0")
        owner_pct = Decimal("1") - charterer_pct
        charterer_tCO2 = (ets_result.emissions_tCO2 * charterer_pct).quantize(Decimal("0.0001"))
        owner_tCO2 = (ets_result.emissions_tCO2 * owner_pct).quantize(Decimal("0.0001"))
        charterer_cost = (charterer_tCO2 * eua_price).quantize(Decimal("0.01"))
        owner_cost = (owner_tCO2 * eua_price).quantize(Decimal("0.01"))
        inp_hash = hashlib.sha256(json.dumps({
            "clause": "BIMCO_SHORTNM", "total_days": total_days,
            "off_hire_days": off_hire_days, "emissions_tCO2": str(ets_result.emissions_tCO2)
        }, sort_keys=True).encode()).hexdigest()
        return AllocationResult(
            charterer_share_tCO2=charterer_tCO2, charterer_cost_eur=charterer_cost,
            owner_share_tCO2=owner_tCO2, owner_cost_eur=owner_cost,
            charterer_days=charterer_days, total_days=total_days,
            charterer_pct=charterer_pct.quantize(Decimal("0.0001")),
            clause_type="BIMCO_SHORTNM", input_hash=inp_hash,
            computed_at=datetime.now(timezone.utc),
        )

    def _allocate_bareboat(self, ets_result, eua_price):
        from euets_calculator.schemas.allocation import AllocationResult
        import hashlib
        import json
        from datetime import datetime, timezone
        inp_hash = hashlib.sha256(json.dumps({
            "clause": "BAREBOAT", "emissions_tCO2": str(ets_result.emissions_tCO2)
        }, sort_keys=True).encode()).hexdigest()
        return AllocationResult(
            charterer_share_tCO2=ets_result.emissions_tCO2,
            charterer_cost_eur=ets_result.computed_cost_eur,
            owner_share_tCO2=Decimal("0"), owner_cost_eur=Decimal("0.01") * 0,
            charterer_days=0, total_days=0,
            charterer_pct=Decimal("1"), clause_type="BAREBOAT",
            input_hash=inp_hash, computed_at=datetime.now(timezone.utc),
        )

    def _allocate_shipman(self, ets_result, db_value, eua_price):
        # db_value defaults to 1.0 (charterer bears 100%) when unspecified —
        # documented assumption; the clause's DB value should be supplied for
        # accurate splits.
        from euets_calculator.schemas.allocation import AllocationResult
        import hashlib
        import json
        from datetime import datetime, timezone
        db = Decimal(str(db_value if db_value is not None else 1.0))
        if not (Decimal("0") <= db <= Decimal("1")):
            raise ValueError(f"db_value must be between 0 and 1, got {db}")
        charterer_pct = db
        owner_pct = Decimal("1") - db
        charterer_tCO2 = (ets_result.emissions_tCO2 * charterer_pct).quantize(Decimal("0.0001"))
        owner_tCO2 = (ets_result.emissions_tCO2 * owner_pct).quantize(Decimal("0.0001"))
        charterer_cost = (charterer_tCO2 * eua_price).quantize(Decimal("0.01"))
        owner_cost = (owner_tCO2 * eua_price).quantize(Decimal("0.01"))
        inp_hash = hashlib.sha256(json.dumps({
            "clause": "BIMCO_SHIPMAN", "db": str(db),
            "emissions_tCO2": str(ets_result.emissions_tCO2)
        }, sort_keys=True).encode()).hexdigest()
        return AllocationResult(
            charterer_share_tCO2=charterer_tCO2, charterer_cost_eur=charterer_cost,
            owner_share_tCO2=owner_tCO2, owner_cost_eur=owner_cost,
            charterer_days=0, total_days=0,
            charterer_pct=charterer_pct.quantize(Decimal("0.0001")),
            clause_type="BIMCO_SHIPMAN", input_hash=inp_hash,
            computed_at=datetime.now(timezone.utc),
        )

    def _allocate_custom(self, ets_result, custom_clause, eua_price):
        from euets_calculator.schemas.allocation import AllocationResult
        import hashlib
        import json
        from datetime import datetime, timezone
        if custom_clause is None:
            return self._allocate_none(ets_result)
        charterer_pct = Decimal(str(custom_clause.get("charterer_pct", "0")))
        # Fix (audit): previously owner defaulted to 1.0, so specifying only
        # charterer_pct double-counted emissions (e.g. 50% + 100%). Owner now
        # defaults to the remainder; if both are given they must sum to 1.
        if "owner_pct" in custom_clause:
            owner_pct = Decimal(str(custom_clause["owner_pct"]))
            if charterer_pct + owner_pct > Decimal("1") + Decimal("0.0001"):
                raise ValueError(
                    f"custom_clause shares must sum to <= 1, got "
                    f"charterer={charterer_pct} + owner={owner_pct}"
                )
        else:
            owner_pct = Decimal("1") - charterer_pct
        charterer_tCO2 = (ets_result.emissions_tCO2 * charterer_pct).quantize(Decimal("0.0001"))
        owner_tCO2 = (ets_result.emissions_tCO2 * owner_pct).quantize(Decimal("0.0001"))
        charterer_cost = (charterer_tCO2 * eua_price).quantize(Decimal("0.01"))
        owner_cost = (owner_tCO2 * eua_price).quantize(Decimal("0.01"))
        inp_hash = hashlib.sha256(json.dumps({
            "clause": "CUSTOM", "custom": str(custom_clause),
            "emissions_tCO2": str(ets_result.emissions_tCO2)
        }, sort_keys=True).encode()).hexdigest()
        return AllocationResult(
            charterer_share_tCO2=charterer_tCO2, charterer_cost_eur=charterer_cost,
            owner_share_tCO2=owner_tCO2, owner_cost_eur=owner_cost,
            charterer_days=0, total_days=0,
            charterer_pct=charterer_pct.quantize(Decimal("0.0001")),
            clause_type="CUSTOM", input_hash=inp_hash,
            computed_at=datetime.now(timezone.utc),
        )

    def _allocate_none(self, ets_result):
        from euets_calculator.schemas.allocation import AllocationResult
        import hashlib
        import json
        from datetime import datetime, timezone
        inp_hash = hashlib.sha256(json.dumps({
            "clause": "NONE", "emissions_tCO2": str(ets_result.emissions_tCO2)
        }, sort_keys=True).encode()).hexdigest()
        return AllocationResult(
            charterer_share_tCO2=Decimal("0"), charterer_cost_eur=Decimal("0"),
            owner_share_tCO2=ets_result.emissions_tCO2, owner_cost_eur=ets_result.computed_cost_eur,
            charterer_days=0, total_days=0,
            charterer_pct=Decimal("0"), clause_type="NONE",
            input_hash=inp_hash, computed_at=datetime.now(timezone.utc),
        )
