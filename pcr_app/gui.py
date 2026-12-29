#!/usr/bin/env python3
"""The Tkinter window."""

import os
import threading
import tkinter as tk
import tkinter.font as tkfont
import re
from pathlib import Path
from tkinter import filedialog, ttk

from . import formatting, letter
from .automation import Automation
from .widgets import (
    COLORS,
    RoundedButton,
    RoundedCheckbutton,
    RoundedCombobox,
    RoundedEntry,
    RoundedText,
    SegmentedSwitch,
    StatusBar,
    ui_font,
)


class PCRGuiApp:
    IMPORT_CLIENT_LABEL = "Načíst data klienta"
    IMPORT_CLIENT_LOADED_LABEL = "✓ Data klienta načtena"
    IMPORT_ADDRESS_LABEL = "Načíst adresu"
    IMPORT_ADDRESS_LOADED_LABEL = "✓ Adresa načtena"

    def __init__(self, root, inbox, output):
        self.root = root
        self.root.title("PCR")
        self.root.geometry("760x835")
        self.root.configure(bg="#ffffff")

        self.automation = Automation(inbox, output)
        self.last_client_folder = None
        self.auto_paste_index = 0
        self.last_consumed_clipboard = None
        self.last_clipboard_snapshot = None
        self.is_closing = False
        self.clipboard_poll_after_id = None
        self.client_generation = 0
        self.request_pdf_imported = False
        self.request_pdf_reading = False

        self._build_style()
        self._build_ui()
        self._fit_window_to_content()
        self._clear_clipboard()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Escape>", lambda _event: self._cancel_new_client(), add="+")
        # Copy in source app, then click here to paste into next field.
        self.root.bind_all("<Button-1>", self._on_app_click, add="+")
        self._schedule_clipboard_poll()

    def _fit_window_to_content(self):
        """Keep every field and the status line visible, whatever the display scaling."""
        try:
            self.root.update_idletasks()
            min_height = self.root.winfo_reqheight()
            self.root.minsize(760, min_height)
            self.root.geometry(f"760x{max(835, min_height)}")
        except tk.TclError:
            pass

    def _is_window_alive(self):
        try:
            return not self.is_closing and bool(self.root.winfo_exists())
        except tk.TclError:
            return False

    def _on_close(self):
        self.is_closing = True
        if self.clipboard_poll_after_id is not None:
            try:
                self.root.after_cancel(self.clipboard_poll_after_id)
            except tk.TclError:
                pass
            self.clipboard_poll_after_id = None
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def _schedule_clipboard_poll(self):
        if not self._is_window_alive():
            return
        try:
            self.clipboard_poll_after_id = self.root.after(700, self._poll_inputs)
        except tk.TclError:
            self.clipboard_poll_after_id = None

    def _safe_after(self, delay_ms, callback, *args):
        if not self._is_window_alive():
            return
        try:
            self.root.after(delay_ms, lambda: self._run_if_alive(callback, *args))
        except tk.TclError:
            pass

    def _run_if_alive(self, callback, *args):
        if not self._is_window_alive():
            return
        callback(*args)

    DIALOG_ACCENTS = {
        "error": "#c94444",
        "warning": "#b06d0a",
        "question": "#2078c7",
        "success": "#158a5b",
        "info": "#2078c7",
    }

    def _dialog_accent_color(self, kind):
        return self.DIALOG_ACCENTS.get(kind, self.DIALOG_ACCENTS["info"])

    def _split_dialog_message(self, message):
        """Split a dialog message into a bold heading line and the remaining body text."""
        heading, _newline, body = str(message or "").partition("\n")
        return heading.strip(), body.strip("\n")

    DIALOG_SURFACES = {
        "error": COLORS["danger_soft"],
        "warning": COLORS["warning_soft"],
        "success": COLORS["success_soft"],
    }

    def _show_themed_dialog(self, title, message, kind="error", buttons=(("OK", "ok", "primary"),)):
        """
        Ask or inform in a panel over the action buttons, instead of a
        separate window. The buttons stay in the grid underneath so the form's
        columns keep their widths; the window grows while it is open if the panel needs
        the room. It holds the pointer until answered and returns the chosen
        value like a dialog did (None for Escape). A question still open is
        answered with None first.
        """
        if not self._is_window_alive():
            return None
        self._close_panel(None)

        accent = self._dialog_accent_color(kind)
        surface = self.DIALOG_SURFACES.get(kind, COLORS["info_soft"])
        heading, body_text = self._split_dialog_message(message)
        # Blank lines suit a separate window; here they would only make the panel taller.
        body_text = "\n".join(line for line in body_text.splitlines() if line.strip())

        # No icon: the tint, the border and the coloured title say what kind it is.
        panel = tk.Frame(
            self.action_buttons.master, bg=surface, highlightthickness=1, highlightbackground=accent,
            highlightcolor=accent, padx=20, pady=14,
        )
        panel.columnconfigure(0, weight=1)
        wrapping = []
        for row, (text, font, color) in enumerate(
            ((heading.rstrip(":"), ui_font(12, "bold"), accent), (body_text, ui_font(10), COLORS["text"]))
        ):
            if not text:
                continue
            label = tk.Label(panel, text=text, font=font, fg=color, bg=surface, anchor="w", justify="left")
            label.grid(row=row, column=0, sticky="ew", pady=(0 if row == 0 else 6, 0))
            wrapping.append(label)
        panel.bind(
            "<Configure>",
            lambda event: [label.configure(wraplength=max(event.width - 44, 1)) for label in wrapping],
            add="+",
        )

        button_row = tk.Frame(panel, bg=surface)
        button_row.grid(row=2, column=0, sticky="w", pady=(14, 0))
        panel_buttons = []
        for idx, (label, value, role) in enumerate(buttons):
            button = RoundedButton(
                button_row, text=label, command=lambda selected=value: self._close_panel(selected), role=role
            )
            button.configure(width=14)
            button.grid(row=0, column=idx, padx=(8 if idx else 0, 0))
            panel_buttons.append((button, role))

        default_value = next((value for _label, value, role in buttons if role == "primary"), buttons[0][1])
        for widget in (panel, *(button for button, _role in panel_buttons)):
            widget.bind("<Return>", lambda _event: self._close_panel(default_value))
            widget.bind("<KP_Enter>", lambda _event: self._close_panel(default_value))
            widget.bind("<Escape>", lambda _event: self._close_panel(None))

        done = tk.BooleanVar(master=self.root, value=False)
        self.panel = panel
        self.panel_state = {"done": done, "focus": self._focused_widget(), "height": None}
        panel.grid(
            row=self.action_buttons.grid_info()["row"], column=0, columnspan=4, sticky="nsew", pady=(10, 0)
        )
        panel.lift(self.action_buttons)
        try:
            self.root.update_idletasks()
            needed, height = self.root.winfo_reqheight(), self.root.winfo_height()
            if needed > height:
                self.panel_state["height"] = height
                self.root.geometry(f"{self.root.winfo_width()}x{needed}")
            panel.grab_set()
            next((button for button, role in panel_buttons if role == "primary"), panel_buttons[0][0]).focus_set()
            self.root.wait_variable(done)
        except tk.TclError:
            return None
        return self.panel_state_result

    def _close_panel(self, value):
        panel = getattr(self, "panel", None)
        if panel is None:
            return
        state = self.panel_state
        self.panel = None
        self.panel_state_result = value
        try:
            panel.grab_release()
            panel.destroy()
            if state["height"] is not None:
                self.root.geometry(f"{self.root.winfo_width()}x{state['height']}")
            if state["focus"] is not None and state["focus"].winfo_exists():
                state["focus"].focus_set()
        except tk.TclError:
            pass
        state["done"].set(True)

    def _focused_widget(self):
        try:
            return self.root.focus_get()
        except (KeyError, tk.TclError):
            return None

    def _is_inside(self, container, widget):
        if container is None:
            return False
        path, container_path = str(widget), str(container)
        return path == container_path or path.startswith(container_path + ".")

    def _is_inside_panel(self, widget):
        return self._is_inside(getattr(self, "panel", None), widget)

    def _is_autopaste_target(self, widget):
        return any(self._is_inside(target, widget) for target in self._get_autopaste_targets())

    def _show_error(self, title, message):
        return self._show_themed_dialog(title, message, kind="error", buttons=(("OK", "ok", "primary"),))

    def _show_info(self, title, message, kind="info"):
        return self._show_themed_dialog(title, message, kind=kind, buttons=(("OK", "ok", "primary"),))

    def _ask_yes_no_cancel(self, title, message):
        return self._show_themed_dialog(
            title,
            message,
            kind="question",
            buttons=(
                ("Ano", True, "primary"),
                ("Ne", False, "neutral"),
                ("Zrušit", None, "neutral"),
            ),
        )

    def _clear_clipboard(self):
        try:
            self.root.clipboard_clear()
            self.root.update()
        except tk.TclError:
            pass

    def _build_style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure("App.TFrame", background="#ffffff")
        style.configure("Card.TFrame", background="#ffffff", relief="flat")

        style.configure(
            "Title.TLabel",
            background="#ffffff",
            foreground="#0f3559",
            font=ui_font(15, "bold"),
        )
        style.configure(
            "Field.TLabel",
            background="#ffffff",
            foreground="#1f3f5b",
            font=ui_font(10, "bold"),
        )

        style.configure(
            "Primary.TButton",
            font=ui_font(10, "bold"),
            background="#2078c7",
            foreground="#ffffff",
            borderwidth=0,
            focusthickness=0,
            padding=(14, 9),
        )
        style.map(
            "Primary.TButton",
            background=[("active", "#135ea0"), ("pressed", "#0f4f88")],
        )

        style.configure(
            "NewClient.TButton",
            font=ui_font(10, "bold"),
            background="#d8ebfb",
            foreground="#10436f",
            borderwidth=0,
            focusthickness=0,
            padding=(14, 9),
        )
        style.map(
            "NewClient.TButton",
            background=[("active", "#cce3fa"), ("pressed", "#b7d7f6")],
            foreground=[("active", "#0e3a61"), ("pressed", "#0c3151")],
        )

        style.configure(
            "Mode.Toolbutton",
            font=ui_font(10, "bold"),
            background="#e8f2fb",
            foreground="#15436a",
            borderwidth=0,
            focusthickness=0,
            padding=(10, 6),
        )
        style.map(
            "Mode.Toolbutton",
            background=[
                ("selected", "#1e73be"),
                ("active", "#d6e9f9"),
            ],
            foreground=[
                ("selected", "#ffffff"),
                ("active", "#123d62"),
            ],
        )

        style.configure(
            "TButton",
            font=ui_font(10),
            background="#e6edf5",
            foreground="#173955",
            borderwidth=0,
            focusthickness=0,
            padding=(14, 9),
        )
        style.map(
            "TButton",
            background=[("active", "#d8e5f0"), ("pressed", "#cbdbea"), ("disabled", "#edf2f7")],
            foreground=[("disabled", "#7c8fa3")],
        )

        style.configure(
            "TCheckbutton",
            background="#ffffff",
            foreground="#1f3f5b",
            font=ui_font(11),
            padding=(0, 4),
        )

        style.configure(
            "TCombobox",
            fieldbackground="#ffffff",
            background="#ffffff",
            foreground="#153754",
            padding=5,
        )
        # Match RoundedEntry: thin light-blue border, flat arrow, focus-blue border when active.
        style.configure(
            "Rounded.TCombobox",
            fieldbackground=COLORS["bg"],
            background=COLORS["bg"],
            foreground=COLORS["text"],
            bordercolor=COLORS["border"],
            lightcolor=COLORS["bg"],
            darkcolor=COLORS["bg"],
            arrowcolor=COLORS["text"],
            borderwidth=1,
            relief="flat",
            arrowsize=13,
            padding=(8, 4, 4, 4),
        )
        style.map(
            "TCombobox",
            fieldbackground=[("disabled", "#e7edf4"), ("readonly", "#ffffff")],
            background=[("disabled", "#e7edf4"), ("readonly", "#ffffff")],
            foreground=[("disabled", "#7c8fa3"), ("readonly", "#153754")],
            selectbackground=[("disabled", "#e7edf4"), ("readonly", "#ffffff")],
            selectforeground=[("disabled", "#7c8fa3"), ("readonly", "#153754")],
        )
        style.map(
            "Rounded.TCombobox",
            fieldbackground=[("disabled", COLORS["disabled_bg"]), ("readonly", COLORS["bg"])],
            background=[("disabled", COLORS["disabled_bg"]), ("readonly", COLORS["bg"])],
            foreground=[("disabled", COLORS["disabled_text"]), ("readonly", COLORS["text"])],
            selectbackground=[("disabled", COLORS["disabled_bg"]), ("readonly", COLORS["bg"])],
            selectforeground=[("disabled", COLORS["disabled_text"]), ("readonly", COLORS["text"])],
            bordercolor=[("focus", COLORS["focus"]), ("active", COLORS["focus"])],
            lightcolor=[("disabled", COLORS["disabled_bg"])],
            darkcolor=[("disabled", COLORS["disabled_bg"])],
            arrowcolor=[("disabled", COLORS["disabled_text"])],
        )
        # Drop-down list in the same font and colours as the rest of the form.
        self.root.option_add("*TCombobox*Listbox.font", ui_font(10))
        self.root.option_add("*TCombobox*Listbox.foreground", COLORS["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", COLORS["primary"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

    def _build_ui(self):
        # Status bar: one line at the bottom of the window with the latest event.
        self.status_var = tk.StringVar(value="Připraveno")
        self.status_bar = StatusBar(self.root, self.status_var, inset=20)
        self.status_bar.pack(side="bottom", fill="x")

        # A thin blue strip along the top edge.
        tk.Frame(self.root, bg=COLORS["primary"], height=4).pack(side="top", fill="x")

        outer = ttk.Frame(self.root, style="App.TFrame", padding=0)
        outer.pack(fill="both", expand=True)

        card = ttk.Frame(outer, style="Card.TFrame", padding=20)
        card.pack(fill="both", expand=True)

        for col in range(4):
            card.columnconfigure(col, weight=1)

        ttk.Label(card, text="PCR", style="Title.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.full_name_var = tk.StringVar()
        self._clean_on_change(self.full_name_var, self._remove_trailing_client_name_comma)
        self.code_var = tk.StringVar()
        self.request_name_var = tk.StringVar()
        self._clean_on_change(self.request_name_var, self._join_request_name_lines)
        self.officer_name_var = tk.StringVar()
        self.authority_type_var = tk.StringVar(value="pcr")
        self.client_type_var = tk.StringVar(value="client")

        self.collection_enabled_var = tk.BooleanVar(value=False)
        self.collection_agency_var = tk.StringVar(value="ALFA")
        self.collection_date_var = tk.StringVar()

        self.insolvency_enabled_var = tk.BooleanVar(value=False)
        self.insolvency_date_var = tk.StringVar()
        self.no_payments_var = tk.BooleanVar(value=False)
        self.draw_date_var = tk.StringVar()
        self.draw_amount_var = tk.StringVar()
        self.include_damages_section_var = tk.BooleanVar(value=False)
        self.include_contact_section_var = tk.BooleanVar(value=False)
        self.include_confidentiality_section_var = tk.BooleanVar(value=False)

        self.authority_type_switch = SegmentedSwitch(
            card,
            variable=self.authority_type_var,
            options=(("pcr", "PČR"), ("court", "Soud")),
            width=116,
        )
        self.authority_type_switch.grid(row=0, column=1, sticky="e", pady=(0, 8), padx=(0, 10))

        self.client_type_switch = SegmentedSwitch(
            card,
            variable=self.client_type_var,
            options=(("client", "Klient"), ("not_client", "Není klient")),
        )
        self.client_type_switch.grid(row=0, column=2, columnspan=2, sticky="e", pady=(0, 8))

        self._section_heading(card, 1, "Klient a žádost", COLORS["primary"], first=True)
        self.full_name_entry = self._entry(card, "Jméno klienta", self.full_name_var, 2, 0, colspan=2)
        self.code_entry = self._entry(card, "Číslo jednací", self.code_var, 2, 2, colspan=2)
        self.request_name_entry = self._entry(card, "Název žádosti", self.request_name_var, 4, 0, colspan=2)
        self.officer_name_entry = self._entry(card, self._officer_label(), self.officer_name_var, 4, 2, colspan=2)
        # The police have an officer, a court a clerk: the label follows the switch.
        self.authority_type_var.trace_add(
            "write", lambda *_args: self.officer_name_entry.label.configure(text=self._officer_label())
        )

        # The heading names the field, so the address box has no label of its own.
        self._section_heading(card, 6, "Útvar", "#19a3b8")
        self.police_text = RoundedText(card, height=4, font=ui_font(11))
        self.police_text.grid(row=7, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        self.police_text.bind("<Tab>", self._focus_next)
        self.police_text.bind("<Shift-Tab>", self._focus_prev)
        self._bind_select_all_widget(self.police_text)
        self._bind_autopaste_focus_widget(self.police_text)

        self._section_heading(card, 8, "Obsah odpovědi", "#7b61d6")
        status_frame = ttk.Frame(card, style="Card.TFrame")
        # Clicks in here are for these rows' own fields, never click-to-paste.
        self.option_rows = status_frame
        status_frame.grid(row=9, column=0, columnspan=4, sticky="ew", pady=(4, 0))
        status_frame.columnconfigure(0, weight=0, minsize=235)
        status_frame.columnconfigure(1, weight=0)
        status_frame.columnconfigure(2, weight=1)
        status_frame.columnconfigure(3, weight=0)
        # The date and amount column keeps room for "24. 8. 2026" and "12 340".
        status_frame.columnconfigure(4, weight=1, minsize=118)

        RoundedCheckbutton(
            status_frame,
            text="Odesláno inkasní agentuře",
            variable=self.collection_enabled_var,
            command=self._toggle_collection_fields,
        ).grid(row=0, column=0, sticky="w", padx=(0, 14), pady=3)

        ttk.Label(status_frame, text="Agentura", style="Field.TLabel").grid(row=0, column=1, sticky="w", pady=3)
        # All three agencies in view and one click away, instead of a dropdown.
        self.collection_agency_switch = SegmentedSwitch(
            status_frame,
            variable=self.collection_agency_var,
            options=(("ALFA", "ALFA"), ("BETA", "BETA"), ("GAMA", "GAMA")),
            width=168,
        )
        self.collection_agency_switch.set_enabled(False)
        self.collection_agency_switch.grid(row=0, column=2, sticky="w", padx=(8, 12), pady=3)

        ttk.Label(status_frame, text="Datum", style="Field.TLabel").grid(row=0, column=3, sticky="w", pady=3)
        self.collection_date_entry = self._plain_entry_widget(
            status_frame, self.collection_date_var, state="disabled"
        )
        self.collection_date_entry.configure(width=12)
        self.collection_date_entry.grid(row=0, column=4, sticky="ew", padx=(8, 0), pady=3)

        RoundedCheckbutton(
            status_frame,
            text="Odesláno do insolvence",
            variable=self.insolvency_enabled_var,
            command=self._toggle_insolvency_fields,
        ).grid(row=1, column=0, sticky="w", padx=(0, 14), pady=3)

        ttk.Label(status_frame, text="Datum insolvence", style="Field.TLabel").grid(
            row=1, column=1, sticky="w", pady=3
        )
        self.insolvency_date_entry = self._plain_entry_widget(
            status_frame, self.insolvency_date_var, state="disabled"
        )
        self.insolvency_date_entry.configure(width=12)
        self.insolvency_date_entry.grid(
            row=1, column=2, columnspan=3, sticky="ew", padx=(8, 0), pady=3
        )

        RoundedCheckbutton(
            status_frame,
            text="Klient zatím nic nesplatil",
            variable=self.no_payments_var,
            command=self._toggle_draw_fields,
        ).grid(row=2, column=0, sticky="w", padx=(0, 14), pady=3)

        ttk.Label(status_frame, text="Datum čerpání", style="Field.TLabel").grid(
            row=2, column=1, sticky="w", pady=3
        )
        self.draw_date_entry = self._plain_entry_widget(
            status_frame, self.draw_date_var, state="disabled"
        )
        self.draw_date_entry.configure(width=12)
        self.draw_date_entry.grid(row=2, column=2, sticky="ew", padx=(8, 12), pady=3)

        ttk.Label(status_frame, text="Částka", style="Field.TLabel").grid(
            row=2, column=3, sticky="w", pady=3
        )
        self.draw_amount_entry = self._plain_entry_widget(
            status_frame, self.draw_amount_var, state="disabled"
        )
        self.draw_amount_entry.configure(width=12)
        self.draw_amount_entry.grid(row=2, column=4, sticky="ew", padx=(8, 0), pady=3)

        # The option rows take their width from the form, never the other way round,
        # so the wider agency switch does not shift the fields above.
        status_frame.update_idletasks()
        status_frame.configure(height=status_frame.winfo_reqheight())
        status_frame.grid_propagate(False)

        RoundedCheckbutton(
            card,
            text="Přidat sekci o náhradě škody",
            variable=self.include_damages_section_var,
        ).grid(row=10, column=0, columnspan=4, sticky="w", pady=3)

        RoundedCheckbutton(
            card,
            text="Přidat sekci s kontaktem na firmu",
            variable=self.include_contact_section_var,
        ).grid(row=11, column=0, columnspan=4, sticky="w", pady=3)

        RoundedCheckbutton(
            card,
            text="Přidat sekci o důvěrnosti osobních údajů",
            variable=self.include_confidentiality_section_var,
        ).grid(row=12, column=0, columnspan=4, sticky="w", pady=3)

        button_row = ttk.Frame(card, style="Card.TFrame")
        button_row.grid(row=13, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        # A question or a notice covers this row while it is open.
        self.action_buttons = button_row
        for col in range(3):
            button_row.columnconfigure(col, weight=1, uniform="action_buttons")

        self.import_client_button = RoundedButton(
            button_row,
            text=self.IMPORT_CLIENT_LABEL,
            command=self._on_import_client_data,
            role="info",
        )
        self.import_client_button.grid(row=0, column=0, sticky="ew", padx=(0, 10), pady=(0, 10))

        self.import_address_button = RoundedButton(
            button_row,
            text=self.IMPORT_ADDRESS_LABEL,
            command=self._on_import_address_data,
            role="info",
        )
        self.import_address_button.grid(row=0, column=1, sticky="ew", padx=5, pady=(0, 10))

        self.start_button = RoundedButton(
            button_row,
            text="Vytvořit formulář",
            command=self._on_start,
            role="primary",
        )
        self.start_button.grid(row=0, column=2, sticky="ew", padx=(10, 0), pady=(0, 10))

        self.process_button = RoundedButton(
            button_row,
            text="Zpracovat dokumenty",
            command=self._on_process_documents,
            role="violet",
        )
        self.process_button.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=(0, 10))

        self.sheet_copy_button = RoundedButton(
            button_row,
            text="Kopírovat do tabulky",
            command=self._on_copy_table_row,
            role="soft",
        )
        self.sheet_copy_button.grid(row=1, column=1, sticky="ew", padx=5, pady=(0, 10))

        self.confirmation_copy_button = RoundedButton(
            button_row,
            text="Kopírovat poznámku",
            command=self._on_copy_confirmation,
            role="soft",
        )
        self.confirmation_copy_button.grid(row=1, column=2, sticky="ew", padx=(10, 0), pady=(0, 10))

        self.new_client_button = RoundedButton(
            button_row,
            text="Nový klient",
            command=self._ask_new_client,
            role="neutral",
        )
        self.new_client_button.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(0, 5))

        # Nový klient clears the form, so the button itself asks first: the same
        # bar split into Vymazat formulář | Zrušit, joined, half each.
        self.new_client_confirm = tk.Frame(button_row, bg=COLORS["bg"])
        # Its size comes from the cell, never from its contents, so the columns stay put.
        self.new_client_confirm.grid_propagate(False)
        self.new_client_confirm.rowconfigure(0, weight=1)
        self.new_client_confirm.columnconfigure((0, 1), weight=1, uniform="new_client_confirm")
        for column, (text, command, role) in enumerate((
            ("Vymazat formulář", self._confirm_new_client, "primary"),
            ("Zrušit", self._cancel_new_client, "neutral_strong"),
        )):
            RoundedButton(self.new_client_confirm, text=text, command=command, role=role).grid(
                row=0, column=column, sticky="nsew"
            )
        self.new_client_confirm_after_id = None

        RoundedButton(button_row, text="Konec", command=self._on_close, role="neutral").grid(
            row=2, column=2, sticky="ew", padx=(10, 0)
        )

    def _reject(self, message, widget=None):
        """
        A simple mistake: say it in the status bar instead of a dialog, and put
        the cursor in the field to fix, outlined red until it changes.
        """
        self._set_status(message, error=True)
        if widget is None:
            return
        try:
            if hasattr(widget, "set_invalid"):
                widget.set_invalid(True)
            widget.focus_set()
        except tk.TclError:
            pass

    def _set_status(self, message, copied=False, error=False):
        """Show the latest event in the status bar; a copy flashes green, an error red."""
        self.status_var.set(message)
        status_bar = getattr(self, "status_bar", None)
        if status_bar is not None and (copied or error):
            status_bar.flash("error" if error else "copied")

    def _section_heading(self, parent, row, title, color, first=False):
        """A section title with a short coloured stripe on its left, over the full width."""
        heading = tk.Frame(parent, bg="#ffffff")
        heading.grid(row=row, column=0, columnspan=4, sticky="ew", pady=(2 if first else 14, 0))
        tk.Frame(heading, bg=color, width=4, height=18).pack(side="left", padx=(0, 9))
        tk.Label(heading, text=title, font=ui_font(12, "bold"), fg="#0f3456", bg="#ffffff").pack(side="left")
        return heading

    def _officer_label(self):
        """'Jméno policisty' for the police, 'Jméno referenta' for a court."""
        court = getattr(self, "authority_type_var", None) is not None and self.authority_type_var.get() == "court"
        return "Jméno referenta" if court else "Jméno policisty"

    def _entry(self, parent, label, variable, row, col, colspan=1):
        horizontal_pad = (8, 0) if colspan == 2 and col > 0 else (0, 8)
        label_widget = ttk.Label(parent, text=label, style="Field.TLabel")
        label_widget.grid(
            row=row,
            column=col,
            columnspan=colspan,
            sticky="w",
            padx=horizontal_pad,
            pady=(6, 2),
        )
        entry = self._plain_entry_widget(parent, variable, font=ui_font(11))
        entry.grid(
            row=row + 1,
            column=col,
            columnspan=colspan,
            sticky="ew",
            padx=horizontal_pad,
            ipady=4,
        )
        entry.label = label_widget
        return entry

    def _plain_entry_widget(self, parent, variable, state="normal", font=None):
        entry = RoundedEntry(parent, variable, state=state, font=font or ui_font(10))
        self._bind_select_all_widget(entry)
        self._bind_autopaste_focus_widget(entry)
        return entry

    def _bind_select_all_widget(self, widget):
        widget.bind("<Control-a>", self._select_all_text, add="+")
        widget.bind("<Control-A>", self._select_all_text, add="+")

    def _bind_autopaste_focus_widget(self, widget):
        widget.bind("<FocusIn>", self._on_field_focus, add="+")

    def _select_all_text(self, event):
        widget = event.widget
        if isinstance(widget, tk.Text):
            widget.tag_add("sel", "1.0", "end-1c")
            widget.mark_set("insert", "1.0")
            widget.see("insert")
            return "break"

        try:
            widget.selection_range(0, "end")
        except Exception:
            try:
                widget.select_range(0, "end")
            except Exception:
                return "break"

        try:
            widget.icursor("end")
        except Exception:
            pass
        return "break"

    def _get_autopaste_targets(self):
        targets = [
            self.full_name_entry,
            self.code_entry,
            self.request_name_entry,
            self.officer_name_entry,
            self.police_text,
        ]

        active_targets = []
        for widget in targets:
            try:
                if str(widget.cget("state")) == "disabled":
                    continue
            except Exception:
                pass
            active_targets.append(widget)

        return active_targets

    def _on_field_focus(self, event):
        targets = self._get_autopaste_targets()
        for idx, widget in enumerate(targets):
            if (
                widget is event.widget
                or getattr(widget, "entry", None) is event.widget
                or getattr(widget, "text", None) is event.widget
                or getattr(widget, "combo", None) is event.widget
            ):
                # If current field already has content, jump to the next empty one.
                next_idx = self._find_next_empty_target_index(targets, idx)
                self.auto_paste_index = next_idx if next_idx is not None else idx
                break

    def _widget_value_text(self, widget):
        try:
            if isinstance(widget, tk.Text) or isinstance(widget, RoundedText):
                return widget.get("1.0", "end").strip()
            return str(widget.get()).strip()
        except Exception:
            return ""

    def _find_next_empty_target_index(self, targets, start_index):
        if not targets:
            return None
        
        start_index = max(0, min(start_index, len(targets) - 1))
        for idx in range(start_index, len(targets)):
            if not self._widget_value_text(targets[idx]):
                return idx
        return None

    def _set_widget_value(self, widget, value):
        if widget is self.full_name_entry:
            value = self._clean_client_name_text(value)

        if isinstance(widget, tk.Text) or isinstance(widget, RoundedText):
            widget.delete("1.0", "end")
            widget.insert("1.0", value)
            return True

        if isinstance(widget, ttk.Combobox) or isinstance(widget, RoundedCombobox):
            widget.set(value)
            return True

        try:
            widget.delete(0, "end")
            widget.insert(0, value)
            return True
        except Exception:
            return False

    def _clean_client_name_text(self, value):
        return re.sub(r"\s*,+\s*$", "", str(value or "").strip())

    def _remove_trailing_client_name_comma(self, value):
        return re.sub(r"\s*,+\s*$", "", str(value or ""))

    def _clean_on_change(self, variable, cleaner):
        """
        Clean a field's text whenever it changes. The cleaning waits until Tk
        is idle: a value changed inside the change handler is stored, but the
        field would go on showing the old text.
        """
        def clean():
            value = variable.get()
            cleaned = cleaner(value)
            if cleaned != value:
                variable.set(cleaned)

        variable.trace_add("write", lambda *_args: self._safe_after_idle(clean))

    def _safe_after_idle(self, callback):
        try:
            self.root.after_idle(callback)
        except tk.TclError:
            pass

    def _join_request_name_lines(self, value):
        """Join a request name pasted over several lines into one line."""
        return re.sub(r"[ \t]*[\r\n]+\s*", " ", str(value or ""))

    def _read_clipboard_text(self):
        try:
            return str(self.root.clipboard_get()).strip()
        except tk.TclError:
            return ""

    def _import_status_text(self, detected_type, automatic=False):
        action = "Rozpoznána" if automatic else "Importována"
        if detected_type == "client":
            subject = f"{action} data klienta {self.automation.client['client_id']}"
        else:
            subject = f"{action} adresa: {letter.address_line(self.automation.address)}"
        missing = [label for label, value in (("data klienta", self.automation.client), ("adresu", self.automation.address))
                   if not value]
        if missing:
            return f"{subject}. Čekám ještě na {missing[0]}."
        return f"{subject}. Oba exporty jsou připravené."

    def _can_auto_import(self):
        if not self._is_window_alive():
            return False
        try:
            return str(self.start_button.cget("state")) != "disabled"
        except Exception:
            return False

    def _poll_inputs(self):
        self.clipboard_poll_after_id = None
        try:
            if not self._is_window_alive():
                return
            if not self._can_auto_import():
                return

            self._poll_inbox_for_request()
            clip_text = self._read_clipboard_text()
            if clip_text == self.last_clipboard_snapshot:
                return

            self.last_clipboard_snapshot = clip_text
            if not clip_text:
                return

            try:
                detected_type = self.automation.import_text(clip_text)
            except Exception:
                return

            self.last_consumed_clipboard = clip_text
            self._refresh_import_buttons()
            self.status_var.set(
                self._import_status_text(detected_type, automatic=True)
            )
        finally:
            self._schedule_clipboard_poll()

    def _poll_inbox_for_request(self):
        if getattr(self, "request_pdf_imported", False) or getattr(self, "request_pdf_reading", False):
            return
        try:
            pdf_paths = self.automation.new_pdfs()
        except OSError:
            return
        if not pdf_paths:
            return

        self.request_pdf_reading = True
        threading.Thread(
            target=self._read_request_pdfs,
            args=(pdf_paths, getattr(self, "client_generation", 0)),
            daemon=True,
        ).start()

    def _read_request_pdfs(self, pdf_paths, generation):
        result = None
        try:
            for pdf_path in pdf_paths:
                fields = self.automation.read_request(pdf_path)
                if fields:
                    result = (Path(pdf_path), fields)
                    break
        finally:
            self._safe_after(0, self._on_request_pdf_read, result, generation)

    def _on_request_pdf_read(self, result, generation):
        self.request_pdf_reading = False
        # Ignore a PDF read for a client the user has already left with Nový klient.
        if result is None or generation != getattr(self, "client_generation", 0):
            return
        self._fill_from_request_pdf(*result)

    def _fill_from_request_pdf(self, pdf_path, fields):
        office_lines = fields.get("police_office_lines") or []
        values = [
            ("jméno klienta", self.full_name_var, fields.get("full_name", "")),
            ("kód", self.code_var, fields.get("code", "")),
            ("název žádosti", self.request_name_var, fields.get("request_name", "")),
            ("policista", self.officer_name_var, fields.get("officer_name", "")),
        ]

        filled = []
        missing = []
        for label, variable, value in values:
            if not value:
                missing.append(label)
            elif not variable.get().strip():
                variable.set(value)
                filled.append(label)

        if not office_lines:
            missing.append("adresa útvaru")
        elif not self.police_text.get("1.0", "end").strip():
            self.police_text.delete("1.0", "end")
            self.police_text.insert("1.0", "\n".join(office_lines))
            filled.append("adresa útvaru")

        self.request_pdf_imported = True
        status = f"Načtena žádost {pdf_path.name}."
        if filled:
            status += f" Vyplněno: {', '.join(filled)}."
        if missing:
            status += f" Nenalezeno: {', '.join(missing)}."
        self.status_var.set(status + " Zkontrolujte údaje.")

    def _on_app_click(self, event):
        widget = getattr(event, "widget", None)
        if widget is None:
            return
        
        # Tk can occasionally pass widget path strings (e.g. transient dialogs).
        if isinstance(widget, str):
            try:
                widget = self.root.nametowidget(widget)
            except Exception:
                return
        
        if not hasattr(widget, "winfo_class"):
            return
        if self._is_inside_panel(widget):
            return
        # The option rows' dates and amount are typed by hand; clicking into them, or on
        # their labels, must not paste the clipboard into the client fields above.
        if self._is_inside(getattr(self, "option_rows", None), widget):
            return

        widget_class = widget.winfo_class()
        # Any other input that is not a click-to-paste field is also one to type into.
        if widget_class in {"Entry", "TEntry", "Text"} and not self._is_autopaste_target(widget):
            return
        if widget_class in {"TButton", "Button", "TCheckbutton", "Checkbutton", "TCombobox"}:
            return
        if getattr(widget, "_pcr_command_control", False) or isinstance(
            widget, (SegmentedSwitch, RoundedCheckbutton, RoundedCombobox)
        ):
            return

        if self._is_window_alive():
            try:
                self.root.after_idle(self._paste_clipboard_to_next_target)
            except tk.TclError:
                pass

    def _paste_clipboard_to_next_target(self):
        targets = self._get_autopaste_targets()
        if not targets:
            return

        self.auto_paste_index = max(0, min(self.auto_paste_index, len(targets) - 1))
        target_index = self._find_next_empty_target_index(targets, self.auto_paste_index)
        if target_index is None:
            self.status_var.set("Všechna dostupná pole už jsou vyplněná.")
            return

        clip_text = self._read_clipboard_text()
        if not clip_text:
            return

        if clip_text == self.last_consumed_clipboard:
            return

        target = targets[target_index]
        if not self._set_widget_value(target, clip_text):
            return

        pasted_position = target_index + 1
        self.last_consumed_clipboard = clip_text

        self.auto_paste_index = target_index + 1
        next_idx = self._find_next_empty_target_index(targets, self.auto_paste_index)

        if next_idx is not None:
            self.auto_paste_index = next_idx
            try:
                targets[next_idx].focus_set()
            except Exception:
                pass

        self.status_var.set(f"Vložena hodnota {pasted_position}/{len(targets)}.")




    def _refresh_import_buttons(self):
        """Show which exports are already loaded for the current client."""
        client_loaded = bool(self.automation.client)
        address_loaded = bool(self.automation.address)
        self.import_client_button.configure(
            text=self.IMPORT_CLIENT_LOADED_LABEL if client_loaded else self.IMPORT_CLIENT_LABEL,
            role="success_soft" if client_loaded else "info",
        )
        self.import_address_button.configure(
            text=self.IMPORT_ADDRESS_LOADED_LABEL if address_loaded else self.IMPORT_ADDRESS_LABEL,
            role="success_soft" if address_loaded else "info",
        )

    def _import_clipboard_payload(self, payload_type):
        if not self._is_window_alive():
            return

        clip_text = self._read_clipboard_text()
        if not clip_text:
            if self._is_window_alive():
                self._reject("Schránka je prázdná.")
            return

        try:
            detected_type = self.automation.import_text(clip_text)
        except Exception as exc:
            if self._is_window_alive():
                self._show_error("PCR", f"Nepodařilo se importovat data ze schránky:\n{exc}")
            return

        self.last_clipboard_snapshot = clip_text
        self.last_consumed_clipboard = clip_text
        self._refresh_import_buttons()
        self.status_var.set(self._import_status_text(detected_type, automatic=False))

    def _on_import_client_data(self):
        self._import_clipboard_payload("client")

    def _on_import_address_data(self):
        self._import_clipboard_payload("address")

    def _on_copy_table_row(self):
        name = formatting.full_name(self.full_name_var.get())
        code = self.code_var.get().strip()
        if not name:
            self._reject("Nelze kopírovat: jméno klienta je prázdné.", self.full_name_entry)
            return
        if not code:
            self._reject("Nelze kopírovat: číslo jednací je prázdné.", self.code_entry)
            return
        self.root.clipboard_clear()
        self.root.clipboard_append("\t".join((code, name, self.request_name_var.get().strip())))
        self.root.update()
        self._set_status("Řádek pro tabulku zkopírován (číslo jednací, jméno, žádost).", copied=True)

    def _on_copy_confirmation(self):
        request_name = self.request_name_var.get().strip()
        if not request_name:
            self._reject("Nelze kopírovat poznámku: název žádosti je prázdný.", self.request_name_entry)
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(f"Odpověď připravena: {request_name} ({self.code_var.get().strip() or 'bez č. j.'})")
        self.root.update()
        self._set_status("Poznámka zkopírována do schránky.", copied=True)

    def _toggle_collection_fields(self):
        enabled = self.collection_enabled_var.get()
        self.collection_agency_switch.set_enabled(enabled)
        self.collection_date_entry.configure(state="normal" if enabled else "disabled")
        if not enabled:
            self.collection_date_var.set("")
        self.last_consumed_clipboard = None

    def _toggle_insolvency_fields(self):
        enabled = self.insolvency_enabled_var.get()
        self.insolvency_date_entry.configure(state="normal" if enabled else "disabled")
        if not enabled:
            self.insolvency_date_var.set("")
        self.last_consumed_clipboard = None

    def _toggle_draw_fields(self):
        enabled = self.no_payments_var.get()
        state = "normal" if enabled else "disabled"
        self.draw_date_entry.configure(state=state)
        self.draw_amount_entry.configure(state=state)
        if not enabled:
            self.draw_date_var.set("")
            self.draw_amount_var.set("")
        self.last_consumed_clipboard = None

    def _focus_next(self, event):
        event.widget.tk_focusNext().focus_set()
        return "break"

    def _focus_prev(self, event):
        event.widget.tk_focusPrev().focus_set()
        return "break"

    def _on_start(self):
        self._close_new_client_confirm()
        options = self._build_user_input()
        if not options:
            return
        if not self.automation.client:
            self._reject("Před vytvořením formuláře načtěte export klienta.", self.import_client_button)
            return
        if not self.automation.address:
            self._reject("Před vytvořením formuláře načtěte export adresy.", self.import_address_button)
            return

        imported_name = self.automation.client.get("name", "")
        if formatting.folder_name(imported_name) != formatting.folder_name(options["full_name"]):
            self._reject(f"Načtená data patří jinému klientovi ({imported_name}).", self.full_name_entry)
            return
        missing = letter.missing_fields(self.automation.client, self.automation.address, options["client_type"])
        if missing and not self._confirm_missing_fields(missing):
            self.status_var.set("Vytvoření formuláře zrušeno.")
            return
        new_folder = self._resolve_folder_conflict(options["full_name"])
        if new_folder is None:
            self.status_var.set("Vytvoření formuláře zrušeno.")
            return

        self._set_busy(True)
        self.status_var.set("Vytvářím formulář…")
        threading.Thread(target=self._run_automation, args=(options, new_folder), daemon=True).start()

    def _confirm_missing_fields(self, missing_fields):
        missing_text = "\n".join(f"- {label}" for label in missing_fields)
        choice = self._show_themed_dialog(
            "Chybějící údaje",
            (
                "V importovaných datech chybí:\n"
                f"{missing_text}\n\n"
                "Tato místa zůstanou ve formuláři prázdná. Přesto vytvořit formulář?"
            ),
            kind="warning",
            buttons=(
                ("Vytvořit", True, "primary"),
                ("Zrušit", None, "neutral"),
            ),
        )
        return bool(choice)

    def _resolve_folder_conflict(self, full_name):
        """True for a new folder, False for the existing one, None to stop."""
        folder = self.automation.folder_for(full_name)
        if not folder.exists():
            return False
        choice = self._ask_yes_no_cancel(
            "Složka už existuje",
            (
                f"Složka klienta už existuje:\n{folder.name}\n\n"
                "Ano: použít existující složku.\n"
                "Ne: vytvořit novou složku s číslem.\n"
                "Zrušit: zastavit akci."
            ),
        )
        return None if choice is None else not choice

    def _build_user_input(self):
        full_name = self._clean_client_name_text(self.full_name_var.get())
        if full_name != self.full_name_var.get().strip():
            self.full_name_var.set(full_name)
        code = self.code_var.get().strip()
        request_name = self.request_name_var.get().strip()
        officer_name = self.officer_name_var.get().strip()

        if not full_name:
            self._reject("Jméno klienta je povinné.", self.full_name_entry)
            return None
        if not code:
            self._reject("Číslo jednací je povinné.", self.code_entry)
            return None
        if not request_name:
            self._reject("Název žádosti je povinný.", self.request_name_entry)
            return None
        if not officer_name:
            self._reject(f"{self._officer_label()} je povinné.", self.officer_name_entry)
            return None

        office = self.police_text.get("1.0", "end").strip()

        sent_to_collection = self.collection_enabled_var.get()
        collection_date = formatting.czech_date(self.collection_date_var.get())
        if sent_to_collection and not collection_date:
            self._reject("Datum odeslání inkasní agentuře je povinné a musí být platné.", self.collection_date_entry)
            return None

        sent_to_insolvency = self.insolvency_enabled_var.get()
        insolvency_date = ""
        if sent_to_insolvency:
            insolvency_date = formatting.czech_date(self.insolvency_date_var.get().strip())
            if not insolvency_date:
                self._reject("Datum insolvence je povinné a musí být platné.", self.insolvency_date_entry)
                return None

        no_payments = self.no_payments_var.get()
        draw_date = ""
        draw_amount = ""
        if no_payments:
            draw_date = formatting.czech_date(self.draw_date_var.get().strip())
            draw_amount = formatting.czech_amount(
                self.draw_amount_var.get().strip()
            )
            if not draw_date:
                self._reject("Datum čerpání je povinné a musí být platné.", self.draw_date_entry)
                return None
            if not draw_amount:
                self._reject("Částka čerpání je povinná a musí být platná.", self.draw_amount_entry)
                return None

        return {
            "full_name": full_name,
            "code": code,
            "request_name": request_name,
            "officer_name": officer_name,
            "authority_type": self.authority_type_var.get(),
            "client_type": self.client_type_var.get(),
            "office": office,
            "sent_to_collection": sent_to_collection,
            "collection_agency": self.collection_agency_var.get(),
            "collection_date": collection_date,
            "sent_to_insolvency": sent_to_insolvency,
            "insolvency_date": insolvency_date,
            "no_payments": no_payments,
            "draw_date": draw_date,
            "draw_amount": draw_amount,
            "include_damages_section": self.include_damages_section_var.get(),
            "include_contact_section": self.include_contact_section_var.get(),
            "include_confidentiality_section": self.include_confidentiality_section_var.get(),
        }

    def _set_busy(self, busy):
        """Disable every action button while a background job runs, and enable them again after."""
        state = "disabled" if busy else "normal"
        for button in (
            self.import_client_button,
            self.import_address_button,
            self.start_button,
            self.process_button,
            self.sheet_copy_button,
            self.confirmation_copy_button,
            self.new_client_button,
        ):
            button.configure(state=state)

    def _run_automation(self, options, new_folder):
        try:
            self.automation.create_letter(options, new_folder)
            self.last_client_folder = self.automation.client_folder
            self._safe_after(0, self._on_success)
        except Exception as exc:
            self._safe_after(0, self._on_error, str(exc))

    def _on_success(self):
        if not self._is_window_alive():
            return
        self._set_busy(False)
        self.auto_paste_index = 0
        self.last_consumed_clipboard = None
        self.status_var.set("Formulář vytvořen.")

    def _on_error(self, error_text):
        if not self._is_window_alive():
            return
        self._set_busy(False)
        self._set_status("Selhalo", error=True)
        self._show_error("PCR", f"Automatizace selhala:\n{error_text}")

    def _on_process_documents(self):
        self._close_new_client_confirm()
        folder_path = None
        if self.last_client_folder and Path(self.last_client_folder).exists():
            folder_path = Path(self.last_client_folder)
        else:
            selected = filedialog.askdirectory(title="Vyberte složku klienta ke zpracování")
            if not selected:
                return
            folder_path = Path(selected)

        self._set_busy(True)
        self.status_var.set(f"Zpracovávám dokumenty ve složce {folder_path}…")

        thread = threading.Thread(
            target=self._run_process_documents,
            args=(folder_path,),
            daemon=True,
        )
        thread.start()

    def _run_process_documents(self, client_folder):
        try:
            copied = self.automation.collect_attachments(Path(client_folder))
            warnings = [] if copied else ["Ve vstupní složce není žádná nová příloha."]
            self._safe_after(0, self._on_process_success, str(client_folder), copied, warnings)
        except Exception as exc:
            self._safe_after(0, self._on_error, str(exc))

    def _count_label(self, count, singular, few, many):
        if count == 1:
            noun = singular
        elif 2 <= count <= 4:
            noun = few
        else:
            noun = many
        return f"{count} {noun}"

    def _build_process_summary_lines(self, copied):
        return [f"Přílohy: {self._count_label(len(copied or []), 'soubor', 'soubory', 'souborů')}", *(copied or [])]

    def _on_process_success(self, folder_text, summary=None, warnings=None):
        if not self._is_window_alive():
            return
        self._set_busy(False)
        warnings = warnings or []
        summary_text = "\n".join(f"- {line}" for line in self._build_process_summary_lines(summary))
        if warnings:
            warning_text = "\n".join(f"- {warning}" for warning in warnings)
            self.status_var.set("Zpracování dokončeno s upozorněním.")
            self._show_info(
                "PCR",
                (
                    "Zpracování dokončeno s upozorněním:\n"
                    f"{summary_text}\n\n"
                    f"Upozornění:\n{warning_text}\n\n"
                    f"Složka: {folder_text}"
                ),
                kind="warning",
            )
            return

        self.status_var.set("Zpracování dokumentů dokončeno.")
        self._show_info(
            "PCR",
            f"Zpracování dokumentů dokončeno:\n{summary_text}\n\nSložka: {folder_text}",
            kind="success",
        )

    NEW_CLIENT_CONFIRM_MS = 6000

    def _ask_new_client(self):
        """Swap Nový klient for Ano / Zrušit; left alone, it swaps back after a few seconds."""
        if self.new_client_confirm.winfo_manager():
            return
        self.new_client_confirm.configure(height=self.new_client_button.winfo_height())
        self.new_client_button.grid_remove()
        self.new_client_confirm.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(0, 5))
        self._set_status("Vymazat formulář pro nového klienta?")
        self.new_client_confirm_after_id = self.root.after(self.NEW_CLIENT_CONFIRM_MS, self._cancel_new_client)

    def _close_new_client_confirm(self):
        confirm = getattr(self, "new_client_confirm", None)
        if confirm is None:
            return False
        if self.new_client_confirm_after_id is not None:
            try:
                self.root.after_cancel(self.new_client_confirm_after_id)
            except tk.TclError:
                pass
            self.new_client_confirm_after_id = None
        if confirm.winfo_manager():
            confirm.grid_remove()
            self.new_client_button.grid()
            return True
        return False

    def _cancel_new_client(self):
        if self._close_new_client_confirm():
            self.status_var.set("Formulář ponechán.")

    def _confirm_new_client(self):
        self._close_new_client_confirm()
        self._on_new_client()

    def _on_new_client(self):
        if not self._is_window_alive():
            return

        self.full_name_var.set("")
        self.code_var.set("")
        self.request_name_var.set("")
        self.officer_name_var.set("")
        self.authority_type_var.set("pcr")
        self.client_type_var.set("client")

        self.police_text.delete("1.0", "end")

        self.collection_enabled_var.set(False)
        self.collection_agency_var.set("ALFA")
        self.collection_date_var.set("")
        self._toggle_collection_fields()

        self.insolvency_enabled_var.set(False)
        self.insolvency_date_var.set("")
        self._toggle_insolvency_fields()

        self.no_payments_var.set(False)
        self.draw_date_var.set("")
        self.draw_amount_var.set("")
        self._toggle_draw_fields()

        self.include_damages_section_var.set(False)
        self.include_contact_section_var.set(False)
        self.include_confidentiality_section_var.set(False)

        self.automation.clear_imports()
        self._refresh_import_buttons()
        self.automation.skip_current_pdfs()
        self.client_generation = getattr(self, "client_generation", 0) + 1
        self.request_pdf_imported = False
        self.last_client_folder = None
        self.auto_paste_index = 0
        self.last_consumed_clipboard = None
        self.last_clipboard_snapshot = None
        self._clear_clipboard()

        try:
            self.full_name_entry.focus_set()
        except tk.TclError:
            return
        self.status_var.set("Připraveno pro nového klienta.")


def create_root():
    """
    Open the Tk window without the IBus input method. Tk registers every
    widget with IBus, which slows startup. Xlib's own input method still
    handles dead keys (ď, ť, ň). The variable is read only while Tk connects,
    so it is restored for the programs the app opens (LibreOffice, file manager).
    """
    previous = os.environ.get("XMODIFIERS")
    os.environ["XMODIFIERS"] = "@im=none"
    try:
        return tk.Tk()
    finally:
        if previous is None:
            del os.environ["XMODIFIERS"]
        else:
            os.environ["XMODIFIERS"] = previous


def main(inbox, output):
    root = create_root()
    PCRGuiApp(root, inbox, output)
    root.mainloop()
