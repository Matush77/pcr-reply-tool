import json
import shutil
import tempfile
import unittest
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from pcr_app import formatting, letter, odt, request_pdf
from pcr_app.automation import Automation

DEMO = Path(__file__).resolve().parents[1] / "demo"
OPTIONS = {
    "full_name": "jana ukázková", "code": "DEMO-1/2026", "request_name": "Žádost", "officer_name": "Karel Vzorný",
    "client_type": "client", "office": "Úřad\nVzorov", "sent_to_collection": False, "collection_agency": "ALFA",
    "collection_date": "", "sent_to_insolvency": False, "insolvency_date": "", "no_payments": False, "draw_date": "",
    "draw_amount": "", "include_damages_section": False, "include_contact_section": False,
    "include_confidentiality_section": False,
}


def exported(name):
    return json.loads((DEMO / f"{name}.json").read_text(encoding="utf-8"))


class Formatting(unittest.TestCase):
    def test_names(self):
        self.assertEqual(formatting.full_name("  JANA  nováková-malá "), "Jana Nováková-Malá")
        self.assertEqual(formatting.folder_name("../jana ukázková"), "Ukázková Jana")
        self.assertEqual(formatting.folder_name("../"), "Bez jména")

    def test_dates(self):
        for text in ("4.5.1991", "4. 5. 1991", "1991-05-04", "04/05/1991"):
            self.assertEqual(formatting.parse_date(text), date(1991, 5, 4))
        self.assertEqual(formatting.czech_date("31. 2. 2026"), "")

    def test_amounts(self):
        for text in ("12 340,50", "12340.50", "12340,5 Kč"):
            self.assertEqual(formatting.parse_amount(text), Decimal("12340.5"))
        for text in ("", None, "abc", "-5", "nan", "1.500,00"):
            self.assertIsNone(formatting.parse_amount(text))


class Request(unittest.TestCase):
    def test_demo_request(self):
        fields = request_pdf.read_request(DEMO / "inbox/zadost.pdf")
        self.assertEqual((fields["code"], fields["full_name"], fields["officer_name"], fields["request_name"]),
                         ("DEMO-1024/ČJ-2026", "Jana Ukázková", "Karel Vzorný", "Žádost o součinnost"))
        self.assertEqual(fields["police_office_lines"][1], "Obvodní oddělení Vzorov")

    def test_other_pdf_is_not_a_request(self):
        self.assertIsNone(request_pdf.read_request(DEMO / "inbox/smlouva.pdf"))


class Letter(unittest.TestCase):
    def text(self, **changes):
        return str(letter.build_letter(exported("client"), exported("address"), OPTIONS | changes)[1])

    def test_loan_is_left_out_for_someone_who_is_not_a_client(self):
        self.assertIn("700100", self.text())
        text = self.text(client_type="not_client")
        self.assertNotIn("700100", text)
        self.assertIn("nemá žádnou smlouvu", text)

    def test_optional_facts(self):
        self.assertNotIn("agentura", self.text())
        self.assertIn("agentura BETA", self.text(sent_to_collection=True, collection_agency="BETA", collection_date="1. 2. 2026"))
        self.assertIn("Důvěrnost", self.text(include_confidentiality_section=True))

    def test_missing_fields(self):
        client = exported("client")
        self.assertEqual(letter.missing_fields(client, exported("address"), "client"), [])
        client["phone"], client["loan"]["limit"] = "", "?"
        self.assertEqual(letter.missing_fields(client, exported("address"), "client"), ["telefon", "výše úvěru"])
        self.assertEqual(letter.missing_fields(client, exported("address"), "not_client"), ["telefon"])

    def test_client_text_cannot_change_the_document(self):
        filled = odt.fill('<a xmlns:text="t"><text:p>{{SECTIONS}}</text:p>{{CODE}}</a>', {"CODE": "<b>{{CODE}}"},
                          [("T", ["{{CODE}} & \\1"])])
        self.assertIn("&lt;b&gt;{{CODE}}", filled)
        self.assertIn("{{CODE}} &amp; \\1", filled)


class Files(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        shutil.copytree(DEMO / "inbox", root / "inbox")
        self.app = Automation(root / "inbox", root / "out")
        for name in ("client", "address"):
            self.app.import_text((DEMO / f"{name}.json").read_text(encoding="utf-8"))

    def test_import_refuses_other_text(self):
        for text in ("ahoj", "[]", '{"type": "client"}', '{"type": "x"}'):
            with self.assertRaises(ValueError):
                self.app.import_text(text)

    def test_letters_are_numbered_and_folder_can_be_new(self):
        names = [self.app.create_letter(OPTIONS).name for _ in range(2)]
        self.assertEqual(names, ["Odpověď 1.odt", "Odpověď 2.odt"])
        self.assertEqual(self.app.create_letter(OPTIONS, new_folder=True).parent.name, "Ukázková Jana 2")
        with zipfile.ZipFile(self.app.output / "Ukázková Jana/Odpověď 1.odt") as saved:
            self.assertNotIn("{{", saved.read("content.xml").decode("utf-8"))

    def test_attachments_are_copied_once_and_without_the_request(self):
        folder = self.app.create_letter(OPTIONS).parent
        self.assertEqual(self.app.collect_attachments(folder), ["Příloha 1.pdf", "Příloha 2.pdf"])
        self.assertEqual(self.app.collect_attachments(folder), [])

    def test_new_client_ignores_older_requests(self):
        self.assertEqual(len(self.app.new_pdfs()), 3)
        self.app.skip_current_pdfs()
        self.assertEqual(self.app.new_pdfs(), [])


if __name__ == "__main__":
    unittest.main()
