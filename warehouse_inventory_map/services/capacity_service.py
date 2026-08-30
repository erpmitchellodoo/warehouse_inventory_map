from odoo import models


class WarehouseMapCapacityService(models.AbstractModel):
    _name = "warehouse.map.capacity.service"
    _description = "Warehouse Map Capacity Service"

    def enrich(self, location, stock_values):
        capacity = location.capacity_qty
        used = stock_values["qty_on_hand"]
        if capacity <= 0:
            return {
                "capacity_configured": False,
                "capacity_qty": capacity,
                "capacity_used": used,
                "capacity_free": False,
                "capacity_percent": False,
                "capacity_status": "not_configured",
                "capacity_status_label": self.env._("Capacity Not Configured"),
            }
        percent = max(0.0, used / capacity * 100.0)
        company = location.company_id or self.env.company
        warning = company.warehouse_map_warning_percentage
        critical = company.warehouse_map_critical_percentage
        if percent >= critical:
            status, label = "critical", self.env._("Critical")
        elif percent >= warning:
            status, label = "high", self.env._("High")
        elif percent >= 50:
            status, label = "normal", self.env._("Normal")
        else:
            status, label = "low", self.env._("Low")
        return {
            "capacity_configured": True,
            "capacity_qty": capacity,
            "capacity_used": used,
            "capacity_free": capacity - used,
            "capacity_percent": percent,
            "capacity_status": status,
            "capacity_status_label": label,
        }

