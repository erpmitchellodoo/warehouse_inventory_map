{
    "name": "Warehouse Structure & Inventory Map",
    "version": "18.0.1.0.1",
    "category": "Inventory/Inventory",
    "summary": "Interactive warehouse hierarchy, inventory, capacity, and movement map",
    'author': 'Mitchel Admin',
    'maintainer': 'Mitchel Admin',
    'support': 'erpmitchellodoo@gmail.com',
    "license": "LGPL-3",
    "depends": ["stock"],
    "data": [
        "security/warehouse_map_security.xml",
        "security/ir.model.access.csv",
        "views/stock_location_views.xml",
        "views/res_config_settings_views.xml",
        "wizard/location_create_wizard_views.xml",
        "views/warehouse_map_action.xml",
        "views/menu_views.xml",
    ],
    "demo": ["demo/warehouse_map_demo.xml"],
    "assets": {
        "web.assets_backend": [
            "warehouse_inventory_map/static/src/**/*",
        ],
    },
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}
