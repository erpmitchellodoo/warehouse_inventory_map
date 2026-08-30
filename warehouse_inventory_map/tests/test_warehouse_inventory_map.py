from odoo import Command, fields
from odoo.addons.stock.tests.common import TestStockCommon
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestWarehouseInventoryMap(TestStockCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.map_user_group = cls.env.ref("warehouse_inventory_map.group_warehouse_map_user")
        cls.map_manager_group = cls.env.ref("warehouse_inventory_map.group_warehouse_map_manager")
        cls.warehouse_1 = cls.env.ref("stock.warehouse0")
        cls.zone = cls.env["stock.location"].create({
            "name": "Zone Map A",
            "location_id": cls.warehouse_1.lot_stock_id.id,
            "usage": "view",
            "map_category": "zone",
            "map_location_code": "ZONE-A",
        })
        cls.rack = cls.env["stock.location"].create({
            "name": "Rack Map A01",
            "location_id": cls.zone.id,
            "usage": "view",
            "map_category": "rack",
        })
        cls.bin_1, cls.bin_2 = cls.env["stock.location"].create([{
            "name": "Bin Map 01",
            "location_id": cls.rack.id,
            "usage": "internal",
            "map_category": "bin",
            "capacity_qty": 20,
        }, {
            "name": "Bin Map 02",
            "location_id": cls.rack.id,
            "usage": "internal",
            "map_category": "bin",
        }])
        cls.env["stock.quant"]._update_available_quantity(cls.productA, cls.bin_1, 10)
        cls.env["stock.quant"]._update_available_quantity(cls.productA, cls.bin_2, 5)
        cls.env["stock.quant"]._update_available_quantity(cls.productB, cls.bin_2, 7)
        cls.env["stock.quant"]._update_reserved_quantity(cls.productA, cls.bin_1, 3)

    def test_hierarchy_and_children(self):
        service = self.env["warehouse.map.hierarchy.service"]
        data = service.get_children(self.warehouse_1.id, self.zone.id, "structure")
        self.assertEqual([node["id"] for node in data["children"]], self.rack.ids)
        tree = service.get_tree(self.warehouse_1.id, "structure", 100)
        ids = {node["id"] for node in tree["nodes"]}
        self.assertTrue({self.zone.id, self.rack.id, self.bin_1.id, self.bin_2.id} <= ids)

    def test_parent_stock_aggregation_without_double_counting(self):
        values = self.env["warehouse.map.stock.service"].aggregate(self.zone | self.rack | self.bin_1)
        self.assertEqual(values[self.zone.id]["product_count"], 2)
        self.assertEqual(values[self.zone.id]["qty_on_hand"], 22)
        self.assertEqual(values[self.rack.id]["qty_on_hand"], 22)
        self.assertEqual(values[self.bin_1.id]["qty_on_hand"], 10)
        self.assertEqual(values[self.zone.id]["qty_reserved"], 3)
        self.assertEqual(values[self.zone.id]["qty_available"], 19)

    def test_product_count_uses_distinct_products(self):
        values = self.env["warehouse.map.stock.service"].aggregate(self.zone)
        self.assertEqual(values[self.zone.id]["product_count"], 2)

    def test_on_hand_quantity_aggregation(self):
        values = self.env["warehouse.map.stock.service"].aggregate(self.rack)
        self.assertEqual(values[self.rack.id]["qty_on_hand"], 22)

    def test_reserved_quantity_aggregation(self):
        values = self.env["warehouse.map.stock.service"].aggregate(self.zone)
        self.assertEqual(values[self.zone.id]["qty_reserved"], 3)

    def test_available_quantity_aggregation(self):
        values = self.env["warehouse.map.stock.service"].aggregate(self.zone)
        self.assertEqual(values[self.zone.id]["qty_available"], 19)

    def test_capacity_configured_and_unconfigured(self):
        capacity = self.env["warehouse.map.capacity.service"]
        configured = capacity.enrich(self.bin_1, {"qty_on_hand": 10})
        self.assertTrue(configured["capacity_configured"])
        self.assertEqual(configured["capacity_percent"], 50)
        unconfigured = capacity.enrich(self.bin_2, {"qty_on_hand": 12})
        self.assertFalse(unconfigured["capacity_configured"])
        self.assertFalse(unconfigured["capacity_percent"])

    def test_capacity_threshold_statuses(self):
        capacity = self.env["warehouse.map.capacity.service"]
        self.assertEqual(capacity.enrich(self.bin_1, {"qty_on_hand": 10})["capacity_status"], "normal")
        self.assertEqual(capacity.enrich(self.bin_1, {"qty_on_hand": 18})["capacity_status"], "high")
        self.assertEqual(capacity.enrich(self.bin_1, {"qty_on_hand": 20})["capacity_status"], "critical")

    def test_company_threshold_validation(self):
        with self.assertRaises(ValidationError):
            self.env.company.write({
                "warehouse_map_warning_percentage": 95,
                "warehouse_map_critical_percentage": 80,
            })

    def test_search_ancestor_resolution_and_archived_location(self):
        archived_bin = self.env["stock.location"].create({
            "name": "Archived Bin Map 03",
            "location_id": self.rack.id,
            "usage": "internal",
            "map_category": "bin",
            "map_location_code": "ARCH-03",
        })
        archived_bin.active = False
        results = self.env["warehouse.map.hierarchy.service"].search_locations(
            self.warehouse_1.id, "ARCH-03", 10
        )
        self.assertFalse(results)
        children = self.env["warehouse.map.hierarchy.service"].get_children(
            self.warehouse_1.id, self.rack.id
        )["children"]
        self.assertNotIn(archived_bin.id, [node["id"] for node in children])

    def test_empty_warehouse(self):
        warehouse = self.env["stock.warehouse"].create({"name": "Empty Map Warehouse", "code": "EMW"})
        data = self.env["warehouse.map.hierarchy.service"].get_children(warehouse.id, False, "stock")
        self.assertEqual(data["root"]["qty_on_hand"], 0)

    def test_warehouse_and_company_filtering(self):
        bootstrap = self.env["warehouse.map.hierarchy.service"].get_bootstrap(self.env.company.id)
        self.assertTrue(all(item["id"] for item in bootstrap["warehouses"]))
        self.assertIn(self.warehouse_1.id, [item["id"] for item in bootstrap["warehouses"]])
        other_company = self.env["res.company"].create({"name": "Other Map Company"})
        limited_env = self.env(context={**self.env.context, "allowed_company_ids": [self.env.company.id]})
        with self.assertRaises(AccessError):
            limited_env["warehouse.map.hierarchy.service"].get_bootstrap(other_company.id)

    def test_recursive_reparenting_and_valid_reparenting(self):
        manager = self.env["res.users"].create({
            "name": "Warehouse Map Manager",
            "login": "warehouse_map_manager_test",
            "groups_id": [Command.set(self.map_manager_group.ids)],
        })
        service = self.env["warehouse.map.hierarchy.service"].with_user(manager)
        with self.assertRaises(ValidationError):
            service.reparent(self.zone.id, self.bin_1.id, True)
        new_rack = self.env["stock.location"].create({
            "name": "Rack Map A02", "location_id": self.zone.id, "usage": "view", "map_category": "rack"
        })
        result = service.reparent(self.bin_2.id, new_rack.id, True)
        self.assertTrue(result["success"])
        self.assertEqual(self.bin_2.location_id, new_rack)

    def test_reparenting_stock_location_requires_confirmation(self):
        manager = self.env["res.users"].create({
            "name": "Warehouse Map Confirmation Manager",
            "login": "warehouse_map_confirmation_manager_test",
            "groups_id": [Command.set(self.map_manager_group.ids)],
        })
        result = self.env["warehouse.map.hierarchy.service"].with_user(manager).reparent(
            self.bin_1.id, self.rack.id, False
        )
        self.assertTrue(result["requires_confirmation"])

    def test_create_child_location_wizard(self):
        manager = self.env["res.users"].create({
            "name": "Warehouse Map Wizard Manager",
            "login": "warehouse_map_wizard_manager_test",
            "groups_id": [Command.set(self.map_manager_group.ids)],
        })
        wizard = self.env["warehouse.map.location.create.wizard"].with_user(manager).create({
            "name": "Wizard Bin",
            "parent_location_id": self.rack.id,
            "usage": "internal",
            "map_category": "bin",
            "map_location_code": "WIZ-BIN",
        })
        wizard.action_create_location()
        child = self.env["stock.location"].search([("map_location_code", "=", "WIZ-BIN")])
        self.assertEqual(child.location_id, self.rack)

    def test_reparent_permission_restriction(self):
        user = self.env["res.users"].create({
            "name": "Warehouse Map User",
            "login": "warehouse_map_user_test",
            "groups_id": [Command.set(self.map_user_group.ids)],
        })
        with self.assertRaises(AccessError):
            self.env["warehouse.map.hierarchy.service"].with_user(user).reparent(self.bin_1.id, self.rack.id, True)

    def test_movement_aggregation(self):
        move = self.env["stock.move"].create({
            "name": "Warehouse map movement test",
            "product_id": self.productA.id,
            "product_uom": self.productA.uom_id.id,
            "product_uom_qty": 1,
            "quantity": 1,
            "location_id": self.bin_1.id,
            "location_dest_id": self.bin_2.id,
            "state": "done",
            "date": fields.Datetime.now(),
        })
        values = self.env["warehouse.map.movement.service"].aggregate_today(self.zone | self.bin_1)
        self.assertEqual(values[self.zone.id]["internal_today"], 1)
        self.assertEqual(values[self.bin_1.id]["outgoing_today"], 1)
