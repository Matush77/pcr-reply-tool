"""What the reply says. The company, the wording and the numbered sections are made up for this demo."""
from datetime import date

from .formatting import czech_amount, czech_date, full_name

OPTIONAL_SECTIONS = (
    ("include_damages_section", "Náhrada škody", "V tomto řízení neuplatňujeme náhradu škody."),
    ("include_contact_section", "Kontakt", "Doplňující dotazy zodpovíme na e-mailu dotazy@example.com."),
    ("include_confidentiality_section", "Důvěrnost",
     "Dokument obsahuje osobní údaje a je určen výhradně adresátovi."),
)


def missing_fields(client, address, client_type):
    """Labels of the values the letter would leave empty."""
    needed = [("datum narození", client.get("born")), ("telefon", client.get("phone")),
              ("e-mail", client.get("email")), ("ulice", address.get("street")), ("obec", address.get("city"))]
    if client_type == "client":
        loan = client.get("loan") or {}
        needed += [("číslo smlouvy", loan.get("number")), ("datum smlouvy", czech_date(loan.get("signed"))),
                   ("výše úvěru", czech_amount(loan.get("limit"))), ("dlužná částka", czech_amount(loan.get("balance")))]
    return [label for label, value in needed if not str(value or "").strip()]


def address_line(address):
    town = " ".join(str(address.get(key) or "").strip() for key in ("zip", "city")).strip()
    return ", ".join(part for part in (str(address.get("street") or "").strip(), town) if part)


def _loan_lines(loan, options):
    lines = [f"Smlouva č. {loan.get('number', '')} byla uzavřena dne {czech_date(loan.get('signed'))}.",
             f"Výše úvěru: {czech_amount(loan.get('limit'))} Kč.",
             f"Aktuální dluh: {czech_amount(loan.get('balance'))} Kč."]
    if options["no_payments"]:
        lines.append(f"Dne {options['draw_date']} bylo vyplaceno {options['draw_amount']} Kč. "
                     "Zatím neevidujeme žádnou splátku.")
    if options["sent_to_collection"]:
        lines.append(f"Vymáháním je od {options['collection_date']} pověřena agentura {options['collection_agency']}.")
    if options["sent_to_insolvency"]:
        lines.append(f"Pohledávka byla přihlášena do insolvenčního řízení dne {options['insolvency_date']}.")
    return lines


def build_letter(client, address, options, today=None):
    """Returns (values for the template's placeholders, [(section title, lines)])."""
    name = full_name(options["full_name"])
    is_client = options["client_type"] == "client"
    values = {
        "RECIPIENT": options["office"], "CODE": options["code"], "DATE": czech_date(today or date.today()),
        "REQUEST": options["request_name"], "OFFICER": options["officer_name"],
    }
    sections = [("Vztah ke společnosti", [
        f"{name}, datum narození {czech_date(client.get('born'))}, "
        + ("má u naší společnosti evidovanou smlouvu o úvěru." if is_client else "u naší společnosti nemá žádnou smlouvu.")])]
    if is_client:
        sections.append(("Úvěr", _loan_lines(client.get("loan") or {}, options)))
    sections.append(("Kontaktní údaje v evidenci", [
        f"Adresa: {address_line(address)}", f"Telefon: {client.get('phone') or ''}", f"E-mail: {client.get('email') or ''}"]))
    sections += [(title, [text]) for key, title, text in OPTIONAL_SECTIONS if options[key]]
    return values, sections
