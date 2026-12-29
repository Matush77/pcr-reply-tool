"""Everything the window does with files and imported data. No Tkinter here."""
import json
import re
import shutil
from pathlib import Path

from . import formatting, letter, odt, request_pdf

TEMPLATE = Path(__file__).with_name("template.odt")
ATTACHMENT_TYPES = {".pdf", ".png", ".jpg", ".jpeg", ".xlsx"}


class Automation:
    def __init__(self, inbox, output):
        self.inbox, self.output = Path(inbox), Path(output)
        self.client_folder = None
        self.request_file = None
        self.clear_imports()
        self.checked_pdfs = set()

    # ------------------------------------------------------------- imported data
    def clear_imports(self):
        self.client, self.address = {}, {}

    def import_text(self, text):
        """Takes one JSON export and returns its kind, "client" or "address". ValueError for anything else."""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise ValueError("Schránka neobsahuje platný JSON.") from error
        kind = data.get("type") if isinstance(data, dict) else None
        if kind == "client" and data.get("client_id"):
            self.client = data
        elif kind == "address":
            self.address = data
        else:
            raise ValueError("JSON není export klienta ani adresy.")
        return kind

    # ------------------------------------------------------------- request PDF
    @staticmethod
    def _signature(path):
        info = path.stat()
        return path.name, info.st_size, info.st_mtime_ns

    def skip_current_pdfs(self):
        """A new client starts: requests that are already in the inbox belong to someone else."""
        self.request_file = None
        self.checked_pdfs = {self._signature(path) for path in self.inbox.glob("*.pdf")}

    def new_pdfs(self):
        return [path for path in sorted(self.inbox.glob("*.pdf")) if self._signature(path) not in self.checked_pdfs]

    def read_request(self, path):
        self.checked_pdfs.add(self._signature(path))
        fields = request_pdf.read_request(path)
        if fields:
            self.request_file = path
        return fields

    # ------------------------------------------------------------- client folder
    def folder_for(self, full_name):
        return self.output / formatting.folder_name(full_name)

    def create_letter(self, options, new_folder=False):
        folder, number = self.folder_for(options["full_name"]), 2
        while new_folder and folder.exists():
            folder = self.output / f"{formatting.folder_name(options['full_name'])} {number}"
            number += 1
        folder.mkdir(parents=True, exist_ok=True)
        target = self._free_path(folder, "Odpověď", ".odt")
        odt.write_letter(TEMPLATE, target, *letter.build_letter(self.client, self.address, options))
        self.client_folder = folder
        return target

    def collect_attachments(self, folder):
        """Copies the inbox files (except requests) into the folder as numbered attachments, each only once."""
        present = {path.read_bytes() for path in folder.glob("Příloha *") if path.is_file()}
        copied = []
        for path in sorted(self.inbox.iterdir()):
            if path.suffix.lower() not in ATTACHMENT_TYPES or path.read_bytes() in present:
                continue
            if path == self.request_file or (path.suffix.lower() == ".pdf" and request_pdf.read_request(path)):
                continue
            target = self._free_path(folder, "Příloha", path.suffix.lower())
            shutil.copy2(path, target)
            copied.append(target.name)
        return copied

    @staticmethod
    def _free_path(folder, label, suffix):
        numbers = [int(match.group(1)) for path in folder.iterdir()
                   if (match := re.fullmatch(rf"{label} (\d+)\.\w+", path.name))]
        return folder / f"{label} {max(numbers, default=0) + 1}{suffix}"
