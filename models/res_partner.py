from odoo import models, api

class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.depends_context('show_only_contact_name')
    def _compute_display_name(self):
        if self._context.get('show_only_contact_name'):
            for partner in self:
                partner.display_name = partner.name
        else:
            super()._compute_display_name()