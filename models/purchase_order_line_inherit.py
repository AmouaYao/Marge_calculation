from odoo import models, fields, api

class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'
    
    sales_price_ht = fields.Float(
        string="Prix Vente HT",
        compute="_compute_sales_price_ht",
        store=True,
        help="Prix de vente hors taxes du produit"
    )
    
    marge = fields.Float(
        string="Marge Unitaire HT",
        compute="_compute_marge",
        store=True
    )
    
    marge_totale = fields.Float(
        string="Marge Totale HT",
        compute="_compute_marge",
        store=True
    )

    taux_marque = fields.Float(
        string="Taux de Marque (%)",
        compute="_compute_taux_marque",
        store=True,
        help="Taux de marque = (Marge / Prix de vente) * 100"
    )

    marge_percentage = fields.Float(
        string="Taux de Marge (%)",
        compute="_compute_marge_percentage",
        store=True,
        help="Taux de marge = (Marge / Prix d'achat) * 100"
    )

    @api.depends('marge', 'sales_price_ht')
    def _compute_taux_marque(self):
        """
        Calcule le taux de marque en pourcentage.
        Taux de marque = (Marge / Prix de vente) × 100
        
        Exemple: Marge 1 472 / Prix vente 5 000 = 29,44%
        """
        for line in self:
            if line.sales_price_ht and line.sales_price_ht != 0:
                line.taux_marque = (line.marge / line.sales_price_ht) * 100
            else:
                line.taux_marque = 0.0

    @api.depends('marge', 'price_unit')
    def _compute_marge_percentage(self):
        """
        Calcule le taux de marge en pourcentage.
        Taux de marge = (Marge / Prix d'achat') × 100
        """
        for line in self:
            if line.price_unit and line.price_unit != 0:
                line.marge_percentage = (line.marge / line.price_unit) * 100
            else:
                line.marge_percentage = 0.0            

    
    @api.depends('product_id', 'product_id.list_price', 'product_id.taxes_id', 'company_id')
    def _compute_sales_price_ht(self):
        """
        Calcule automatiquement le prix de vente HT
        """
        for line in self:
            if not line.product_id:
                line.sales_price_ht = 0.0
                continue
            
            product = line.product_id
            taxes = product.taxes_id.filtered(lambda t: t.company_id == line.company_id)
            
            if taxes:
                tax_results = taxes.compute_all(
                    price_unit=product.list_price,
                    currency=line.currency_id or line.env.company.currency_id,
                    quantity=1.0,
                    product=product,
                    partner=line.order_id.partner_id if line.order_id else None
                )
                line.sales_price_ht = tax_results['total_excluded']
            else:
                line.sales_price_ht = product.list_price
    
    @api.depends('price_unit', 'sales_price_ht', 'product_qty', 'taxes_id', 'discount')
    def _compute_marge(self):
        """
        Calcule la marge unitaire et totale HT.
        Marge = Prix Vente HT - Prix Achat HT
        """
        for line in self:
            # Calcul du prix d'achat HT avec remise
            price_unit_with_discount = line.price_unit * (1 - (line.discount or 0.0) / 100.0)
            
            if line.taxes_id:
                tax_results = line.taxes_id.compute_all(
                    price_unit=price_unit_with_discount,
                    currency=line.currency_id,
                    quantity=1.0,
                    product=line.product_id,
                    partner=line.order_id.partner_id
                )
                price_achat_ht = tax_results['total_excluded']
            else:
                price_achat_ht = price_unit_with_discount
            
            price_vente_ht = line.sales_price_ht or 0.0
            qty = line.product_qty or 0.0
            
            # Marge unitaire HT = Prix Vente HT - Prix Achat HT
            line.marge = price_vente_ht - price_achat_ht
            
            # Marge totale HT
            line.marge_totale = line.marge * qty


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'
    
    marge_totale_commande = fields.Float(
        string="Marge Totale Commande HT",
        compute="_compute_marge_totale_commande",
        store=True
    )

    
    @api.depends('order_line.marge_totale')
    def _compute_marge_totale_commande(self):
        """
        Calcule la somme des marges de toutes les lignes.
        """
        for order in self:
            order.marge_totale_commande = sum(order.order_line.mapped('marge_totale'))
    
    def write(self, vals):
        """
        Déclenche le recalcul quand la commande est modifiée
        """
        result = super().write(vals)
        if any(field in vals for field in ['order_line', 'partner_id', 'currency_id', 'date_order']):
            self.mapped('order_line')._compute_sales_price_ht()
            self.mapped('order_line')._compute_marge()
        return result


class ProductTemplate(models.Model):
    _inherit = 'product.template'
    
    def write(self, vals):
        """
        Déclenche le recalcul quand le prix de vente ou les taxes du produit changent
        """
        result = super().write(vals)
        if any(field in vals for field in ['list_price', 'taxes_id']):
            # Trouver toutes les lignes de commandes d'achat avec ces produits
            purchase_lines = self.env['purchase.order.line'].search([
                ('product_id.product_tmpl_id', 'in', self.ids),
                ('state', 'in', ['draft', 'sent', 'to approve'])  # Uniquement les commandes non confirmées
            ])
            if purchase_lines:
                purchase_lines._compute_sales_price_ht()
                purchase_lines._compute_marge()
        return result


class ProductProduct(models.Model):
    _inherit = 'product.product'
    
    def write(self, vals):
        """
        Déclenche le recalcul quand le prix de vente ou les taxes du produit variante changent
        """
        result = super().write(vals)
        if any(field in vals for field in ['list_price', 'taxes_id']):
            # Trouver toutes les lignes de commandes d'achat avec ces produits
            purchase_lines = self.env['purchase.order.line'].search([
                ('product_id', 'in', self.ids),
                ('state', 'in', ['draft', 'sent', 'to approve'])  # Uniquement les commandes non confirmées
            ])
            if purchase_lines:
                purchase_lines._compute_sales_price_ht()
                purchase_lines._compute_marge()
        return result


class AccountTax(models.Model):
    _inherit = 'account.tax'
    
    def write(self, vals):
        """
        Déclenche le recalcul quand les taxes sont modifiées
        """
        result = super().write(vals)
        if any(field in vals for field in ['amount', 'price_include']):
            # Recalculer les lignes de commandes d'achat qui utilisent ces taxes (vente et achat)
            purchase_lines = self.env['purchase.order.line'].search([
                '|',
                ('product_id.taxes_id', 'in', self.ids),  # Taxes de vente
                ('taxes_id', 'in', self.ids),            # Taxes d'achat
                ('state', 'in', ['draft', 'sent', 'to approve'])
            ])
            if purchase_lines:
                purchase_lines._compute_sales_price_ht()
                purchase_lines._compute_marge()
        return result