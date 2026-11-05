import logging
from odoo import fields, models, api

_logger = logging.getLogger(__name__)

class OsStockQuant(models.Model):
    _inherit = "stock.quant"
    obs = fields.Text(string='Observações', store=True)

    @api.model
    def _get_inventory_fields_write(self):
        res = super()._get_inventory_fields_write()
        res += ['obs']
        return res

    def _get_inventory_fields_create(self):
        res = super()._get_inventory_fields_create()
        res += ['obs']
        return res


class OsStock(models.Model):
    _inherit = "stock.move"

    ordem_servico = fields.Many2many('ordem.servico', 'stock_move_rel_os', 'os_id', 'id')
    dimensoes = fields.Char(string='Dimensões', store=True)
    estoque = fields.Char(string='Estoque', store=True)
    certificado = fields.Boolean(related='product_id.certificado')
    funcionarios = fields.Many2many('hr.employee', 'stock_move_func_lines', 'move_id', 'move_id_line',
                                    compute='_funcionarios')

    def _funcionarios(self):
        for rec in self:
            rec.funcionarios = [(2)]
            linha = rec.id
            teste = self.env['stock.move.line'].search([('move_id', '=', linha)]).funcionario.ids
            if teste:
                rec.funcionarios = teste
            else:
                rec.funcionarios = [(5,)]

    @api.depends('raw_material_production_id.ordem_servico', 'production_id.ordem_servico')
    def _compute_ordem_servico(self):
        for move in self:
            if move.raw_material_production_id:
                move.ordem_servico = move.raw_material_production_id.ordem_servico
            elif move.production_id:
                move.ordem_servico = move.production_id.ordem_servico

    def _set_ordem_servico(self):
        """Método vazio necessário para campos computados editáveis"""
        pass

    def _action_assign(self):
        res = super(OsStock, self)._action_assign()
        try:
            for move in self:
                if move.raw_material_production_id and move.state not in ['done', 'cancel']:
                    prod = move.raw_material_production_id
                    if prod.state == 'done':
                        continue
                    if prod.ordem_servico and prod.ordem_servico.state == 'concluida':
                        continue
        except Exception:
            pass
        return res

    def write(self, vals):
        res = super(OsStock, self).write(vals)
        try:
            if 'quantity_done' in vals:
                for move in self:
                    if move.raw_material_production_id and move.state not in ['done', 'cancel']:
                        prod = move.raw_material_production_id
                        if prod.state == 'done':
                            continue
                        if prod.ordem_servico and prod.ordem_servico.state == 'concluida':
                            continue
                        try:
                            prod.action_assign()
                        except Exception:
                            pass
                        try:
                            move._action_assign()
                        except Exception:
                            try:
                                move.action_assign()
                            except Exception:
                                pass
        except Exception:
            pass
        return res

    def _action_assign(self):
        res = super(OsStock, self)._action_assign()
        try:
            for move in self:
                if move.raw_material_production_id and move.raw_material_production_id.state not in ['done', 'cancel']:
                    if move.raw_material_production_id.ordem_servico and move.raw_material_production_id.ordem_servico.state == 'concluida':
                        continue
        except Exception:
            pass
        return res

    def write(self, vals):
        res = super(OsStock, self).write(vals)
        try:
            if 'quantity_done' in vals or 'state' in vals:
                for move in self:
                    if move.raw_material_production_id and move.state not in ['done', 'cancel']:
                        prod = move.raw_material_production_id
                        if prod.state == 'done':
                            continue
                        if prod.ordem_servico and prod.ordem_servico.state == 'concluida':
                            continue
                        try:
                            move._action_assign()
                        except Exception:
                            try:
                                move.action_assign()
                            except Exception:
                                pass
                        try:
                            prod.action_assign()
                        except Exception:
                            pass
        except Exception:
            pass
        return res

class OsStockLine(models.Model):
    _inherit = "stock.move.line"
    ordem_servico = fields.Many2many(
        'ordem.servico',
        'stock_move_line_os_rel',
        'move_line_id',
        'os_id',
        string='Ordem de Serviço',
        compute='_compute_ordem_servico',
        store=True
    )
    fornecedor = fields.Many2one(string='Fornecedor', related='picking_id.partner_id')
    funcionario = fields.Many2one('hr.employee', store=True)
    placa = fields.Char(string='Placa', size=7)

    @api.depends('move_id.ordem_servico')
    def _compute_ordem_servico(self):
        for line in self:
            line.ordem_servico = line.move_id.ordem_servico

    def _update_production_consumption(self):
        for line in self:
            move = line.move_id
            if not move or not move.raw_material_production_id:
                continue
            production = move.raw_material_production_id
            if production.state == 'done':
                continue
            if production.ordem_servico and production.ordem_servico.state == 'concluida':
                continue
            if move.state in ['done', 'cancel']:
                continue
            try:
                move_lines = move.move_line_ids
                total_done = sum(move_lines.mapped('qty_done'))
                if total_done <= 0:
                    continue
                try:
                    move.write({'quantity_done': total_done})
                except Exception:
                    pass
                try:
                    move.picked = True
                except Exception:
                    pass
                try:
                    production.action_assign()
                except Exception:
                    pass
                try:
                    move._action_assign()
                except Exception:
                    try:
                        move.action_assign()
                    except Exception:
                        pass
                try:
                    move._do_unreserve()
                except Exception:
                    pass
                try:
                    move._action_done()
                except Exception:
                    try:
                        move.with_context({'mrp_to_done': True, 'force_consumption': True})._action_done()
                    except Exception:
                        pass
                try:
                    production.flush()
                except Exception:
                    pass
            except Exception:
                pass
            except Exception:
                pass

    @api.model
    def create(self, vals):
        res = super(OsStockLine, self).create(vals)
        try:
            if res.qty_done:
                res._update_production_consumption()
        except Exception:
            pass
        return res

    def write(self, vals):
        res = super(OsStockLine, self).write(vals)
        try:
            if 'qty_done' in vals:
                self._update_production_consumption()
        except Exception:
            pass
        return res

    def unlink(self):
        moves = self.mapped('move_id')
        res = super(OsStockLine, self).unlink()
        try:
            productions = moves.mapped('raw_material_production_id').filtered(lambda p: p.exists() and p.state not in ['done', 'cancel'])
            for production in productions:
                try:
                    production.action_assign()
                except Exception:
                    pass
            for move in moves:
                if move.exists() and move.raw_material_production_id and move.state not in ['done', 'cancel']:
                    move_lines = move.move_line_ids
                    total_done = sum(move_lines.mapped('qty_done'))
                    if total_done > 0:
                        try:
                            move.write({'quantity_done': total_done, 'picked': True})
                            move._action_done()
                        except Exception:
                            pass
        except Exception:
            pass
        return res


class OsIncoterm(models.Model):
    _inherit = 'account.incoterms'

    def name_get(self):
        result = []
        for rec in self:
            result.append((rec.id, '%s - %s' % (rec.code, rec.name)))
        return result


class OSPicking(models.Model):
    _inherit = 'stock.picking'

    part_carrier = fields.Char(string='Motorista')
    rg_cpf = fields.Char(string='RG/CPF')
    carrier_track_ref = fields.Char(string='Placa')

    ordem_servico = fields.Many2many(
        'ordem.servico',
        'stock_picking_rel_os',
        'picking_id',
        'os_id',
        string='Ordem de Serviço',
        required=False,
        index=True,
        store=True,
        copy=False

    )


class StockRule(models.Model):
    _inherit = "stock.rule"

    def _run_manufacture(self, procurements):
        return super(StockRule, self)._run_manufacture(procurements)

