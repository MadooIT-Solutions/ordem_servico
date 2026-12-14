from odoo import fields, models, api, _
from odoo.exceptions import ValidationError

class OsSale(models.Model):
    _inherit = "sale.order"

    ordem_servico = fields.One2many(
        'ordem.servico', 'pedido_venda', string='Ordem de Serviço', copy=False
    )
    partner_id = fields.Many2one(
        'res.partner', string='Customer', readonly=True,
        states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
        required=True, change_default=True, index=True, tracking=1,
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]"
    )
    grupo = fields.Boolean(string='Grupo', compute='_check_group', default=True)
    mediadesc = fields.Float(string='Media Desc', compute='_mediadesc', store=True)
    pedido = fields.Many2many(
        'ir.attachment', 'pedicliente_os_rel', 'ir_attachment_id', 'pedido_id',
        string='Pedido', copy=False, tracking=True
    )



    @api.constrains('state', 'client_order_ref', 'pedido')
    def _check_client_order_ref(self):
        emp = self.company_id

        for order in self:
            if order.state in ['sale', 'done']:
                if not order.client_order_ref and not order.pedido:
                    raise ValidationError("O campo Referência do Cliente ou Anexo do Pedido é obrigatório.")

                if not order.ordem_servico and emp.os_req is True:
                    raise ValidationError("O campo Ordem de Serviço é obrigatório para pedidos confirmados.")
                if not order.order_line:
                    raise ValidationError("Insira ao menos 1 item para confirmar o pedido.")
                if order.amount_total == 0:
                    raise ValidationError("O pedido precisa ter um valor maior que 0.")


    def _mediadesc(self):
        for order in self:
            if order.discount_total and order.price_total_no_discount:
                order.update({'mediadesc': order.discount_total / order.price_total_no_discount})
            else:
                order.update({'mediadesc': 0})

    @api.model
    def _check_group(self):
        for rec in self:
            if self.env.user.has_group('ordem_servico.ordem_admin'):
                rec.grupo = True
            else:
                rec.grupo = rec.user_id.id == self.env.user.id

    def _action_cancel(self):
        self.ordem_servico.write({'state': 'draft'})
        return super()._action_cancel()

    def _prepare_invoice(self):
        invoice_vals = super()._prepare_invoice()
        invoice_vals['ordem_servico'] = self.ordem_servico.ids
        return invoice_vals

    def _action_done(self):
        res = super()._action_done()
        self.ordem_servico.write({'state': 'done'})
        return res

    def _get_report_fiscal_totals_os(self):
        """Totais fiscais para impressão OS Completo.

        Usa a totalização fiscal do l10n_br, mas garante:
        - listar todos os impostos fiscais cobrados/presentes nas linhas
          (PIS, COFINS, ICMS, IPI, ISS, etc.), inclusive quando valor = 0;
        - quando não houver IPI na linha do pedido, mostrar IPI = 0.
        """
        self.ensure_one()

        company = self.company_id
        delivery = {"freight_value", "insurance_value", "other_value"}
        lines = self._get_amount_lines()
        by_group = {}
        adjustments = {}
        labels = {}

        def _add_group_amount(group, amount):
            if not group:
                return
            by_group.setdefault(group, 0.0)
            by_group[group] += (amount or 0.0)

        for line in lines:
            line_added = set(line._add_fields_to_amount()) - delivery
            signed = [(field, 1) for field in line_added]
            signed += [(field, -1) for field in line._rm_fields_to_amount()]
            for key in signed:
                adjustments[key] = adjustments.get(key, 0.0) + (line[key[0]] or 0.0)
                labels[key[0]] = line._fields[key[0]]._description_string(self.env)

            # 1) Fonte principal: impostos fiscais da linha.
            fiscal_taxes = line.fiscal_tax_ids
            for tax in fiscal_taxes:
                domain = getattr(tax, "tax_domain", False)
                field = f"{domain}_value" if domain else False
                if not domain or field in line_added or not field or field not in line._fields:
                    # ainda registra grupo mesmo sem campo de valor
                    if getattr(tax, "tax_group_id", False):
                        _add_group_amount(tax.tax_group_id, 0.0)
                    continue
                _add_group_amount(tax.tax_group_id, line[field])

            # 2) Complemento: impostos Odoo (tax_id) mapeados para fiscal (l10n_br_account).
            #    Isso cobre casos onde fiscal_tax_ids da linha não está preenchido,
            #    mas PIS/COFINS/ISS/etc estão cobrados via tax_id.
            for account_tax in getattr(line, "tax_id", self.env["account.tax"]):
                mapped_fiscal_taxes = getattr(account_tax, "fiscal_tax_ids", self.env["l10n_br_fiscal.tax"])
                for tax in mapped_fiscal_taxes:
                    domain = getattr(tax, "tax_domain", False)
                    field = f"{domain}_value" if domain else False
                    group = getattr(tax, "tax_group_id", False)
                    if not group:
                        continue
                    if field and field in line._fields and field not in line_added:
                        _add_group_amount(group, line[field])
                    else:
                        _add_group_amount(group, 0.0)

                # Fallback por grupo fiscal vinculado ao grupo do account.tax
                tax_group = getattr(account_tax, "tax_group_id", False)
                fiscal_group = getattr(tax_group, "fiscal_tax_group_id", False) if tax_group else False
                if fiscal_group:
                    domain = getattr(fiscal_group, "tax_domain", False)
                    field = f"{domain}_value" if domain else False
                    if field and field in line._fields and field not in line_added:
                        _add_group_amount(fiscal_group, line[field])
                    else:
                        _add_group_amount(fiscal_group, 0.0)

        # 3) Consolida por campo fiscal dos grupos encontrados (evita duplicação/soma dupla).
        for group in list(by_group.keys()):
            domain = getattr(group, "tax_domain", False)
            field = f"{domain}_value" if domain else False
            if field and any(field in l._fields for l in lines):
                by_group[group] = sum(
                    (l[field] or 0.0)
                    for l in lines
                    if field not in (set(l._add_fields_to_amount()) - delivery)
                )

        # 4) Garante captura de PIS/COFINS/ISS/outros por valor fiscal na linha,
        #    mesmo sem mapeamento em fiscal_tax_ids/tax_id.
        fiscal_domains = [
            "icms", "icmsst", "icmssn", "icmsfcp", "ipi", "pis", "pisst", "cofins",
            "cofinsst", "issqn", "issqn_wh", "ii", "csll", "csll_wh", "irpj", "irpj_wh",
            "inss", "inss_wh", "cbs", "ibs",
        ]
        TaxGroup = self.env["l10n_br_fiscal.tax.group"]
        for domain in fiscal_domains:
            group = TaxGroup.search([("tax_domain", "=", domain)], limit=1)
            if not group:
                continue
            field = f"{domain}_value"
            if not any(field in l._fields for l in lines):
                continue
            amount = sum(
                (l[field] or 0.0)
                for l in lines
                if field not in (set(l._add_fields_to_amount()) - delivery)
            )
            tax_present = any(group in l.fiscal_tax_ids.tax_group_id for l in lines)
            # também considera presença via tax_id mapeado
            if not tax_present:
                for l in lines:
                    for at in getattr(l, "tax_id", self.env["account.tax"]):
                        if group in getattr(at, "fiscal_tax_ids", self.env["l10n_br_fiscal.tax"]).tax_group_id:
                            tax_present = True
                            break
                        at_group = getattr(at, "tax_group_id", False)
                        if at_group and getattr(at_group, "fiscal_tax_group_id", False) == group:
                            tax_present = True
                            break
                    if tax_present:
                        break
            if tax_present or amount or group in by_group:
                by_group[group] = amount

        # 5) Quando não houver IPI na linha do pedido, mostrar IPI 0.
        ipi_group = self.env.ref("l10n_br_fiscal.tax_group_ipi", raise_if_not_found=False)
        if ipi_group and ipi_group not in by_group:
            has_fiscal_context = bool(getattr(self, "fiscal_operation_id", False) or by_group)
            if has_fiscal_context:
                by_group[ipi_group] = 0.0

        # Sem dados fiscais, retorna False para fallback padrão.
        if not by_group and not getattr(self, "fiscal_operation_id", False):
            return False

        groups = sorted(by_group.keys(), key=lambda g: (g.sequence or 999, g.name or ""))
        base_amount = (self.amount_price_gross or 0.0) or (self.amount_untaxed or 0.0) or 0.0

        def _fmt_percent(amount):
            if not base_amount:
                return ""
            pct = (amount or 0.0) / base_amount * 100.0
            txt = ("%.4f" % pct).rstrip("0").rstrip(".")
            if "," in txt:
                txt = txt.rstrip("0").rstrip(",")
            # use comma as decimal separator (pt-BR)
            return txt.replace(".", ",") + "%"

        def _label_with_pct(label, pct):
            return f"{label} {pct}" if pct else label

        changes = [
            (_("(-) Desconto"), -(self.amount_discount_value or 0.0), ""),
            (_("(+) Frete"), self.amount_freight_value or 0.0, ""),
            (_("(+) Seguro"), self.amount_insurance_value or 0.0, ""),
            (_("(+) Outros custos"), self.amount_other_value or 0.0, ""),
        ]
        changes += [
            (f"{'(+)' if sign > 0 else '(-)'} {labels[field]}", sign * amount, "")
            for (field, sign), amount in adjustments.items()
        ]
        # Impostos que impactam o total (não incluídos e não retidos)
        tax_impact_changes = [
            (f"(+) {group.name}", by_group[group], _fmt_percent(by_group[group]), group)
            for group in groups
            if not group.tax_include and not group.tax_withholding
        ]
        changes += [(label, amount, pct) for label, amount, pct, _group in tax_impact_changes]

        rows = [(_("Produtos e serviços"), self.amount_price_gross or 0.0, False)]
        for item in changes:
            label, amount = item[0], item[1]
            pct = item[2] if len(item) > 2 else ""
            display_label = _label_with_pct(label, pct)
            is_tax_group_line = label.startswith("(+) ") and any(label == f"(+) {g.name}" for g in groups)
            if amount or (is_tax_group_line and (label == f"(+) {ipi_group.name}" if ipi_group else False)):
                rows.append((display_label, abs(amount), False))
            elif amount == 0 and is_tax_group_line:
                # mostra impostos fiscais presentes mesmo zerados (ex.: IPI 0)
                rows.append((display_label, 0.0, False))

        # Lista também impostos cobrados incluídos no preço (PIS/COFINS/ICMS/ISS etc.)
        # como linhas informativas, sem somar novamente no total.
        for group in groups:
            if group.tax_withholding or not group.tax_include:
                continue
            label = f"(+) {group.name}"
            amount = by_group.get(group, 0.0)
            rows.append((_label_with_pct(label, _fmt_percent(amount)), abs(amount) if amount else 0.0, False))

        total = (self.amount_price_gross or 0.0) + sum(item[1] for item in changes)
        rows.append((_("Total do documento"), total, True))

        withheld = [(group.name, by_group[group]) for group in groups if group.tax_withholding]
        if withheld:
            if getattr(company, "report_withholding_display", "grouped") == "grouped":
                names = ", ".join(name for name, _amount in withheld)
                rows.append(
                    (
                        _("(-) Retenções (%s)") % names,
                        sum(amount for _name, amount in withheld),
                        False,
                    )
                )
            else:
                rows += [(f"(-) {name} {_fmt_percent(amount)}".strip(), amount, False) for name, amount in withheld]
            net = total - sum(amount for _name, amount in withheld)
            rows.append((_("Valor líquido"), net, True))

        # Já listamos impostos incluídos como linhas informativas; evita duplicação.
        included = []
        return {"rows": rows, "included": included}

class OsSaleLine(models.Model):
    _inherit = "sale.order.line"

    mo_line = fields.Monetary(string='Mão de Obra', store=True)
    mp_line = fields.Monetary(string='Materia Prima', store=True)
    valordesc = fields.Monetary(string='Valor Desconto', store=True, compute='_compute_total_desc')
    cost = fields.Float(string='Custo', related='product_id.standard_price')
    mto = fields.Boolean(
        string='Produzir',
        help="Se marcado, uma Ordem de Produção será criada ao confirmar o pedido.", default=True
    )


    @api.depends('price_unit', 'discount', 'product_uom_qty')
    def _compute_total_desc(self):
        for line in self:
            line.valordesc = line.price_unit * (line.discount / 100.0) * line.product_uom_qty


