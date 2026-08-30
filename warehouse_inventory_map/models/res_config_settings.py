from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    warehouse_map_capacity_enabled = fields.Boolean(related="company_id.warehouse_map_capacity_enabled", readonly=False)
    warehouse_map_warning_percentage = fields.Float(related="company_id.warehouse_map_warning_percentage", readonly=False)
    warehouse_map_critical_percentage = fields.Float(related="company_id.warehouse_map_critical_percentage", readonly=False)
    warehouse_map_default_view = fields.Selection(related="company_id.warehouse_map_default_view", readonly=False)
    warehouse_map_show_reserved = fields.Boolean(related="company_id.warehouse_map_show_reserved", readonly=False)
    warehouse_map_show_movements = fields.Boolean(related="company_id.warehouse_map_show_movements", readonly=False)
    warehouse_map_show_inventory_value = fields.Boolean(related="company_id.warehouse_map_show_inventory_value", readonly=False)

