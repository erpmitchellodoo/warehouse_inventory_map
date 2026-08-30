from odoo import _, fields, models
from odoo.exceptions import AccessError

from odoo.addons.warehouse_inventory_map.models.stock_location import MAP_CATEGORIES


class WarehouseMapLocationCreateWizard(models.TransientModel):
    _name = "warehouse.map.location.create.wizard"
    _description = "Create Warehouse Map Child Location"

    name = fields.Char(required=True)
    parent_location_id = fields.Many2one("stock.location", required=True, domain="[('usage', 'in', ('view', 'internal'))]")
    map_location_code = fields.Char(string="Location Code")
    usage = fields.Selection(
        selection=lambda self: self.env["stock.location"]._fields["usage"].selection,
        required=True,
        default="internal",
    )
    map_category = fields.Selection(MAP_CATEGORIES, required=True, default="other")
    capacity_qty = fields.Float(string="Quantity Capacity", digits="Product Unit")
    capacity_weight = fields.Float(string="Weight Capacity")
    capacity_volume = fields.Float(string="Volume Capacity")
    barcode = fields.Char()

    def action_create_location(self):
        self.ensure_one()
        if not self.env.user.has_group("warehouse_inventory_map.group_warehouse_map_manager"):
            raise AccessError(_("Only Warehouse Map Managers can create child locations."))
        self.parent_location_id.check_access_rights("write")
        self.parent_location_id.check_access_rule("write")
        location = self.env["stock.location"].create({
            "name": self.name,
            "location_id": self.parent_location_id.id,
            "company_id": self.parent_location_id.company_id.id,
            "usage": self.usage,
            "map_location_code": self.map_location_code,
            "map_category": self.map_category,
            "capacity_qty": self.capacity_qty,
            "capacity_weight": self.capacity_weight,
            "capacity_volume": self.capacity_volume,
            "barcode": self.barcode,
        })
        return {"type": "ir.actions.act_window_close", "infos": {"location_id": location.id}}
