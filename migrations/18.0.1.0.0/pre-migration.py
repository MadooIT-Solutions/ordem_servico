# -*- coding: utf-8 -*-
"""
Pre-migration script for Ordem de Servico 16.0 -> 18.0

This script runs before the module update and handles data migration
for breaking changes between Odoo versions.
"""
from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Pre-migration: prepare data for 18.0 compatibility"""
    env = api.Environment(cr, SUPERUSER_ID, {})
    
    # Add any pre-migration data fixes here if needed
    # For example, fixing states that might have invalid values
    
    pass


# For OpenUpgrade compatibility
def pre_init_hook(cr, registry):
    """Run before module installation"""
    pass


# For backward compatibility
def _migrate_to_18(cr):
    """Internal migration helper"""
    pass