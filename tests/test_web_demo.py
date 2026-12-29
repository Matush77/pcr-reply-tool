"""The browser demo in docs/ must write the same letter as the Python code. Skipped without Node.js."""
import itertools
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from pcr_app import formatting, letter

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = """
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify({letters: input.options.map(options => letterSections(input.client, input.address, options)),
  dates: input.dates.map(czechDate), amounts: input.amounts.map(czechAmount), folders: input.names.map(folderName)}));
"""
FLAGS = ("no_payments", "sent_to_collection", "sent_to_insolvency", "include_damages_section", "include_contact_section",
         "include_confidentiality_section")


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class WebDemo(unittest.TestCase):
    def test_same_results_as_python(self):
        page = (ROOT / "docs/index.html").read_text("utf-8")
        logic = page.split('<script id="logic">')[1].split("</script>")[0]
        client, address = (json.loads((ROOT / f"demo/{name}.json").read_text("utf-8")) for name in ("client", "address"))
        base = {"full_name": "jana ukázková", "collection_agency": "BETA", "collection_date": "1. 6. 2026", "office": "", "code": "",
                "insolvency_date": "2. 6. 2026", "draw_date": "15. 1. 2026", "draw_amount": "30 000,00", "request_name": "", "officer_name": ""}
        options = [base | {"client_type": kind} | dict(zip(FLAGS, flags)) for kind in ("client", "not_client")
                   for flags in itertools.product((True, False), repeat=len(FLAGS))]
        dates = ["1. 6. 2026", "2026-02-28", "31. 2. 2026", "29.2.2024", "29.2.2025", "5/4/2026", "1.13.2026", "text", ""]
        amounts = ["30 000", "12340.5", "12340,50", "0", "1234567 Kč", "text", ""]
        names = ["jana ukázková", "../jana ukázková", "../", "Jana Nováková-malá"]
        result = subprocess.run(["node", "-e", logic + SCRIPT], capture_output=True, text=True, check=True, timeout=30,
                                input=json.dumps({"client": client, "address": address, "options": options, "dates": dates,
                                                  "amounts": amounts, "names": names}))
        web = json.loads(result.stdout)
        python = json.loads(json.dumps([letter.build_letter(client, address, option)[1] for option in options]))
        self.assertEqual(web["letters"], python)
        self.assertEqual(web["dates"], [formatting.czech_date(value) for value in dates])
        self.assertEqual(web["amounts"], [formatting.czech_amount(value) for value in amounts])
        self.assertEqual(web["folders"], [formatting.folder_name(value) for value in names])


if __name__ == "__main__":
    unittest.main()
