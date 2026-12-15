# -*- coding: utf-8 -*-
"""
Post-migration script for Ordem de Servico 16.0 -> 18.0

This script runs after the module update and handles data migration
for breaking changes between Odoo versions.
"""
from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Post-migration: fix data after 18.0 upgrade"""
    env = api.Environment(cr, SUPERUSER_ID, {})
    
    # Fix any data issues after migration
    # For example, update display_name fields, fix computed fields, etc.
    
    # Ensure ordem.servico records have proper display_name
    os_records = env['ordem.servico'].search([])
    for record in os_records:
        # This will trigger the display_name computation
        record._compute_display_name()
    
    # Fix any other models that might need display_name updates
    for model_name in ['mrp.production', 'stock.picking', 'os.inspecoes']:
        if model_name in env:
            records = env[model_name].search([])
            for record in records:
                try:
                    record._compute_display_name()
                except Exception:
                    pass
    
    pass


# For OpenUpgrade compatibility
def post_init_hook(cr, registry):
    """Run after module installation"""
    pass