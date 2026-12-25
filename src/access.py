"""Visibility-first access projection shared by all methods."""


def denied_projection():
    return {"access": "denied"}


def is_authorized(state, order_id=None):
    ctx = state.get("context", {})
    viewer_id = ctx.get("viewer_id")
    order = order_id if order_id is not None else ctx.get("order_id")
    for row in state.get("viewer_access", []):
        if row.get("viewer_id") == viewer_id and row.get("order_id") == order:
            return row.get("access") == "allow"
    return False
