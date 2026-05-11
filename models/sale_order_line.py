from odoo import models, fields,api,_


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _merge_so_line(self,so_line):
        self.product_uom_qty += so_line.product_uom_qty
        self.price_unit = min(self.price_unit, so_line.price_unit)