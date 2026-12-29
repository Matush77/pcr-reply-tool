#!/usr/bin/env python3
"""Native Tkinter widgets for the window."""

import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk


COLORS = {
    "bg": "#ffffff",
    "text": "#143a59",
    "label": "#183f63",
    "border": "#9fc2df",
    "focus": "#1680d8",
    "disabled_bg": "#f2f7fc",
    "disabled_text": "#71869b",
    "button": "#e4eef8",
    "button_hover": "#d5e7f6",
    "button_pressed": "#c4daef",
    "primary": "#2383d9",
    "primary_hover": "#176fbd",
    "primary_pressed": "#115b9f",
    "soft": "#c4e2fb",
    "soft_hover": "#b1d8f8",
    "soft_pressed": "#9bcbf3",
    "success": "#158a5b",
    "success_hover": "#10734b",
    "success_pressed": "#0b5f3d",
    "danger": "#c94444",
    "danger_hover": "#ad3333",
    "danger_pressed": "#8f2929",
    "info_soft": "#c6ebf9",
    "info_soft_hover": "#b2e2f5",
    "info_soft_pressed": "#9bd6ef",
    "violet_soft": "#e0d8fb",
    "violet_soft_hover": "#d1c6f7",
    "violet_soft_pressed": "#c0b2f0",
    "warning_soft": "#fff0d6",
    "warning_soft_hover": "#ffe5b8",
    "warning_soft_pressed": "#f4cf91",
    "success_soft": "#cbeedb",
    "success_soft_hover": "#b6e4cb",
    "success_soft_pressed": "#9fd8ba",
    "danger_soft": "#f7e6e6",
    "danger_soft_hover": "#efd3d3",
    "danger_soft_pressed": "#e3bcbc",
}


# Fonts that ship with common Linux desktops; the first installed one is used.
UI_FONT_CANDIDATES = ("Noto Sans", "Ubuntu", "Cantarell", "DejaVu Sans", "Liberation Sans")
_ui_font_family = None


def ui_font_family():
    """Return the first installed UI font family, falling back to the fontconfig default."""
    global _ui_font_family
    if _ui_font_family is None:
        try:
            installed = set(tkfont.families())
        except (RuntimeError, tk.TclError):
            return "Sans"
        _ui_font_family = next((family for family in UI_FONT_CANDIDATES if family in installed), "Sans")
    return _ui_font_family


def ui_font(size, weight="normal"):
    """Font tuple for app widgets."""
    return (ui_font_family(), size, weight)


def _safe_focus_get(widget):
    try:
        return widget.focus_get()
    except (KeyError, tk.TclError):
        return None


class RoundedEntry(tk.Frame):
    """Thin native Entry wrapper with a light themed border."""

    def __init__(self, parent, variable, state="normal", font=None, width=None):
        super().__init__(
            parent,
            bg=COLORS["bg"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["focus"],
            bd=0,
            height=36,
        )
        self.pack_propagate(False)
        self.invalid = False
        self.entry = tk.Entry(
            self,
            textvariable=variable,
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=font or ui_font(10),
            fg=COLORS["text"],
            bg=COLORS["bg"],
            insertbackground=COLORS["focus"],
            insertwidth=2,
            disabledbackground=COLORS["disabled_bg"],
            disabledforeground=COLORS["disabled_text"],
            state=state,
        )
        if width is not None:
            self.entry.configure(width=width)
        self.entry.pack(fill="both", expand=True, padx=9, pady=4)
        self.entry.bind("<FocusIn>", lambda _event: self._set_focused(True), add="+")
        self.entry.bind("<FocusOut>", lambda _event: self._set_focused(False), add="+")
        variable.trace_add("write", lambda *_args: self.set_invalid(False))
        self._sync_state_colors()

    def set_invalid(self, invalid):
        """Outline the field red until its text changes."""
        self.invalid = invalid
        self._redraw()

    def _set_focused(self, focused):
        if self.invalid:
            color = COLORS["danger"]
        else:
            color = COLORS["focus"] if focused else COLORS["border"]
        super().configure(highlightbackground=color, highlightcolor=color)

    def _sync_state_colors(self):
        state = str(self.entry.cget("state"))
        super().configure(bg=COLORS["disabled_bg"] if state == "disabled" else COLORS["bg"])

    def _redraw(self, _event=None):
        self._set_focused(self.entry == _safe_focus_get(self))
        self._sync_state_colors()

    def bind(self, sequence=None, func=None, add=None):
        super().bind(sequence, func, add)
        return self.entry.bind(sequence, func, add)

    def configure(self, cnf=None, **kwargs):
        if not hasattr(self, "entry"):
            return super().configure(cnf or {}, **kwargs)

        entry_keys = set(self.entry.keys())
        entry_kwargs = {key: kwargs.pop(key) for key in list(kwargs) if key in entry_keys}
        if cnf:
            if isinstance(cnf, dict):
                cnf = dict(cnf)
                for key in list(cnf):
                    if key in entry_keys:
                        entry_kwargs[key] = cnf.pop(key)
                kwargs.update(cnf)
            elif cnf in entry_keys:
                return self.entry.configure(cnf)
            else:
                return super().configure(cnf)

        result = super().configure(**kwargs) if kwargs else None
        if entry_kwargs:
            self.entry.configure(**entry_kwargs)
            self._sync_state_colors()
        return result

    config = configure

    def cget(self, key):
        if hasattr(self, "entry") and key in self.entry.keys():
            return self.entry.cget(key)
        return super().cget(key)

    def get(self):
        return self.entry.get()

    def delete(self, first, last=None):
        return self.entry.delete(first, last)

    def insert(self, index, string):
        return self.entry.insert(index, string)

    def selection_range(self, start, end):
        return self.entry.selection_range(start, end)

    def select_range(self, start, end):
        return self.entry.select_range(start, end)

    def icursor(self, index):
        return self.entry.icursor(index)

    def focus_set(self):
        return self.entry.focus_set()


class RoundedText(tk.Frame):
    """Native Text wrapper with a lightweight border."""

    def __init__(self, parent, height=5, font=None):
        super().__init__(
            parent,
            bg=COLORS["bg"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["focus"],
            bd=0,
            height=116,
        )
        self.pack_propagate(False)
        self.grid_propagate(False)
        self.text = tk.Text(
            self,
            height=height,
            wrap="word",
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=font or ui_font(10),
            fg=COLORS["text"],
            bg=COLORS["bg"],
            insertbackground=COLORS["focus"],
            insertwidth=3,
            undo=True,
        )
        self.text.pack(fill="both", expand=True, padx=9, pady=7)
        self.text.bind("<FocusIn>", lambda _event: self._set_focused(True), add="+")
        self.text.bind("<FocusOut>", lambda _event: self._set_focused(False), add="+")

    def _set_focused(self, focused):
        super().configure(highlightbackground=COLORS["focus"] if focused else COLORS["border"])

    def _redraw(self, _event=None):
        self._set_focused(self.text == _safe_focus_get(self))

    def bind(self, sequence=None, func=None, add=None):
        super().bind(sequence, func, add)
        return self.text.bind(sequence, func, add)

    def cget(self, key):
        if key == "state":
            return self.text.cget(key)
        return super().cget(key)

    def get(self, index1, index2=None):
        return self.text.get(index1, index2)

    def delete(self, index1, index2=None):
        return self.text.delete(index1, index2)

    def insert(self, index, chars):
        return self.text.insert(index, chars)

    def tag_add(self, tag_name, index1, index2=None):
        return self.text.tag_add(tag_name, index1, index2)

    def mark_set(self, mark_name, index):
        return self.text.mark_set(mark_name, index)

    def see(self, index):
        return self.text.see(index)

    def focus_set(self):
        return self.text.focus_set()


class SegmentedSwitch(tk.Frame):
    """Fast native segmented switch (two or more options) backed by a StringVar."""

    def __init__(self, parent, variable, options, width=196, height=34):
        super().__init__(
            parent,
            bg=COLORS["border"],
            highlightthickness=1,
            highlightbackground="#b8d4ea",
            bd=0,
            width=width,
            height=height,
        )
        self.pack_propagate(False)
        self.variable = variable
        self.options = options
        self.enabled = True
        self.buttons = []
        self.font = ui_font(10, "bold")
        for index, (value, label) in enumerate(options):
            button = tk.Radiobutton(
                self,
                text=label,
                value=value,
                variable=self.variable,
                indicatoron=False,
                relief="flat",
                bd=0,
                highlightthickness=0,
                font=self.font,
                command=self._sync_colors,
                cursor="hand2",
                padx=10,
                pady=5,
            )
            button._pcr_command_control = True
            button.pack(side="left", fill="both", expand=True, padx=(0 if index == 0 else 1, 0))
            self.buttons.append(button)
        self._trace_id = self.variable.trace_add("write", lambda *_args: self._sync_colors())
        self._sync_colors()

    def set_enabled(self, enabled):
        """Disabled, the switch is pale grey like a disabled field and ignores clicks."""
        self.enabled = enabled
        for button in self.buttons:
            button.configure(state="normal" if enabled else "disabled", cursor="hand2" if enabled else "")
        self._sync_colors()

    def _sync_colors(self):
        selected = self.variable.get()
        for button, (value, _label) in zip(self.buttons, self.options):
            if not self.enabled:
                button.configure(
                    bg=COLORS["disabled_bg"],
                    disabledforeground=COLORS["disabled_text"],
                    selectcolor=COLORS["disabled_bg"],
                )
                continue
            is_selected = selected == value
            bg = COLORS["primary"] if is_selected else "#e9f4fe"
            fg = "#ffffff" if is_selected else "#12466f"
            button.configure(
                bg=bg,
                fg=fg,
                activebackground=COLORS["primary_hover"] if is_selected else "#d8ecfb",
                activeforeground="#ffffff" if is_selected else "#123d62",
                selectcolor=bg,
            )


class RoundedCheckbutton(tk.Checkbutton):
    """Checkbutton with a drawn tick box sized to the label font, so it stays readable on scaled displays."""

    BOX_BORDER = "#7fa9cc"

    def __init__(self, parent, text, variable, command=None):
        self.variable = variable
        self.user_command = command
        font = ui_font(11)
        unchecked, checked = self._indicators(parent, font)
        super().__init__(
            parent,
            text=text,
            variable=variable,
            command=self._on_native_toggle,
            image=unchecked,
            selectimage=checked,
            compound="left",
            indicatoron=False,
            bg=COLORS["bg"],
            fg=COLORS["label"],
            activebackground=COLORS["bg"],
            activeforeground=COLORS["label"],
            selectcolor=COLORS["bg"],
            font=font,
            relief="flat",
            offrelief="flat",
            overrelief="flat",
            bd=0,
            highlightthickness=0,
            padx=0,
            pady=3,
            cursor="hand2",
            anchor="w",
        )

    @classmethod
    def _indicators(cls, parent, font):
        box = max(12, round(tkfont.Font(root=parent, font=font).metrics("linespace") * 0.72))
        # Images belong to one Tk interpreter, so cache them on its root window.
        cache = parent._root().__dict__.setdefault("_pcr_checkbox_images", {})
        if box not in cache:
            cache[box] = (
                cls._draw_box(parent, box, checked=False),
                cls._draw_box(parent, box, checked=True),
            )
        return cache[box]

    @classmethod
    def _draw_box(cls, parent, box, checked):
        gap = max(6, box // 2)
        image = tk.PhotoImage(master=parent, width=box + gap, height=box)
        border = max(1, box // 12)
        outline = COLORS["primary"] if checked else cls.BOX_BORDER
        fill = COLORS["primary"] if checked else "#ffffff"
        image.put(outline, to=(0, 0, box, box))
        image.put(fill, to=(border, border, box - border, box - border))
        if checked:
            stroke = max(2, box // 7)
            points = [(0.22, 0.52), (0.42, 0.72), (0.78, 0.30)]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                steps = box * 2
                for step in range(steps + 1):
                    t = step / steps
                    x = round((x0 + (x1 - x0) * t) * box)
                    y = round((y0 + (y1 - y0) * t) * box)
                    image.put("#ffffff", to=(x - stroke // 2, y - stroke // 2, x + stroke - stroke // 2, y + stroke - stroke // 2))
        return image

    def _on_native_toggle(self):
        if self.user_command:
            self.user_command()

    def _toggle(self, _event=None):
        self.variable.set(not bool(self.variable.get()))
        if self.user_command:
            self.user_command()


class RoundedCombobox(ttk.Combobox):
    """Native ttk Combobox with the methods the window uses."""

    def __init__(self, parent, textvariable, values, state="disabled", width=8):
        super().__init__(
            parent,
            textvariable=textvariable,
            values=list(values),
            state=state,
            width=width,
            font=ui_font(10),
            style="Rounded.TCombobox",
        )
        self._pcr_command_control = True

    def selection_range(self, start, end):
        return None

    def select_range(self, start, end):
        return None

    def icursor(self, index):
        return None

    def _close_menu_on_window_change(self, event):
        return None


class RoundedButton(tk.Button):
    """Fast native button with app palette roles."""

    PALETTES = {
        "default": {
            "bg": COLORS["button"],
            "hover": COLORS["button_hover"],
            "pressed": COLORS["button_pressed"],
            "fg": COLORS["text"],
            "disabled_bg": "#edf4fb",
            "disabled_fg": COLORS["disabled_text"],
        },
        "neutral": {
            "bg": "#e2e7ee",
            "hover": "#d5dce5",
            "pressed": "#c7d0dc",
            "fg": COLORS["text"],
            "disabled_bg": "#f3f5f7",
            "disabled_fg": COLORS["disabled_text"],
        },
        "neutral_strong": {
            "bg": "#d3dae4",
            "hover": "#c6cfdb",
            "pressed": "#b8c3d1",
            "fg": COLORS["text"],
            "disabled_bg": "#f3f5f7",
            "disabled_fg": COLORS["disabled_text"],
        },
        "primary": {
            "bg": COLORS["primary"],
            "hover": COLORS["primary_hover"],
            "pressed": COLORS["primary_pressed"],
            "fg": "#ffffff",
            "disabled_bg": "#a8d1ee",
            "disabled_fg": "#eef8ff",
        },
        "soft": {
            "bg": COLORS["soft"],
            "hover": COLORS["soft_hover"],
            "pressed": COLORS["soft_pressed"],
            "fg": "#0d4772",
            "disabled_bg": "#edf4fb",
            "disabled_fg": COLORS["disabled_text"],
        },
        "success": {
            "bg": COLORS["success"],
            "hover": COLORS["success_hover"],
            "pressed": COLORS["success_pressed"],
            "fg": "#ffffff",
            "disabled_bg": "#a8d5c1",
            "disabled_fg": "#eef8f3",
        },
        "danger": {
            "bg": COLORS["danger"],
            "hover": COLORS["danger_hover"],
            "pressed": COLORS["danger_pressed"],
            "fg": "#ffffff",
            "disabled_bg": "#e6b5b5",
            "disabled_fg": "#fff1f1",
        },
        "info": {
            "bg": COLORS["info_soft"],
            "hover": COLORS["info_soft_hover"],
            "pressed": COLORS["info_soft_pressed"],
            "fg": "#164b70",
            "disabled_bg": "#edf4fb",
            "disabled_fg": COLORS["disabled_text"],
        },
        "violet": {
            "bg": COLORS["violet_soft"],
            "hover": COLORS["violet_soft_hover"],
            "pressed": COLORS["violet_soft_pressed"],
            "fg": "#43358a",
            "disabled_bg": "#f1eff8",
            "disabled_fg": COLORS["disabled_text"],
        },
        "warning": {
            "bg": COLORS["warning_soft"],
            "hover": COLORS["warning_soft_hover"],
            "pressed": COLORS["warning_soft_pressed"],
            "fg": "#764909",
            "disabled_bg": "#f8f1e6",
            "disabled_fg": COLORS["disabled_text"],
        },
        "success_soft": {
            "bg": COLORS["success_soft"],
            "hover": COLORS["success_soft_hover"],
            "pressed": COLORS["success_soft_pressed"],
            "fg": "#155d40",
            "disabled_bg": "#edf4fb",
            "disabled_fg": COLORS["disabled_text"],
        },
        "danger_soft": {
            "bg": COLORS["danger_soft"],
            "hover": COLORS["danger_soft_hover"],
            "pressed": COLORS["danger_soft_pressed"],
            "fg": "#8a3030",
            "disabled_bg": "#f4eeee",
            "disabled_fg": COLORS["disabled_text"],
        },
    }

    def __init__(self, parent, text, command=None, role="default"):
        self.role = role
        self._normal_command = command
        self._is_pressed = False
        palette = self._palette()
        super().__init__(
            parent,
            text=text,
            command=command,
            font=self._font(),
            bg=palette["bg"],
            fg=palette["fg"],
            activebackground=palette["pressed"],
            activeforeground=palette["fg"],
            disabledforeground=palette["disabled_fg"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=14,
            pady=8,
            cursor="hand2",
            takefocus=0,
        )
        self._pcr_command_control = True
        self.bind("<Enter>", self._on_enter, add="+")
        self.bind("<Leave>", self._on_leave, add="+")
        self.bind("<ButtonPress-1>", self._on_press, add="+")
        self.bind("<ButtonRelease-1>", self._on_release, add="+")

    def _palette(self):
        return self.PALETTES.get(self.role, self.PALETTES["default"])

    def _font(self):
        # Colour gives a button its role; bold is kept for field labels.
        return ui_font(10)

    def _role_options(self):
        palette = self._palette()
        return {
            "font": self._font(),
            "fg": palette["fg"],
            "activebackground": palette["pressed"],
            "activeforeground": palette["fg"],
            "disabledforeground": palette["disabled_fg"],
        }

    def _apply_bg(self, color):
        if str(self.cget("state")) == "disabled":
            self.configure(bg=self._palette()["disabled_bg"], cursor="")
            return
        self.configure(bg=color, cursor="hand2")

    def _on_enter(self, _event):
        self._apply_bg(self._palette()["hover"])

    def _on_leave(self, _event):
        self._is_pressed = False
        self._apply_bg(self._palette()["bg"])

    def _on_press(self, _event):
        if str(self.cget("state")) == "disabled":
            return
        self._is_pressed = True
        self._apply_bg(self._palette()["pressed"])

    def _on_release(self, _event):
        if str(self.cget("state")) == "disabled":
            return
        self._is_pressed = False
        self._apply_bg(self._palette()["hover"])

    def configure(self, cnf=None, **kwargs):
        if cnf and not isinstance(cnf, dict):
            return super().configure(cnf)
        if cnf:
            kwargs.update(cnf)
        role_changed = "role" in kwargs
        if role_changed:
            self.role = kwargs.pop("role")
            kwargs = {**self._role_options(), **kwargs}
        result = super().configure(**kwargs)
        if "state" in kwargs or role_changed:
            palette = self._palette()
            if str(super().cget("state")) == "disabled":
                super().configure(bg=palette["disabled_bg"], cursor="")
            else:
                super().configure(bg=palette["bg"], cursor="hand2")
        return result

    config = configure


class StatusBar(tk.Frame):
    """
    The window's footer with the latest event: full width under a thin line,
    its text on the content's left edge and prefixed with the time. A copy
    fills it green with a ✓ and an error red with a !, so it is noticed from
    the corner of the eye: strong for a moment, lighter a while longer, then
    back to white.
    """

    FLASH_MS = (1200, 2500)
    TEXT_COLOR = "#305e88"
    TONES = {
        "copied": ("✓", COLORS["success"], COLORS["success_soft_pressed"], COLORS["success_soft"]),
        "error": ("!", COLORS["danger"], COLORS["danger_soft"], COLORS["danger_soft"]),
    }

    def __init__(self, parent, variable, inset=20):
        super().__init__(parent, bg=COLORS["bg"])
        self.variable = variable
        self.line_var = tk.StringVar()
        self.after_ids = []
        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")
        self.band = tk.Frame(self, bg=COLORS["bg"], padx=inset)
        self.band.pack(fill="x")
        self.icon = tk.Label(self.band, text="", font=ui_font(10, "bold"), bg=COLORS["bg"], padx=0)
        self.icon.pack(side="right", padx=(10, 0))
        self.label = tk.Label(
            self.band, textvariable=self.line_var, font=ui_font(10), fg=self.TEXT_COLOR, bg=COLORS["bg"],
            anchor="w", justify="left", padx=0, pady=9,
        )
        self.label.pack(side="left", fill="x", expand=True)
        self.label.bind(
            "<Configure>", lambda event: self.label.configure(wraplength=max(event.width, 1)), add="+"
        )
        variable.trace_add("write", lambda *_args: self._show_line())
        self._show_line()

    def _show_line(self):
        message = " ".join(str(self.variable.get()).split())
        self.line_var.set(f"{time.strftime('%H:%M')} · {message}" if message else "")

    def flash(self, tone):
        """Colour the bar for the message just shown; a newer flash replaces an older one."""
        for after_id in self.after_ids:
            self.after_cancel(after_id)
        mark, mark_color, strong_color, light_color = self.TONES[tone]
        self.icon.configure(text=mark, fg=mark_color)
        self.label.configure(fg=COLORS["text"])
        self._paint(strong_color)
        strong, light = self.FLASH_MS
        self.after_ids = [
            self.after(strong, lambda: self._paint(light_color)),
            self.after(strong + light, self.settle),
        ]

    def settle(self):
        self.after_ids = []
        self.icon.configure(text="")
        self.label.configure(fg=self.TEXT_COLOR)
        self._paint(COLORS["bg"])

    def _paint(self, color):
        for widget in (self.band, self.icon, self.label):
            widget.configure(bg=color)
