import unittest
from decimal import Decimal

from proteus import Model
from trytond.modules.account.tests.tools import create_chart, get_accounts
from trytond.modules.company.tests.tools import create_company, get_company
from trytond.tests.test_tryton import drop_db
from trytond.tests.tools import activate_modules


class TestPurchaseReturnDraft(unittest.TestCase):

    def setUp(self):
        drop_db()
        super().setUp()

    def tearDown(self):
        drop_db()
        super().tearDown()

    def test(self):
        activate_modules('purchase_draft')
        create_company()
        company = get_company()
        create_chart(company)
        accounts = get_accounts(company)

        Party = Model.get('party.party')
        Category = Model.get('product.category')
        Template = Model.get('product.template')
        Uom = Model.get('product.uom')
        Purchase = Model.get('purchase.purchase')
        ShipmentReturn = Model.get('stock.shipment.in.return')
        Move = Model.get('stock.move')
        Invoice = Model.get('account.invoice')

        supplier = Party(name='Supplier')
        supplier.save()
        category = Category(name='Account Category', accounting=True)
        category.account_expense = accounts['expense']
        category.account_revenue = accounts['revenue']
        category.save()
        unit, = Uom.find([('name', '=', 'Unit')])
        template = Template(name='Returned Product', default_uom=unit,
            type='goods', purchasable=True, account_category=category)
        template.save()
        product, = template.products

        purchase = Purchase(party=supplier, invoice_method='order')
        line = purchase.lines.new()
        line.product = product
        line.quantity = -2
        line.unit_price = Decimal('10')
        purchase.click('quote')
        purchase.click('confirm')
        self.assertEqual(purchase.state, 'processing')
        self.assertTrue(purchase.allow_draft)
        shipment, = purchase.shipment_returns
        self.assertEqual(shipment.state, 'waiting')
        move, = shipment.moves
        self.assertEqual(move.quantity, 2)
        self.assertEqual(move.to_location, supplier.supplier_location)
        invoice, = purchase.invoices
        self.assertEqual(invoice.state, 'draft')

        purchase.click('draft')
        self.assertEqual(purchase.state, 'draft')
        self.assertFalse(purchase.shipment_returns)
        self.assertFalse(purchase.moves)
        self.assertFalse(purchase.invoices)
        self.assertFalse(ShipmentReturn.find([('id', '=', shipment.id)]))
        self.assertFalse(Move.find([('id', '=', move.id)]))
        self.assertFalse(Invoice.find([('id', '=', invoice.id)]))
        self.assertEqual(purchase.lines[0].quantity, -2)

        purchase.click('quote')
        purchase.click('confirm')
        self.assertEqual(purchase.state, 'processing')
        shipment, = purchase.shipment_returns
        self.assertEqual(shipment.state, 'waiting')
        move, = shipment.moves
        self.assertEqual(move.quantity, 2)
        invoice, = purchase.invoices
        invoice_line, = invoice.lines
        self.assertEqual(invoice_line.quantity, -2)
