from odoo import models, fields, api,_
from odoo.exceptions import AccessDenied, UserError, ValidationError
from collections import defaultdict



class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_merge(self):
        all_origin = []
        all_vendor_references = []
        so_to_merge = self.filtered(lambda r: r.state in ['draft', 'sent'])

        # Group RFQs by vendor
        if len(so_to_merge) < 2:
            raise UserError(_("Please select at least two sale orders with state draft and sent to merge."))

        sos_grouped = defaultdict(lambda: self.env['sale.order'])
        for so in so_to_merge:
            key = self._prepare_grouped_data(so)
            sos_grouped[key] += so

        bunches_of_so_to_be_merge = list(sos_grouped.values())
        if all(len(so_bunch) == 1 for so_bunch in list(bunches_of_so_to_be_merge)):
            raise UserError(_("In selected sale order to merge these details must be same\ncustomer, currency, destination, dropship address and agreement"))
        bunches_of_so_to_be_merge = [sos for sos in bunches_of_so_to_be_merge if len(sos) > 1]

        merged_so_ids = []

        for sos in bunches_of_so_to_be_merge:
            if len(sos) <= 1:
                continue
            oldest_so = min(sos, key=lambda r: r.date_order)
            if oldest_so:
                # Merge RFQs into the oldest purchase order
                sos -= oldest_so
                for so_line in sos.order_line:
                    existing_line = oldest_so.order_line.filtered(lambda l: l.display_type not in ['line_section', 'line_subsection', 'line_note'] and
                                                                                l.product_template_id == so_line.product_template_id and
                                                                                l.product_uom_id == so_line.product_uom_id and
                                                                                # l.analytic_distribution == so_line.analytic_distribution and
                                                                                l.discount == so_line.discount
                                                                            # and
                                                                                # abs(l.date_planned - so_line.date_planned).total_seconds() <= 86400  # 24 hours in seconds
                                                                        )
                    if len(existing_line) > 1:
                        existing_line[0].product_uom_qty += sum(existing_line[1:].mapped('product_uom_qty'))
                        existing_line[1:].unlink()
                        existing_line = existing_line[0]

                    if existing_line:
                        existing_line._merge_so_line(so_line)
                    else:
                        so_line.order_id = oldest_so

                # Merge source documents and vendor references
                all_origin = sos.mapped('origin')
                all_customer_references = sos.mapped('client_order_ref')

                oldest_so.origin = ', '.join(filter(None, [oldest_so.origin, *all_origin]))
                oldest_so.client_order_ref = ', '.join(filter(None, [oldest_so.client_order_ref, *all_customer_references]))

                so_names = sos.mapped('name')
                merged_names = ", ".join(so_names)
                oldest_so_message = _("sale order merged with %(oldest_so_name)s and %(cancelled_so)s", oldest_so_name=oldest_so.name, cancelled_so=merged_names)

                for so in sos:
                    cancelled_so_message = _("sale order merged with %s", oldest_so._get_html_link())
                    so.message_post(body=cancelled_so_message)
                oldest_so.message_post(body=oldest_so_message)

                sos.filtered(lambda r: r.state != 'cancel').action_cancel()
                oldest_so._merge_alternative_so(sos)

                # Keep the oldest RFQ IDs
                merged_so_ids.append(oldest_so.id)

        action = {
            'type': 'ir.actions.act_window',
            'view_mode': 'list,kanban,form',
            'res_model': 'sale.order',
        }
        if len(merged_so_ids) == 1:
            action['res_id'] = merged_so_ids[0]
            action['view_mode'] = 'form'
        else:
            action['name'] = _("Merged sale order's")
            action['domain'] = [('id', 'in', merged_so_ids)]
        return action

    def _merge_alternative_so(self, sos):
        pass

    def _prepare_grouped_data(self, so):
        return (so.partner_id.id, so.currency_id.id, so.partner_shipping_id.id)