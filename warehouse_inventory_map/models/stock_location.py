from odoo import api, fields, models


MAP_CATEGORIES = [
    ("receiving", "Receiving"),
    ("storage", "Storage"),
    ("zone", "Zone"),
    ("rack", "Rack"),
    ("shelf", "Shelf"),
    ("bin", "Bin"),
    ("picking", "Picking"),
    ("packing", "Packing"),
    ("quality", "Quality"),
    ("dispatch", "Dispatch"),
    ("returns", "Returns"),
    ("cold_storage", "Cold Storage"),
    ("hazardous", "Hazardous"),
    ("other", "Other"),
]


class StockLocation(models.Model):
    _inherit = "stock.location"

    map_location_code = fields.Char(string="Map Location Code", index="trigram")
    map_sequence = fields.Integer(string="Map Sequence", default=10)
    map_category = fields.Selection(MAP_CATEGORIES, string="Map Category", default="other", index=True)
    capacity_qty = fields.Float(string="Quantity Capacity", digits="Product Unit")
    capacity_weight = fields.Float(string="Weight Capacity")
    capacity_volume = fields.Float(string="Volume Capacity")
    map_notes = fields.Text(string="Warehouse Map Notes")

    @api.model
    def get_warehouse_map_bootstrap(self, company_id=False, warehouse_id=False):
        return self.env["warehouse.map.hierarchy.service"].get_bootstrap(company_id, warehouse_id)

    @api.model
    def get_warehouse_map_children(self, warehouse_id, parent_id=False, mode="structure"):
        return self.env["warehouse.map.hierarchy.service"].get_children(warehouse_id, parent_id, mode)

    @api.model
    def get_warehouse_map_tree(self, warehouse_id, mode="structure", limit=2000):
        return self.env["warehouse.map.hierarchy.service"].get_tree(warehouse_id, mode, limit)

    @api.model
    def get_warehouse_map_detail(self, warehouse_id, location_id):
        return self.env["warehouse.map.hierarchy.service"].get_detail(warehouse_id, location_id)

    @api.model
    def search_warehouse_map_locations(self, warehouse_id, query, limit=30):
        return self.env["warehouse.map.hierarchy.service"].search_locations(warehouse_id, query, limit)

    @api.model
    def reparent_warehouse_map_location(self, location_id, destination_id, confirmed=False):
        return self.env["warehouse.map.hierarchy.service"].reparent(location_id, destination_id, confirmed)

    @api.model
    def get_warehouse_map_action(self, action_name, warehouse_id, location_id):
        return self.env["warehouse.map.hierarchy.service"].get_action(action_name, warehouse_id, location_id)
