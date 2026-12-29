"""Reads the request PDF: who is asking, under which reference, and about whom."""
import re
import subprocess

_FIELDS = {
    "code": re.compile(r"^\s*Č\.\s*j\.\s*:\s*(\S.*?)\s*$", re.M),
    "request_name": re.compile(r"^\s*Věc\s*:\s*(\S.*?)\s*$", re.M),
    "officer_name": re.compile(r"^\s*Vyřizuje\s*:\s*(\S.*?)\s*$", re.M),
    "full_name": re.compile(r"\bosob(?:a|u|y|ě|ou)\s*:\s*(.+?)\s*,\s*nar\.", re.S),
}


def pdf_text(path):
    """The text of the PDF, or "" when it has none (a scan) or cannot be read."""
    try:
        result = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.decode("utf-8", "replace") if result.returncode == 0 else ""


def parse_request(text):
    """The form's fields. A field that was not found is "", never a guess."""
    fields = {}
    for name, pattern in _FIELDS.items():
        match = pattern.search(text)
        fields[name] = " ".join(match.group(1).split()) if match else ""
    sender = re.split(r"\n\s*\n", text.strip(), maxsplit=1)[0]
    fields["police_office_lines"] = [" ".join(line.split()) for line in sender.splitlines() if line.strip()]
    return fields


def read_request(path):
    """The fields, or None when the PDF is not a request (no reference number or no person)."""
    fields = parse_request(pdf_text(path))
    return fields if fields["code"] and fields["full_name"] else None
