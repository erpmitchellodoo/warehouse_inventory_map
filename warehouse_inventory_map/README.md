# Warehouse Structure & Inventory Map

Interactive Odoo 19 Inventory client action backed exclusively by standard Odoo warehouse, location, quant, move, move-line, and picking records.

## Verified Odoo 19 foundations

- `stock.location` is a stored hierarchy using `location_id`, `child_ids`, `parent_path`, `_parent_store`, and the `child_of` domain operator.
- `stock.location.warehouse_id` is a native stored computed field. Warehouse roots are `stock.warehouse.view_location_id`; the stock location is `lot_stock_id`, with native input, quality, pack, and output locations where configured.
- Quant balances use `stock.quant.quantity` and `reserved_quantity`. Odoo 19 defines `available_quantity = quantity - reserved_quantity` and supports `available_quantity:sum` in `_read_group`.
- Completed movement facts use `stock.move.line` (`location_id`, `location_dest_id`, `date`, `quantity_product_uom`, related `state`). Planned operations remain on `stock.move`/`stock.picking` and are not mixed into today's completed counts.
- Odoo 19 moves no longer expose the legacy `name` field. The module does not rely on it.
- Multi-company safety is enforced through the active `allowed_company_ids`, native record rules, `check_company`, warehouse ownership, and explicit warehouse-root membership checks. Map services do not use blanket `sudo()`.

## Architecture

- Lazy hierarchy loading prevents initial rendering of very large trees.
- “Expand All” is a single batched request capped at 2,000 locations, with a warning when truncated.
- Quants are grouped once by physical location/product and rolled into requested ancestors using `parent_path`; no quant records are sent to JavaScript and parent totals do not double count.
- Completed movements are grouped by source/destination pair and classified relative to each requested subtree.
- Capacity is computed live from on-hand quantities. No inventory balance is duplicated or stored.
- Drag/drop only writes `stock.location.location_id` after permission, company, recursion, and warehouse validation. It never creates stock movements.
- Quick actions open standard Odoo models and workflows. Internal transfers are created through `stock.picking` and are never auto-validated.

## Access

Assign one of the Warehouse Map privileges:

- **Warehouse Map / User**: read the map, search, view statistics, and open permitted Inventory records.
- **Warehouse Map / Manager**: includes Inventory Administrator rights and can configure capacities, create children, and safely reorganize the hierarchy.

Open **Inventory → Warehouse Map**.

## Tests

Run with:

```text
odoo-bin -d <database> -u warehouse_inventory_map --test-enable --test-tags /warehouse_inventory_map --stop-after-init
```

