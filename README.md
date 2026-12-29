# PCR Reply Tool

A desktop tool that helps a loan company answer requests from the police (PČR) and courts. It reads the request PDF, fills the form, and creates the reply as an editable document in the client's folder.

**The problem:** the police ask a loan company about a person, and every request needs a formal reply. By hand, that means copying from the request and from the company's system, and one mix-up sends out someone else's data.

**The solution:** the tool fills in the form from the request, takes the client's data from an export, refuses data of a different person, and writes the letter.

![The window with a request that was read and both exports loaded](docs/window.png)

> **Portfolio version.** I adapted this tool only to show my work: the letter, optional sections, agencies, company and all data are made up. It does not show any company's real process.

## What it does

1. Notices a new request PDF in the inbox and fills in the client, reference number, subject, officer and office.
2. Takes the client and address exports (JSON) from the clipboard.
3. Checks that the data belong to the person in the request, and lists what is missing.
4. Creates a numbered ODT reply. Loan details are left out for someone who is not a client.
5. Copies the other inbox files to the client's folder as numbered attachments.

The interface is in Czech, because its users are.

## The result

Made from the sample request and the two sample exports:

![The finished reply: recipient, reference number, loan and contact details](docs/reply.png)

## Run the desktop app

It runs on Linux (tested on Ubuntu) and needs no Python packages:

```bash
sudo apt install python3-tk poppler-utils
python3 main.py
```

1. The sample request loads by itself and fills the upper fields.
2. Open `demo/client.json`, select all and copy. The first button turns green: **Data klienta načtena** (client data loaded).
3. Do the same with `demo/address.json`. The second button turns green: **Adresa načtena** (address loaded).
4. Click **Vytvořit formulář** (create the reply). The letter is in `out/Ukázková Jana/`.
5. Click **Zpracovat dokumenty** (process documents) to add the attachments to the same folder.

To see a check at work, change the client's name in the window and create the reply again: the tool refuses, because the data belong to someone else.

## Where to look in the code

| File | What it does |
|---|---|
| [`request_pdf.py`](pcr_app/request_pdf.py) | reads the request |
| [`letter.py`](pcr_app/letter.py) | decides what the reply says |
| [`odt.py`](pcr_app/odt.py) | fills the template |
| [`automation.py`](pcr_app/automation.py) | imports, folders and attachments |
| [`gui.py`](pcr_app/gui.py), [`widgets.py`](pcr_app/widgets.py) | the window |

## Design decisions

- **Reading is a proposal.** Values from the PDF only fill empty fields, and the user checks them. A value that was not found stays empty.
- **No mixed-up clients.** Exports of a different person are refused, and **Nový klient** clears everything, including requests already in the inbox.
- **Nothing is overwritten.** Letters and attachments get the next free number.
- **Data are text, never markup.** Client data cannot change the document or act as another placeholder.
- **Questions stay in the window.** They open over the buttons instead of in a separate dialog, and simple mistakes are marked in the field.

## Limits

Scanned requests have no text, so their fields are filled in by hand. The parser expects the labels used in the sample request.

## Tests

```bash
python3 -m unittest discover -s tests -t . -v
```

Three tests drive the real window. They are skipped without a display. `tools/make_demo.py` rebuilds the template and samples (needs LibreOffice).

Built with Claude Code.
