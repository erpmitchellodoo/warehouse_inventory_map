from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = "res.company"

    warehouse_map_capacity_enabled = fields.Boolean(string="Enable Capacity Management", default=True)
    warehouse_map_warning_percentage = fields.Float(string="Capacity Warning Percentage", default=80.0)
    warehouse_map_critical_percentage = fields.Float(string="Capacity Critical Percentage", default=95.0)
    warehouse_map_default_view = fields.Selection(
        [
            ("structure", "Structure"),
            ("stock", "Stock"),
            ("capacity", "Capacity"),
            ("movement", "Movement"),
        ],
        string="Default Warehouse Map View",
        default="structure",
        required=True,
    )
    warehouse_map_show_reserved = fields.Boolean(string="Show Reserved Quantity", default=True)
    warehouse_map_show_movements = fields.Boolean(string="Show Incoming/Outgoing", default=True)
    warehouse_map_show_inventory_value = fields.Boolean(string="Show Inventory Value", default=False)

    @api.constrains("warehouse_map_warning_percentage", "warehouse_map_critical_percentage")
    def _check_warehouse_map_thresholds(self):
        for company in self:
            warning = company.warehouse_map_warning_percentage
            critical = company.warehouse_map_critical_percentage
            if not 0 <= warning < critical <= 100:
                raise ValidationError(
                    self.env._("Capacity thresholds must satisfy 0 ≤ warning < critical ≤ 100.")
                )

