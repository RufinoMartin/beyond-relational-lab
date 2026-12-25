"""Rule identifiers and display metadata shared by evaluators and the evidence projection."""

RULE_ORDER = [
    "R-AVAIL",
    "R-PART",
    "R-PLANT",
    "R-PROOF",
    "R-DATES",
    "R-CAPACITY",
    "R-DELIVERY",
]

RULE_DEFINITIONS = {
    "R-AVAIL": {
        "rule_id": "R-AVAIL",
        "condition": "availability",
        "description": "Candidate site must explicitly be available to deliver.",
        "operator": "site_available == true",
        "unit": "boolean",
    },
    "R-PART": {
        "rule_id": "R-PART",
        "condition": "approval_part",
        "description": "Approval scope must cover the required component part.",
        "operator": "approval.part_id == route.component_part_id",
        "unit": "part_id",
    },
    "R-PLANT": {
        "rule_id": "R-PLANT",
        "condition": "approval_destination",
        "description": "Approval scope must cover the destination plant.",
        "operator": "approval.plant_id == route.destination_plant_id",
        "unit": "site_id",
    },
    "R-PROOF": {
        "rule_id": "R-PROOF",
        "condition": "approval_proof",
        "description": "Approval must have a supporting document and must not be disputed by a same-authority denial.",
        "operator": "supporting_document exists AND NOT disputed",
        "unit": "boolean",
    },
    "R-DATES": {
        "rule_id": "R-DATES",
        "condition": "approval_dates",
        "description": "Approval validity must cover the decision date; through-delivery policy also requires coverage of the promised delivery date.",
        "operator": "start <= as_of < end; through_delivery also start <= promised_date < end",
        "unit": "date",
    },
    "R-CAPACITY": {
        "rule_id": "R-CAPACITY",
        "condition": "capacity",
        "description": "Confirmed capacity must meet or exceed the order requirement.",
        "operator": "confirmed_units >= required_units",
        "unit": "units",
    },
    "R-DELIVERY": {
        "rule_id": "R-DELIVERY",
        "condition": "delivery",
        "description": "Promised delivery date must be on or before the order due date.",
        "operator": "promised_date <= due_date",
        "unit": "date",
    },
    "R-COVERAGE": {
        "rule_id": "R-COVERAGE",
        "condition": "coverage",
        "description": "Coverage partition over proven, unresolved and register completeness inputs.",
        "operator": "any_pass -> covered; else any_unknown or incomplete register -> unknown; else at_risk",
        "unit": "verdict",
    },
}
