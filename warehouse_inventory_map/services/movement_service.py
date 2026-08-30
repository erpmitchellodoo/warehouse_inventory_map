from collections import defaultdict
from datetime import datetime, time

import pytz

from odoo import fields, models


class WarehouseMapMovementService(models.AbstractModel):
    _name = "warehouse.map.movement.service"
    _description = "Warehouse Map Movement Aggregation Service"

    def aggregate_today(self, locations):
        result = {location.id: {"incoming_today": 0, "outgoing_today": 0, "internal_today": 0} for location in locations}
        if not locations:
            return result
        descendants = self.env["stock.location"].search([("id", "child_of", locations.ids)])
        if not descendants:
            return result
        today = fields.Date.context_today(self)
        timezone = pytz.timezone(self.env.user.tz or "UTC")
        date_from = timezone.localize(datetime.combine(today, time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
        date_to = timezone.localize(datetime.combine(today, time.max)).astimezone(pytz.UTC).replace(tzinfo=None)
        groups = self.env["stock.move.line"]._read_group(
            [
                ("state", "=", "done"),
                ("date", ">=", fields.Datetime.to_string(date_from)),
                ("date", "<=", fields.Datetime.to_string(date_to)),
                "|", ("location_id", "in", descendants.ids), ("location_dest_id", "in", descendants.ids),
            ],
            ["location_id", "location_dest_id"],
            ["__count"],
        )
        requested = set(locations.ids)
        membership = defaultdict(set)
        for location in descendants:
            path = {int(value) for value in (location.parent_path or "").split("/") if value}
            for node_id in path & requested:
                membership[location.id].add(node_id)
        for source, destination, count in groups:
            source_nodes = membership.get(source.id, set())
            destination_nodes = membership.get(destination.id, set())
            for node_id in source_nodes | destination_nodes:
                if node_id in source_nodes and node_id in destination_nodes:
                    result[node_id]["internal_today"] += count
                elif node_id in destination_nodes:
                    result[node_id]["incoming_today"] += count
                else:
                    result[node_id]["outgoing_today"] += count
        return result
