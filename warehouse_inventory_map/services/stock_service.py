from collections import defaultdict

from odoo import models


class WarehouseMapStockService(models.AbstractModel):
    _name = "warehouse.map.stock.service"
    _description = "Warehouse Map Stock Aggregation Service"

    def aggregate(self, locations):
        result = {
            location.id: {"product_count": 0, "qty_on_hand": 0.0, "qty_reserved": 0.0, "qty_available": 0.0}
            for location in locations
        }
        if not locations:
            return result

        descendants = self.env["stock.location"].search([
            ("id", "child_of", locations.ids),
            ("usage", "=", "internal"),
        ])
        if not descendants:
            return result

        groups = self.env["stock.quant"]._read_group(
            [("location_id", "in", descendants.ids)],
            ["location_id", "product_id"],
            ["quantity:sum", "reserved_quantity:sum", "available_quantity:sum"],
        )
        products_by_node = defaultdict(set)
        requested = set(locations.ids)
        ancestors_by_location = {}
        for location in descendants:
            path_ids = {int(value) for value in (location.parent_path or "").split("/") if value}
            ancestors_by_location[location.id] = path_ids & requested

        for quant_location, product, quantity, reserved, available in groups:
            for node_id in ancestors_by_location.get(quant_location.id, set()):
                products_by_node[node_id].add(product.id)
                result[node_id]["qty_on_hand"] += quantity
                result[node_id]["qty_reserved"] += reserved
                result[node_id]["qty_available"] += available
        for node_id, product_ids in products_by_node.items():
            result[node_id]["product_count"] = len(product_ids)
        return result

