/** @odoo-module **/

import { registry } from "@web/core/registry";


export const warehouseMapService = {
    dependencies: ["orm"],
    start(env, { orm }) {
        return {
            bootstrap(companyId = false, warehouseId = false) {
                return orm.call("stock.location", "get_warehouse_map_bootstrap", [], {
                    company_id: companyId,
                    warehouse_id: warehouseId,
                });
            },
            children(warehouseId, parentId = false, mode = "structure") {
                return orm.call("stock.location", "get_warehouse_map_children", [warehouseId, parentId, mode]);
            },
            tree(warehouseId, mode, limit = 2000) {
                return orm.call("stock.location", "get_warehouse_map_tree", [warehouseId, mode, limit]);
            },
            detail(warehouseId, locationId) {
                return orm.call("stock.location", "get_warehouse_map_detail", [warehouseId, locationId]);
            },
            search(warehouseId, query) {
                return orm.call("stock.location", "search_warehouse_map_locations", [warehouseId, query, 30]);
            },
            reparent(locationId, destinationId, confirmed = false) {
                return orm.call("stock.location", "reparent_warehouse_map_location", [locationId, destinationId, confirmed]);
            },
            action(actionName, warehouseId, locationId) {
                return orm.call("stock.location", "get_warehouse_map_action", [actionName, warehouseId, locationId]);
            },
        };
    },
};

registry.category("services").add("warehouse_map", warehouseMapService);

