import unittest
from datetime import date
from decimal import Decimal

from docextract import (
    FIELDS,
    Invoice,
    LineItem,
    RegexExtractor,
    evaluate,
    fill_derivable,
    parse_amount,
    parse_date,
    score,
    validate,
)
from samples import SAMPLES

D = Decimal


def sample(sample_id):
    return next(s for s in SAMPLES if s["id"] == sample_id)


class ParseAmountTest(unittest.TestCase):
    def test_formats(self):
        cases = {
            "USD 1,250.00": D("1250.00"),
            "2.500,00 EUR": D("2500.00"),
            "509,20": D("509.20"),
            "$2,430.00": D("2430.00"),
            "PKR 130,000.00": D("130000.00"),
            "VAT (20%): 166.00": D("166.00"),
            "0.00": D("0.00"),
            "£28.00": D("28.00"),
        }
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_amount(text), want)

    def test_no_number(self):
        self.assertIsNone(parse_amount("INVOICE"))


class ParseDateTest(unittest.TestCase):
    def test_supported_formats(self):
        cases = {
            "2026-03-14": date(2026, 3, 14),
            "03.02.2026": date(2026, 2, 3),
            "21/01/2026": date(2026, 1, 21),
            "March 9, 2026": date(2026, 3, 9),
            "Jan 5, 2026": date(2026, 1, 5),
            "12 February 2026": date(2026, 2, 12),
        }
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_date(text), want)

    def test_ordinals(self):
        cases = {
            "14th March 2026": date(2026, 3, 14),
            "1st Feb 2026": date(2026, 2, 1),
            "March 22nd, 2026": date(2026, 3, 22),
            "3RD JAN 2026": date(2026, 1, 3),
        }
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_date(text), want)

    def test_day_above_12_settles_the_order(self):
        self.assertEqual(parse_date("03/14/2026"), date(2026, 3, 14))
        self.assertEqual(parse_date("14/03/2026"), date(2026, 3, 14))
        self.assertEqual(parse_date("12.31.2026"), date(2026, 12, 31))

    def test_ambiguous_numeric_date_follows_day_first(self):
        self.assertEqual(parse_date("03/04/2026"), date(2026, 4, 3))
        self.assertEqual(parse_date("03/04/2026", day_first=False), date(2026, 3, 4))

    def test_impossible_dates(self):
        for text in ("31/02/2026", "13/13/2026", "00/05/2026"):
            with self.subTest(text=text):
                self.assertIsNone(parse_date(text))


class ExtractTest(unittest.TestCase):
    def test_clean_invoice(self):
        inv = RegexExtractor()(sample("s01-clean-usd")["text"])
        self.assertEqual(inv.invoice_number, "NW-2026-0142")
        self.assertEqual(inv.invoice_date, date(2026, 3, 14))
        self.assertEqual(inv.supplier, "NORTHWIND TRADERS LTD")
        self.assertEqual(inv.currency, "USD")
        self.assertEqual((inv.subtotal, inv.tax, inv.total), (D("830.00"), D("166.00"), D("996.00")))
        self.assertEqual(len(inv.line_items), 2)
        self.assertEqual(validate(inv), [])

    def test_decimal_comma_and_pipe_table(self):
        inv = RegexExtractor()(sample("s02-decimal-comma-eur")["text"])
        self.assertEqual(inv.supplier, "Kessler Maschinenbau GmbH")
        self.assertEqual(inv.invoice_date, date(2026, 2, 3))
        self.assertEqual(inv.line_items[0].amount, D("2500.00"))
        self.assertEqual(inv.total, D("3189.20"))

    def test_currency_prefers_total_line(self):
        inv = RegexExtractor()(sample("s08-currency-in-note")["text"])
        self.assertEqual(inv.currency, "EUR")

    def test_us_supplier_option(self):
        text = "Invoice No: A-1\nDate: 03/04/2026\nTotal: USD 1.00"
        self.assertEqual(RegexExtractor()(text).invoice_date, date(2026, 4, 3))
        self.assertEqual(RegexExtractor(day_first=False)(text).invoice_date, date(2026, 3, 4))

    def test_label_must_be_a_whole_word(self):
        inv = RegexExtractor()("Taxi fare to site 25.00\nTotal: USD 25.00")
        self.assertIsNone(inv.tax)
        self.assertEqual(inv.total, D("25.00"))


class ArithmeticTest(unittest.TestCase):
    def test_derives_missing_total(self):
        inv = RegexExtractor()(sample("s03-total-cut-off")["text"])
        self.assertIsNone(inv.total)
        self.assertEqual(fill_derivable(inv), ["total"])
        self.assertEqual(inv.total, D("168.00"))

    def test_derives_missing_tax(self):
        inv = RegexExtractor()(sample("s04-no-tax-line-pkr")["text"])
        fill_derivable(inv)
        self.assertEqual(inv.tax, D("23400.00"))

    def test_derives_subtotal_from_lines(self):
        inv = RegexExtractor()(sample("s06-no-subtotal-usd")["text"])
        fill_derivable(inv)
        self.assertEqual(inv.subtotal, D("2250.00"))
        self.assertEqual(validate(inv), [])

    def test_flags_line_that_does_not_add_up(self):
        inv = RegexExtractor()(sample("s09-line-does-not-add-up")["text"])
        issues = validate(inv)
        self.assertEqual(len(issues), 1)
        self.assertIn("line 2", issues[0])

    def test_flags_totals_that_do_not_reconcile(self):
        inv = Invoice(
            invoice_number="X-1", invoice_date=date(2026, 1, 1),
            subtotal=D("100.00"), tax=D("20.00"), total=D("125.00"),
            line_items=[LineItem("Thing", D("1"), D("100.00"), D("100.00"))],
        )
        self.assertEqual(validate(inv), ["100.00 + 20.00 != total 125.00"])

    def test_missing_required_fields(self):
        self.assertEqual(
            validate(Invoice()),
            ["missing invoice_number", "missing invoice_date", "missing total"],
        )


class EvaluateTest(unittest.TestCase):
    def test_score_normalises_case_and_spacing(self):
        inv = Invoice(supplier="NORTHWIND  TRADERS LTD", total=D("996"))
        result = score(inv, {"supplier": "Northwind Traders Ltd", "total": "996.00"})
        self.assertTrue(result["supplier"])
        self.assertTrue(result["total"])

    def test_arithmetic_checks_improve_accuracy(self):
        raw = evaluate(RegexExtractor(), SAMPLES, derive=False)
        checked = evaluate(RegexExtractor(), SAMPLES, derive=True)
        self.assertEqual(raw.documents, len(SAMPLES))
        self.assertGreater(checked.overall, raw.overall)
        self.assertEqual(set(checked.field_accuracy), set(FIELDS))
        self.assertEqual(checked.field_accuracy["invoice_date"], 1.0)


if __name__ == "__main__":
    unittest.main()
