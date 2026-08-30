from odoo import _, models
from odoo.exceptions import AccessError, UserError, ValidationError


class WarehouseMapHierarchyService(models.AbstractModel):
    _name = "warehouse.map.hierarchy.service"
    _description = "Warehouse Map Hierarchy Service"

    def _company(self, company_id=False):
        company = self.env["res.company"].browse(company_id).exists() if company_id else self.env.company
        if not company or company not in self.env.companies:
            raise AccessError(_("You do not have access to the selected company."))
        return company

    def _warehouse(self, warehouse_id):
        warehouse = self.env["stock.warehouse"].browse(warehouse_id).exists()
        if not warehouse:
            raise UserError(_("The selected warehouse no longer exists."))
        if warehouse.company_id not in self.env.companies:
            raise AccessError(_("You do not have access to the selected warehouse."))
        warehouse.check_access_rights("read")
        warehouse.check_access_rule("read")
        return warehouse

    def _location(self, warehouse, location_id):
        location = self.env["stock.location"].browse(location_id).exists()
        if not location or not location.active or not self.env["stock.location"].search_count([
            ("id", "=", location.id), ("id", "child_of", warehouse.view_location_id.id)
        ]):
            raise UserError(_("The selected location is not part of this warehouse."))
        location.check_access_rights("read")
        location.check_access_rule("read")
        return location

    def get_bootstrap(self, company_id=False, warehouse_id=False):
        company = self._company(company_id)
        warehouses = self.env["stock.warehouse"].search([("company_id", "=", company.id), ("active", "=", True)])
        warehouse = warehouses.filtered(lambda record: record.id == warehouse_id)[:1] or warehouses[:1]
        default_view = company.warehouse_map_default_view
        if (default_view == "capacity" and not company.warehouse_map_capacity_enabled) or (
            default_view == "movement" and not company.warehouse_map_show_movements
        ):
            default_view = "structure"
        settings = {
            "capacity_enabled": company.warehouse_map_capacity_enabled,
            "warning_percentage": company.warehouse_map_warning_percentage,
            "critical_percentage": company.warehouse_map_critical_percentage,
            "default_view": default_view,
            "show_reserved": company.warehouse_map_show_reserved,
            "show_movements": company.warehouse_map_show_movements,
            "show_inventory_value": False,
        }
        return {
            "companies": [{"id": item.id, "name": item.display_name} for item in self.env.companies],
            "company_id": company.id,
            "warehouses": [{"id": item.id, "name": item.display_name, "code": item.code} for item in warehouses],
            "warehouse_id": warehouse.id if warehouse else False,
            "settings": settings,
            "can_manage": self.env.user.has_group("warehouse_inventory_map.group_warehouse_map_manager"),
        }

    def _node_values(self, locations, mode):
        child_groups = self.env["stock.location"]._read_group(
            [("location_id", "in", locations.ids)], ["location_id"], ["__count"]
        ) if locations else []
        child_counts = {location.id: count for location, count in child_groups}
        stock = self.env["warehouse.map.stock.service"].aggregate(locations) if mode in ("stock", "capacity", "movement", "detail") else {}
        movements = self.env["warehouse.map.movement.service"].aggregate_today(locations) if mode in ("movement", "detail") else {}
        capacity_service = self.env["warehouse.map.capacity.service"]
        result = []
        for location in locations.sorted(lambda item: (item.map_sequence, item.complete_name, item.id)):
            values = {
                "id": location.id,
                "name": location.name,
                "complete_name": location.complete_name,
                "code": location.map_location_code or location.barcode or "",
                "barcode": location.barcode or "",
                "category": location.map_category or "other",
                "category_label": dict(location._fields["map_category"].selection).get(location.map_category, _("Other")),
                "usage": location.usage,
                "usage_label": dict(location._fields["usage"].selection).get(location.usage, location.usage),
                "parent_id": location.location_id.id or False,
                "parent_name": location.location_id.display_name or "",
                "child_count": child_counts.get(location.id, 0),
                "active": location.active,
                "node_type": "warehouse" if location.warehouse_view_ids else ("view" if location.usage == "view" else "internal"),
            }
            stock_values = stock.get(location.id, {"product_count": 0, "qty_on_hand": 0.0, "qty_reserved": 0.0, "qty_available": 0.0})
            values.update(stock_values)
            values.update(capacity_service.enrich(location, stock_values))
            values.update({
                "capacity_weight": location.capacity_weight,
                "capacity_volume": location.capacity_volume,
                "notes": location.map_notes or "",
            })
            values.update(movements.get(location.id, {"incoming_today": 0, "outgoing_today": 0, "internal_today": 0}))
            result.append(values)
        return result

    def get_children(self, warehouse_id, parent_id=False, mode="structure"):
        warehouse = self._warehouse(warehouse_id)
        parent = self._location(warehouse, parent_id) if parent_id else warehouse.view_location_id
        children = self.env["stock.location"].search([
            ("location_id", "=", parent.id),
            "|", ("company_id", "=", warehouse.company_id.id), ("company_id", "=", False),
        ])
        if not parent_id:
            return {"root": self._node_values(parent, mode)[0], "children": self._node_values(children, mode)}
        return {"children": self._node_values(children, mode)}

    def get_tree(self, warehouse_id, mode="structure", limit=2000):
        warehouse = self._warehouse(warehouse_id)
        locations = self.env["stock.location"].search(
            [("id", "child_of", warehouse.view_location_id.id)],
            order="parent_path, map_sequence, complete_name, id",
            limit=min(max(limit, 1), 5000) + 1,
        )
        truncated = len(locations) > limit
        locations = locations[:limit]
        return {"nodes": self._node_values(locations, mode), "truncated": truncated, "limit": limit}

    def get_detail(self, warehouse_id, location_id):
        warehouse = self._warehouse(warehouse_id)
        location = self._location(warehouse, location_id)
        return self._node_values(location, "detail")[0]

    def search_locations(self, warehouse_id, query, limit=30):
        warehouse = self._warehouse(warehouse_id)
        query = (query or "").strip()
        if not query:
            return []
        domain = [
            ("id", "child_of", warehouse.view_location_id.id),
            "|", "|", "|",
            ("name", "ilike", query),
            ("complete_name", "ilike", query),
            ("map_location_code", "ilike", query),
            ("barcode", "ilike", query),
        ]
        locations = self.env["stock.location"].search(domain, limit=min(limit, 100))
        root_id = warehouse.view_location_id.id
        return [{
            "id": location.id,
            "name": location.complete_name,
            "code": location.map_location_code or location.barcode or "",
            "active": location.active,
            "ancestor_ids": [int(value) for value in (location.parent_path or "").split("/") if value and int(value) != root_id],
        } for location in locations]

    def reparent(self, location_id, destination_id, confirmed=False):
        if not self.env.user.has_group("warehouse_inventory_map.group_warehouse_map_manager"):
            raise AccessError(_("Only Warehouse Map Managers can reorganize locations."))
        locations = self.env["stock.location"].with_context(active_test=False)
        location = locations.browse(location_id).exists()
        destination = locations.browse(destination_id).exists()
        if not location or not destination:
            raise UserError(_("The source or destination location no longer exists."))
        location.check_access_rights("write")
        location.check_access_rule("write")
        destination.check_access_rights("read")
        destination.check_access_rule("read")
        if location == destination:
            raise ValidationError(_("A location cannot be its own parent."))
        if destination.company_id != location.company_id:
            raise ValidationError(_("Locations from different companies cannot be combined."))
        if destination.id in locations.search([("id", "child_of", location.id)]).ids:
            raise ValidationError(_("This move would create a recursive location hierarchy."))
        if location.warehouse_id != destination.warehouse_id:
            raise ValidationError(_("Locations cannot be moved between warehouses from the Warehouse Map."))
        quant_count = self.env["stock.quant"].search_count([("location_id", "child_of", location.id), ("quantity", "!=", 0)])
        open_move_count = self.env["stock.move"].search_count([
            ("state", "not in", ("done", "cancel")),
            "|", ("location_id", "child_of", location.id), ("location_dest_id", "child_of", location.id),
        ])
        if not confirmed and (quant_count or open_move_count):
            return {
                "requires_confirmation": True,
                "message": _("This location contains stock or participates in open operations. Reparenting changes structure only and does not move stock. Continue?"),
            }
        location.location_id = destination
        return {"success": True, "location_id": location.id, "parent_id": destination.id}

    def get_detail_domain(self, location):
        return [("location_id", "child_of", location.id)]

    def get_action(self, action_name, warehouse_id, location_id):
        warehouse = self._warehouse(warehouse_id)
        location = self._location(warehouse, location_id)
        if action_name == "location":
            return {"type": "ir.actions.act_window", "res_model": "stock.location", "res_id": location.id, "views": [(False, "form")]}
        if action_name in ("products", "inventory"):
            return {
                "type": "ir.actions.act_window",
                "name": _("Inventory at %s", location.display_name),
                "res_model": "stock.quant",
                "view_mode": "tree,form",
                "views": [(False, "tree"), (False, "form")],
                "domain": self.get_detail_domain(location),
                "context": {"inventory_mode": action_name == "inventory", "search_default_internal_loc": 1},
            }
        if action_name == "moves":
            return {
                "type": "ir.actions.act_window", "name": _("Moves for %s", location.display_name),
                "res_model": "stock.move.line", "view_mode": "tree,pivot,form",
                "views": [(False, "tree"), (False, "pivot"), (False, "form")],
                "domain": ["|", ("location_id", "child_of", location.id), ("location_dest_id", "child_of", location.id)],
                "context": {"search_default_done": 1, "create": 0},
            }
        if action_name == "transfer":
            return {
                "type": "ir.actions.act_window", "name": _("Internal Transfer"),
                "res_model": "stock.picking", "view_mode": "form", "views": [(False, "form")], "target": "current",
                "context": {
                    "default_picking_type_id": warehouse.int_type_id.id,
                    "default_location_id": location.id,
                    "default_company_id": warehouse.company_id.id,
                },
            }
        if action_name == "add_child":
            wizard = self.env["warehouse.map.location.create.wizard"].create({"parent_location_id": location.id})
            return {
                "type": "ir.actions.act_window", "name": _("Add Child Location"),
                "res_model": wizard._name, "res_id": wizard.id, "views": [(False, "form")], "target": "new",
            }
        raise UserError(_("Unknown Warehouse Map action."))
