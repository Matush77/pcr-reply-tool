"""Rebuilds the letter template and the made-up inputs in demo/ (needs LibreOffice)."""
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
MIME = "application/vnd.oasis.opendocument.text"
NAMES = " ".join(f'xmlns:{name}="urn:oasis:names:tc:opendocument:xmlns:{path}:1.0"' for name, path in (
    ("office", "office"), ("text", "text"), ("style", "style"), ("fo", "xsl-fo-compatible")))


def style(name, before, after, left, weight="normal"):
    return (f'<style:style style:name="{name}" style:family="paragraph"><style:paragraph-properties '
            f'fo:margin-top="{before}cm" fo:margin-bottom="{after}cm" fo:margin-left="{left}cm"/>'
            f'<style:text-properties fo:font-family="Liberation Sans" fo:font-size="11pt" fo:font-weight="{weight}"/></style:style>')


STYLES = style("Body", 0, 0.4, 0) + style("Heading", 0.35, 0.1, 0, "bold") + style("Item", 0, 0.05, 0.6)

TEMPLATE = ["Vzorová úvěrová s.r.o.\nUkázková 1, 000 00 Vzorov", "{{RECIPIENT}}",
            "Vaše č. j.: {{CODE}}\nVyřizuje: {{OFFICER}}\nDatum: {{DATE}}", "Věc: {{REQUEST}}",
            "Dobrý den,", "k Vaší žádosti uvádíme údaje z naší evidence:", "{{SECTIONS}}",
            "\nS pozdravem", "Vzorová úvěrová s.r.o."]
REQUEST = ["POLICIE ČESKÉ REPUBLIKY\nObvodní oddělení Vzorov\nSmyšlená 10\n000 00 Vzorov",
           "Č. j.: DEMO-1024/ČJ-2026\nVyřizuje: Karel Vzorný\nVěc: Žádost o součinnost",
           "Dobrý den,", "žádáme o sdělení údajů k osobě: Jana Ukázková, nar. 4. 5. 1991, "
           "zejména zda je Vaším klientem a jaký je stav jejího závazku."]
ATTACHMENTS = {"prehled-splatek": ["Přehled splátek (smyšlená data)", "1. 3. 2026: 1 200,00 Kč\n1. 4. 2026: 1 200,00 Kč"],
               "smlouva": ["Smlouva o úvěru č. 700100 (smyšlená data)", "Výše úvěru: 30 000,00 Kč"]}
CLIENT = {"type": "client", "client_id": "100200", "name": "Jana Ukázková", "born": "1991-05-04",
          "phone": "000 000 001", "email": "jana@example.com",
          "loan": {"number": "700100", "signed": "2026-01-15", "limit": "30000.00", "balance": "28350.50"}}
ADDRESS = {"type": "address", "street": "Smyšlená 25", "zip": "000 00", "city": "Vzorov"}


def write_odt(target, paragraphs):
    body = "".join(f'<text:p text:style-name="Body">{escape(p).replace(chr(10), "<text:line-break/>")}</text:p>'
                   for p in paragraphs)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as odt:
        odt.writestr("mimetype", MIME, zipfile.ZIP_STORED)
        odt.writestr("content.xml", f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {NAMES} '
                     f'office:version="1.2"><office:automatic-styles>{STYLES}</office:automatic-styles>'
                     f"<office:body><office:text>{body}</office:text></office:body></office:document-content>")
        odt.writestr("META-INF/manifest.xml", '<?xml version="1.0" encoding="UTF-8"?><manifest:manifest '
                     'xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                     f'<manifest:file-entry manifest:full-path="/" manifest:media-type="{MIME}"/><manifest:file-entry '
                     'manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')


write_odt(ROOT / "pcr_app/template.odt", TEMPLATE)
for name, data in (("client", CLIENT), ("address", ADDRESS)):
    (ROOT / f"demo/{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
with tempfile.TemporaryDirectory() as folder:
    for name, paragraphs in {"zadost": REQUEST, **ATTACHMENTS}.items():
        source = Path(folder) / f"{name}.odt"
        write_odt(source, paragraphs)
        subprocess.run(["soffice", f"-env:UserInstallation=file://{folder}/profile", "--headless", "--convert-to", "pdf",
                        "--outdir", str(ROOT / "demo/inbox"), str(source)], check=True, timeout=120, capture_output=True)
