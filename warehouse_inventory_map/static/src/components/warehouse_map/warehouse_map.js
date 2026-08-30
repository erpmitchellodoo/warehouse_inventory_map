/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";


export class WarehouseMapNode extends Component {
    static template = "warehouse_inventory_map.WarehouseMapNode";
    static components = { WarehouseMapNode };
    static props = { node: Object, controller: Object, level: Number };

    get children() {
        return this.props.controller.childrenOf(this.props.node.id);
    }
}

export class WarehouseMap extends Component {
    static template = "warehouse_inventory_map.WarehouseMap";
    static components = { WarehouseMapNode };
    static props = { ...standardActionServiceProps };

    setup() {
        this.mapService = useService("warehouse_map");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.state = useState({
            loading: true,
            companies: [],
            companyId: false,
            warehouses: [],
            warehouseId: false,
            settings: {},
            canManage: false,
            mode: "structure",
            nodes: {},
            rootId: false,
            treeRevision: 0,
            selectedId: false,
            detail: null,
            searchQuery: "",
            searchResults: [],
        });
        this.draggedId = false;
        onWillStart(() => this.initialize());
    }

    async initialize(companyId = false, warehouseId = false) {
        this.state.loading = true;
        const data = await this.mapService.bootstrap(companyId, warehouseId);
        this.state.companies = data.companies;
        this.state.companyId = data.company_id;
        this.state.warehouses = data.warehouses;
        this.state.warehouseId = data.warehouse_id;
        this.state.settings = data.settings;
        this.state.canManage = data.can_manage;
        this.state.mode = data.settings.default_view || "structure";
        await this.loadRoot();
        this.state.loading = false;
    }

    async loadRoot() {
        this.state.nodes = {};
        this.state.treeRevision += 1;
        this.state.rootId = false;
        this.state.selectedId = false;
        this.state.detail = null;
        if (!this.state.warehouseId) {
            return;
        }
        const data = await this.mapService.children(this.state.warehouseId, false, this.state.mode);
        this.addNodes([data.root, ...data.children]);
        this.state.rootId = data.root.id;
        this.state.nodes[data.root.id].loaded = true;
        this.state.nodes[data.root.id].expanded = true;
    }

    addNodes(nodes) {
        for (const node of nodes) {
            const current = this.state.nodes[node.id];
            this.state.nodes[node.id] = {
                ...node,
                expanded: current?.expanded || false,
                loaded: current?.loaded || node.child_count === 0,
            };
        }
    }

    childrenOf(parentId) {
        return Object.values(this.state.nodes)
            .filter((node) => node.parent_id === parentId)
            .sort((a, b) => a.name.localeCompare(b.name));
    }

    get availableModes() {
        const modes = ["structure", "stock"];
        if (this.state.settings.capacity_enabled) {
            modes.push("capacity");
        }
        if (this.state.settings.show_movements) {
            modes.push("movement");
        }
        return modes;
    }

    async toggleNode(node, ev) {
        ev?.preventDefault();
        ev?.stopPropagation();
        if (!node.child_count) {
            return;
        }
        const shouldExpand = !node.expanded;
        node.expanded = shouldExpand;
        if (shouldExpand && !node.loaded) {
            const data = await this.mapService.children(this.state.warehouseId, node.id, this.state.mode);
            this.addNodes(data.children);
            node.loaded = true;
        }
    }

    async selectNode(node) {
        this.state.selectedId = node.id;
        this.state.detail = await this.mapService.detail(this.state.warehouseId, node.id);
    }

    async changeCompany(ev) {
        await this.initialize(Number(ev.target.value), false);
    }

    async changeWarehouse(ev) {
        this.state.warehouseId = Number(ev.target.value);
        await this.loadRoot();
    }

    async setMode(mode) {
        if (this.state.mode === mode) {
            return;
        }
        this.state.mode = mode;
        await this.loadRoot();
    }

    async refresh() {
        await this.loadRoot();
        this.notification.add(_t("Warehouse Map refreshed."), { type: "success" });
    }

    async expandAll() {
        if (!this.state.warehouseId) {
            return;
        }
        this.state.loading = true;
        const data = await this.mapService.tree(this.state.warehouseId, this.state.mode, 2000);
        this.state.nodes = {};
        this.addNodes(data.nodes);
        for (const node of data.nodes) {
            this.state.nodes[node.id].loaded = true;
            this.state.nodes[node.id].expanded = Boolean(node.child_count);
        }
        this.state.rootId = data.nodes.find((node) => node.node_type === "warehouse")?.id || data.nodes[0]?.id;
        this.state.treeRevision += 1;
        this.state.loading = false;
        if (data.truncated) {
            this.notification.add(
                _t("Only the first %s locations were expanded. Use search to reach deeper locations.", data.limit),
                { type: "warning" }
            );
        }
    }

    collapseAll() {
        for (const node of Object.values(this.state.nodes)) {
            node.expanded = false;
        }
        this.state.treeRevision += 1;
    }

    async onSearchInput(ev) {
        this.state.searchQuery = ev.target.value;
        if (this.state.searchQuery.trim().length < 2 || !this.state.warehouseId) {
            this.state.searchResults = [];
            return;
        }
        this.state.searchResults = await this.mapService.search(this.state.warehouseId, this.state.searchQuery);
    }

    async chooseSearchResult(result) {
        for (const ancestorId of result.ancestor_ids) {
            const ancestor = this.state.nodes[ancestorId];
            if (ancestor && !ancestor.loaded) {
                const data = await this.mapService.children(this.state.warehouseId, ancestor.id, this.state.mode);
                this.addNodes(data.children);
                ancestor.loaded = true;
            }
            if (ancestor) {
                ancestor.expanded = true;
            }
        }
        let node = this.state.nodes[result.id];
        if (!node) {
            const detail = await this.mapService.detail(this.state.warehouseId, result.id);
            this.addNodes([detail]);
            node = this.state.nodes[result.id];
        }
        this.state.searchResults = [];
        this.state.searchQuery = result.name;
        await this.selectNode(node);
        requestAnimationFrame(() => document.querySelector(`[data-location-id="${result.id}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" }));
    }

    formatNumber(value) {
        return new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(value || 0);
    }

    async runAction(actionName) {
        const action = await this.mapService.action(actionName, this.state.warehouseId, this.state.selectedId);
        return this.action.doAction(action, {
            onClose: async () => {
                if (actionName === "add_child") {
                    await this.refreshBranch(this.state.selectedId);
                }
            },
        });
    }

    async refreshBranch(locationId) {
        const data = await this.mapService.children(this.state.warehouseId, locationId, this.state.mode);
        for (const node of Object.values(this.state.nodes)) {
            if (node.parent_id === locationId) {
                delete this.state.nodes[node.id];
            }
        }
        this.addNodes(data.children);
        this.state.nodes[locationId].loaded = true;
        this.state.nodes[locationId].child_count = data.children.length;
        this.state.nodes[locationId].expanded = true;
    }

    onDragStart(node, ev) {
        if (!this.state.canManage || node.id === this.state.rootId) {
            ev.preventDefault();
            return;
        }
        this.draggedId = node.id;
        ev.dataTransfer.effectAllowed = "move";
    }

    onDragOver(ev) {
        if (this.draggedId) {
            ev.preventDefault();
            ev.dataTransfer.dropEffect = "move";
        }
    }

    async onDrop(destination, ev) {
        ev.preventDefault();
        const sourceId = this.draggedId;
        this.draggedId = false;
        if (!sourceId || sourceId === destination.id) {
            return;
        }
        const source = this.state.nodes[sourceId];
        this.dialog.add(ConfirmationDialog, {
            title: _t("Move Location"),
            body: _t("Move %s under %s? This changes the hierarchy only; it does not move stock.", source.name, destination.name),
            confirm: async () => this.performReparent(sourceId, destination.id, false),
        });
    }

    async performReparent(sourceId, destinationId, confirmed) {
        const result = await this.mapService.reparent(sourceId, destinationId, confirmed);
        if (result.requires_confirmation) {
            this.dialog.add(ConfirmationDialog, {
                title: _t("Operational Location Warning"),
                body: result.message,
                confirm: async () => this.performReparent(sourceId, destinationId, true),
            });
            return;
        }
        await this.loadRoot();
        this.notification.add(_t("Location hierarchy updated."), { type: "success" });
    }
}

registry.category("actions").add("warehouse_inventory_map.WarehouseMap", WarehouseMap);
