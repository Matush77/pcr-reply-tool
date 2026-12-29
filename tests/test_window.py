"""Drives the real window. Skipped where there is no display."""
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path

from pcr_app.gui import PCRGuiApp

DEMO = Path(__file__).resolve().parents[1] / "demo"


class Window(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        shutil.copytree(DEMO / "inbox", self.folder / "inbox")
        self.app = PCRGuiApp(self.root, self.folder / "inbox", self.folder / "out")
        self.addCleanup(self.app._on_close)

    answered = False

    def wait(self, condition):
        """Runs the real main loop, which the app's worker threads need, until the condition holds."""
        end = time.monotonic() + 10

        def check():
            if condition() or time.monotonic() > end:
                self.root.quit()
            else:
                self.root.after(10, check)

        check_id = self.root.after(0, check)
        self.root.mainloop()
        self.root.after_cancel(check_id)
        self.assertTrue(condition(), self.app.status_var.get())

    def answer_panel(self):
        """Answers an open question; the main loop cannot end while the app waits for the answer."""
        if getattr(self.app, "panel", None) is None:
            return self.answered
        self.app._close_panel("ok")
        self.answered = True
        return True

    def load(self, name):
        self.root.clipboard_clear()
        self.root.clipboard_append((DEMO / f"{name}.json").read_text(encoding="utf-8"))
        self.app._import_clipboard_payload(name)

    def test_from_request_to_letter(self):
        self.wait(lambda: self.app.request_pdf_imported)
        self.assertEqual(self.app.full_name_var.get(), "Jana Ukázková")
        self.app._on_start()
        self.assertIn("export klienta", self.app.status_var.get())
        self.load("client")
        self.load("address")
        self.app.collection_enabled_var.set(True)
        self.app._toggle_collection_fields()
        self.app._on_start()
        self.assertIn("povinné", self.app.status_var.get())
        self.app.collection_date_var.set("1.2.2026")
        self.app._on_start()
        self.wait(lambda: self.app.status_var.get() == "Formulář vytvořen.")
        self.assertTrue((self.folder / "out/Ukázková Jana/Odpověď 1.odt").exists())

        self.app._on_copy_table_row()
        self.assertEqual(self.root.clipboard_get(), "DEMO-1024/ČJ-2026\tJana Ukázková\tŽádost o součinnost")
        self.app._on_process_documents()
        self.wait(self.answer_panel)
        self.assertTrue((self.folder / "out/Ukázková Jana/Příloha 2.pdf").exists())

    def test_data_of_another_client_are_refused(self):
        self.wait(lambda: self.app.request_pdf_imported)
        self.load("client")
        self.load("address")
        self.app.full_name_var.set("Petr Jiný")
        self.app._on_start()
        self.assertIn("jinému klientovi", self.app.status_var.get())
        self.assertFalse((self.folder / "out").exists())

    def test_new_client_clears_everything(self):
        self.wait(lambda: self.app.request_pdf_imported)
        self.load("client")
        self.app._on_new_client()
        self.assertEqual((self.app.full_name_var.get(), self.app.automation.client), ("", {}))


if __name__ == "__main__":
    unittest.main()
