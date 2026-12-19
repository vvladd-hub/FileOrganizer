"""Графический интерфейс File Organizer 1.1."""

from datetime import datetime
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

import customtkinter as ctk

from src.organizer import Organizer, OrganizerError, Outcome, Plan


# Пары цветов: светлая и тёмная темы CustomTkinter.
BACKGROUND = ("#F1F5F9", "#101827")
SIDEBAR = ("#FFFFFF", "#141E2E")
PANEL = ("#FFFFFF", "#1C293B")
INPUT = ("#F8FAFC", "#141E2E")
TEXT = ("#0F172A", "#F1F5F9")
MUTED = ("#52647B", "#94A3B8")
BORDER = ("#D8E2ED", "#334155")
ACCENT = "#2563EB"
HOVER = ("#E7EFFC", "#263A55")
ACTIVE = ("#DBEAFE", "#243D63")
ACTIVE_TEXT = ("#1D4ED8", "#BFDBFE")
SUCCESS = ("#15803D", "#4ADE80")
WARNING = ("#92400E", "#FBBF24")
ERROR = ("#B91C1C", "#EF4444")
ROW_ALT = ("#F3F7FC", "#192536")
SELECTED = ("#DBEAFE", "#2B4569")
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "assets"

SECTIONS = {
    "sort": ("Сортировка", "Распределите файлы по категориям на основе их расширений."),
    "rename": ("Переименование", "Задайте единый префикс и пронумеруйте файлы по порядку."),
    "journal": ("Журнал действий", "История операций, результатов и ошибок за текущий сеанс."),
}


def color(value: str | tuple[str, str]) -> str:
    if isinstance(value, tuple):
        return value[ctk.get_appearance_mode() == "Dark"]
    return value


class Application(ctk.CTkFrame):
    def __init__(self, master: ctk.CTk) -> None:
        super().__init__(master, fg_color=BACKGROUND, corner_radius=0)
        self.master = master
        self.organizer = Organizer()
        self.plan: Plan | None = None
        self.section = "sort"
        self.operation = "sort"
        self.folder = tk.StringVar()
        self.prefix = tk.StringVar(value="Файл")
        self.light_theme = tk.BooleanVar(value=ctk.get_appearance_mode() == "Light")
        self.workspace_status = ("Выберите рабочую папку, чтобы начать.", MUTED)
        self.summary = tk.StringVar(value=self.workspace_status[0])
        self.counters = [tk.StringVar(value="—") for _ in range(3)]
        self.nav_buttons = {}
        self.table_font = font.Font(root=master, family="Segoe UI", size=11)
        self._style = ttk.Style(master)
        self._style.theme_use("clam")
        self._build()
        self._configure_theme()
        self.prefix.trace_add("write", self._prefix_changed)
        self._log("Приложение готово к работе.")
        self._sync_buttons()
        self.pack(fill="both", expand=True)

    @staticmethod
    def _label(parent, text="", *, size=13, bold=False, text_color=TEXT, **kwargs):
        weight = "bold" if bold else "normal"
        return ctk.CTkLabel(parent, text=text, text_color=text_color,
                            font=ctk.CTkFont("Segoe UI", size, weight=weight), **kwargs)

    @staticmethod
    def _button(parent, text, command, *, primary=False, **kwargs):
        return ctk.CTkButton(
            parent, text=text, command=command, height=42, corner_radius=8,
            font=ctk.CTkFont("Segoe UI", 13, weight="bold"),
            fg_color=ACCENT if primary else "transparent",
            hover_color="#1D4ED8" if primary else HOVER,
            text_color=("#FFFFFF", "#FFFFFF") if primary else TEXT,
            text_color_disabled=("#64748B", "#8191A6"),
            border_width=0 if primary else 1, border_color=BORDER, **kwargs,
        )

    def _build(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, width=220, fg_color=SIDEBAR, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(5, weight=1)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=16, pady=(28, 32))
        self.logo_image = tk.PhotoImage(file=str(ASSETS / "logo.png"))
        self.logo = tk.Label(brand, image=self.logo_image, bd=0, highlightthickness=0)
        self.logo.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 10))
        self._label(brand, "File Organizer", size=17, bold=True).grid(row=0, column=1, sticky="w")
        self._label(brand, "Версия 1.1", size=11, text_color=MUTED).grid(
            row=1, column=1, sticky="w", pady=(0, 2))

        self._label(sidebar, "РАЗДЕЛЫ", size=11, bold=True, text_color=MUTED).grid(
            row=1, column=0, sticky="w", padx=19, pady=(0, 10))
        for row, (section, (title, _)) in enumerate(SECTIONS.items(), start=2):
            button = ctk.CTkButton(
                sidebar, text=title, command=lambda name=section: self._select_section(name),
                fg_color="transparent", hover_color=HOVER, text_color=MUTED,
                anchor="w", height=44, corner_radius=8, border_spacing=12,
                font=ctk.CTkFont("Segoe UI", 14, weight="bold"),
            )
            button.grid(row=row, column=0, sticky="ew", padx=12, pady=3)
            self.nav_buttons[section] = button

        theme_panel = ctk.CTkFrame(sidebar, fg_color="transparent")
        theme_panel.grid(row=6, column=0, sticky="ew", padx=19, pady=(12, 24))
        self._label(theme_panel, "Оформление", size=12, text_color=MUTED).pack(anchor="w", pady=(0, 10))
        self.theme_switch = ctk.CTkSwitch(
            theme_panel, text="Светлая тема", variable=self.light_theme,
            command=self._toggle_theme, font=ctk.CTkFont("Segoe UI", 13),
            text_color=TEXT, progress_color=ACCENT, fg_color=BORDER, switch_width=36,
        )
        self.theme_switch.pack(anchor="w")

        main = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew", padx=24, pady=(20, 12))
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(main, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        self.title_label = self._label(header, SECTIONS["sort"][0], size=29, bold=True, anchor="w")
        self.title_label.pack(anchor="w")
        self.description_label = self._label(
            header, SECTIONS["sort"][1], size=13, text_color=MUTED, anchor="w", justify="left"
        )
        self.description_label.pack(anchor="w", pady=(2, 0), fill="x")
        header.bind("<Configure>", lambda event: self.description_label.configure(wraplength=event.width))

        self.work_page = ctk.CTkFrame(main, fg_color="transparent", corner_radius=0)
        self.work_page.grid(row=1, column=0, sticky="nsew")
        self._build_work_page()

        self.journal_page = ctk.CTkFrame(main, fg_color="transparent", corner_radius=0)
        self._build_journal_page()

        status = ctk.CTkFrame(main, fg_color="transparent")
        status.grid(row=2, column=0, sticky="ew", pady=(9, 0))
        ctk.CTkFrame(status, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", pady=(0, 7))
        self.status_label = self._label(status, size=12, text_color=MUTED, anchor="w",
                                        justify="left", textvariable=self.summary)
        self.status_label.pack(fill="x")
        status.bind("<Configure>", lambda event: self.status_label.configure(wraplength=event.width))
        self._set_navigation()

    def _build_work_page(self) -> None:
        page = self.work_page
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(2, weight=1)

        folder_card = ctk.CTkFrame(page, fg_color=PANEL, corner_radius=12, border_width=1, border_color=BORDER)
        folder_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        folder_card.grid_columnconfigure(0, weight=1)
        self._label(folder_card, "Рабочая папка", bold=True, size=15).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(13, 7))
        path_entry = ctk.CTkEntry(
            folder_card, textvariable=self.folder, state="readonly", height=40,
            fg_color=INPUT, border_color=BORDER, text_color=TEXT,
            font=ctk.CTkFont("Segoe UI", 13), corner_radius=8,
        )
        path_entry.grid(row=1, column=0, sticky="ew", padx=(16, 10), pady=(0, 13))
        self._button(folder_card, "Выбрать папку…", self._choose_folder, width=154).grid(
            row=1, column=1, sticky="e", padx=(0, 16), pady=(0, 13))

        self.rename_options = ctk.CTkFrame(folder_card, fg_color="transparent")
        self.rename_options.grid_columnconfigure(1, weight=1)
        self._label(self.rename_options, "Префикс", bold=True).grid(
            row=0, column=0, sticky="w", padx=(0, 12))
        self.prefix_entry = ctk.CTkEntry(
            self.rename_options, textvariable=self.prefix, height=38, fg_color=INPUT,
            border_color=BORDER, text_color=TEXT, font=ctk.CTkFont("Segoe UI", 13), corner_radius=8,
        )
        self.prefix_entry.grid(row=0, column=1, sticky="ew")
        self._label(self.rename_options, "Формат: префикс_001.ext", size=12, text_color=MUTED).grid(
            row=0, column=2, sticky="e", padx=(12, 0))
        self.rename_options.grid(row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 14))
        self.rename_options.grid_remove()

        stats = ctk.CTkFrame(page, fg_color="transparent")
        stats.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for column, (title, tint) in enumerate((
            ("Найдено файлов", TEXT), ("Готово к обработке", SUCCESS), ("Конфликтов", WARNING)
        )):
            stats.grid_columnconfigure(column, weight=1, uniform="stats")
            card = ctk.CTkFrame(stats, fg_color=PANEL, corner_radius=12, border_width=1, border_color=BORDER)
            card.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 6,
                                                              0 if column == 2 else 6))
            self._label(card, title, size=12, text_color=MUTED).pack(anchor="w", padx=15, pady=(10, 0))
            self._label(card, size=27, bold=True, text_color=tint,
                        textvariable=self.counters[column]).pack(anchor="w", padx=15, pady=(0, 9))

        table_card = ctk.CTkFrame(page, fg_color=PANEL, corner_radius=12, border_width=1, border_color=BORDER)
        table_card.grid(row=2, column=0, sticky="nsew")
        table_card.grid_columnconfigure(0, weight=1)
        table_card.grid_rowconfigure(1, weight=1)
        self._label(table_card, "Предварительный просмотр", size=15, bold=True).grid(
            row=0, column=0, sticky="w", padx=16, pady=(10, 7))
        self.table_panel = ctk.CTkFrame(table_card, fg_color=INPUT, corner_radius=0)
        self.table_panel.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.table_panel.grid_columnconfigure(0, weight=1)
        self.table_panel.grid_rowconfigure(0, weight=1)
        self.table = ttk.Treeview(self.table_panel, columns=("source", "target", "status"),
                                  show="headings", selectmode="browse", style="Organizer.Treeview",
                                  height=4)
        self.columns = (("source", "Текущее имя", 190), ("target", "Новый путь", 250),
                        ("status", "Статус", 225))
        for name, title, width in self.columns:
            self.table.heading(name, text=title, anchor="w")
            self.table.column(name, width=width, minwidth=width, anchor="w", stretch=True)
        scroll_y = ctk.CTkScrollbar(self.table_panel, orientation="vertical", command=self.table.yview,
                                    fg_color=INPUT, button_color=BORDER, button_hover_color=MUTED)
        scroll_x = ctk.CTkScrollbar(self.table_panel, orientation="horizontal", command=self.table.xview,
                                    fg_color=INPUT, button_color=BORDER, button_hover_color=MUTED)
        self.table.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")

        self.empty_state = ctk.CTkFrame(self.table_panel, fg_color=INPUT, corner_radius=0)
        self.empty_title = self._label(self.empty_state, "Нет предварительного просмотра", size=16, bold=True)
        self.empty_title.pack(padx=12, pady=(8, 2))
        self.empty_description = self._label(
            self.empty_state, "Выберите папку, чтобы увидеть будущие изменения.",
            text_color=MUTED, size=13, justify="center", wraplength=420,
        )
        self.empty_description.pack(padx=12, pady=(2, 9))
        self._set_empty("Нет предварительного просмотра", "Выберите папку, чтобы увидеть будущие изменения.")

        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.grid(row=3, column=0, sticky="ew", pady=(13, 0))
        actions.grid_columnconfigure(0, weight=1)
        self.preview_button = self._button(actions, "Предварительный просмотр", self._preview, width=218)
        self.preview_button.grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.undo_button = self._button(actions, "Отменить последнюю", self._undo, width=177)
        self.undo_button.grid(row=0, column=1, sticky="e", padx=(0, 8))
        self.apply_button = self._button(actions, "Применить изменения", self._apply, primary=True, width=184)
        self.apply_button.grid(row=0, column=2, sticky="e")

    def _build_journal_page(self) -> None:
        page = self.journal_page
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(0, weight=1)
        card = ctk.CTkFrame(page, fg_color=PANEL, corner_radius=12, border_width=1, border_color=BORDER)
        card.grid(row=0, column=0, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)
        self._label(card, "Выполненные действия", size=15, bold=True).grid(
            row=0, column=0, sticky="w", padx=16, pady=(14, 8))
        self.journal = ctk.CTkTextbox(
            card, fg_color=INPUT, text_color=TEXT, border_color=BORDER, border_width=1,
            scrollbar_button_color=BORDER, scrollbar_button_hover_color=MUTED,
            font=ctk.CTkFont("Segoe UI", 13), wrap="word", state="disabled", corner_radius=8,
        )
        self.journal.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.journal_undo_button = self._button(page, "Отменить последнюю", self._undo, width=177)
        self.journal_undo_button.grid(row=1, column=0, sticky="e", pady=(13, 0))

    def _configure_theme(self) -> None:
        self.logo.configure(background=color(SIDEBAR))
        self._style.configure(
            "Organizer.Treeview", background=color(INPUT), fieldbackground=color(INPUT),
            foreground=color(TEXT), borderwidth=0, relief="flat", font=self.table_font,
            bordercolor=color(BORDER), lightcolor=color(BORDER), darkcolor=color(BORDER),
            focuscolor=color(BORDER), rowheight=round(self._apply_widget_scaling(32)),
        )
        self._style.configure(
            "Organizer.Treeview.Heading", background=color(PANEL), foreground=color(TEXT),
            bordercolor=color(BORDER), lightcolor=color(BORDER), darkcolor=color(BORDER),
            relief="flat", padding=(9, 9), font=("Segoe UI", 11, "bold"),
        )
        self._style.map("Organizer.Treeview.Heading", background=[("active", color(PANEL))])
        self._style.map("Organizer.Treeview", background=[("selected", color(SELECTED))],
                        foreground=[("selected", color(TEXT))])
        for shade, background in (("normal", INPUT), ("alternate", ROW_ALT)):
            self.table.tag_configure(shade, background=color(background))
        for tag, tint in (("ready", SUCCESS), ("conflict", ERROR), ("unchanged", MUTED)):
            self.table.tag_configure(tag, foreground=color(tint))
        self.journal.tag_config("success", foreground=color(SUCCESS))
        self.journal.tag_config("warning", foreground=color(WARNING))
        self.journal.tag_config("error", foreground=color(ERROR))
        self._set_navigation()

    def _set_navigation(self) -> None:
        for name, button in self.nav_buttons.items():
            selected = name == self.section
            button.configure(fg_color=ACTIVE if selected else "transparent",
                             text_color=ACTIVE_TEXT if selected else MUTED)

    def _toggle_theme(self) -> None:
        ctk.set_appearance_mode("Light" if self.light_theme.get() else "Dark")
        self._configure_theme()

    def _select_section(self, section: str) -> None:
        if section == self.section:
            return
        self.section = section
        title, description = SECTIONS[section]
        self.title_label.configure(text=title)
        self.description_label.configure(text=description)
        self._set_navigation()
        if section == "journal":
            self.work_page.grid_remove()
            self.journal_page.grid(row=1, column=0, sticky="nsew")
            self.journal.see("end")
            self.summary.set("Записи журнала доступны до закрытия приложения.")
            self.status_label.configure(text_color=MUTED)
        else:
            self.journal_page.grid_remove()
            self.work_page.grid()
            if section != self.operation:
                self.operation = section
                if section == "rename":
                    self.rename_options.grid()
                else:
                    self.rename_options.grid_remove()
                self._invalidate()
            else:
                self._status(*self.workspace_status)
        self._sync_buttons()

    def _status(self, message: str, tint=MUTED) -> None:
        self.workspace_status = (message, tint)
        self.summary.set(message)
        self.status_label.configure(text_color=tint)

    def _log(self, message: str, tag="") -> None:
        self.journal.configure(state="normal")
        self.journal.insert("end", f"[{datetime.now():%H:%M:%S}] {message}\n", tag)
        self.journal.see("end")
        self.journal.configure(state="disabled")

    def _set_empty(self, title: str, description: str) -> None:
        self.empty_title.configure(text=title)
        self.empty_description.configure(text=description)
        self.empty_state.place(relx=0.49, rely=0.56, anchor="center")

    def _sync_buttons(self) -> None:
        self.preview_button.configure(state="normal" if self.folder.get() else "disabled")
        can_apply = self.plan is not None and bool(self.plan.pending) and not self.plan.has_conflicts
        self.apply_button.configure(state="normal" if can_apply else "disabled",
                                    fg_color=ACCENT if can_apply else BORDER)
        undo_state = "normal" if self.organizer.can_undo else "disabled"
        self.undo_button.configure(state=undo_state)
        self.journal_undo_button.configure(state=undo_state)

    def _invalidate(self, message: str | None = None) -> None:
        self.plan = None
        self.table.delete(*self.table.get_children())
        for variable in self.counters:
            variable.set("—")
        for name, _, width in self.columns:
            self.table.column(name, width=width)
        if self.folder.get():
            hint = "Нажмите «Предварительный просмотр», чтобы построить план."
        else:
            hint = "Выберите папку, чтобы увидеть будущие изменения."
        self._set_empty("Нет предварительного просмотра", hint)
        self._status(message or hint)
        self._sync_buttons()

    def _prefix_changed(self, *_args: str) -> None:
        if self.operation == "rename":
            self._invalidate()

    def _choose_folder(self) -> None:
        selected = filedialog.askdirectory(parent=self.master, title="Выберите рабочую папку",
                                            mustexist=True, initialdir=self.folder.get() or None)
        if selected and selected != self.folder.get():
            self.folder.set(selected)
            self._invalidate()

    def _show_error(self, error: Exception) -> None:
        self._log(f"Ошибка: {error}", "error")
        self._status("Обнаружена ошибка. Подробности в журнале действий.", ERROR)
        messagebox.showerror("File Organizer", str(error), parent=self.master)

    def _preview(self) -> None:
        if not self.folder.get():
            return
        self._invalidate()
        try:
            self.plan = self.organizer.preview(self.folder.get(), self.operation, self.prefix.get())
        except OrganizerError as error:
            self._show_error(error)
            return
        plan = self.plan
        ready, conflicts = 0, 0
        widths = [item[2] for item in self.columns]
        for index, change in enumerate(plan.changes):
            if change.conflict:
                status, tag = change.conflict, "conflict"
                conflicts += 1
            elif change.unchanged:
                status, tag = "Без изменений", "unchanged"
            else:
                status, tag = "Готово", "ready"
                ready += 1
            values = (change.source.name, str(change.target.relative_to(plan.root)), status)
            for column, value in enumerate(values):
                widths[column] = max(widths[column], self.table_font.measure(value) + 22)
            shade = "alternate" if index % 2 else "normal"
            self.table.insert("", "end", values=values, tags=(shade, tag))
        for (name, _, _), width in zip(self.columns, widths):
            self.table.column(name, width=width)
        for counter, value in zip(self.counters, (len(plan.changes), ready, conflicts)):
            counter.set(str(value))
        if plan.changes:
            self.empty_state.place_forget()
        else:
            self._set_empty("В папке нет файлов", "Выберите другую папку с обычными файлами.")
        if conflicts:
            self._status(f"Устраните конфликты и обновите просмотр. Пропущено: {plan.skipped}.", WARNING)
        else:
            self._status(f"Готово к обработке: {ready}. Пропущено: {plan.skipped}.", SUCCESS if ready else MUTED)
        self._sync_buttons()

    def _apply(self) -> None:
        plan = self.plan
        if plan is None or plan.has_conflicts or not plan.pending:
            return
        if not messagebox.askyesno("Подтверждение", f"Применить изменения к {len(plan.pending)} файл(ам)?",
                                   parent=self.master):
            return
        try:
            outcome = self.organizer.apply(plan)
        except OrganizerError as error:
            self._invalidate("Обновите предварительный просмотр.")
            self._show_error(error)
            return
        self._show_outcome(outcome, undo=False)

    def _undo(self) -> None:
        if not self.organizer.can_undo:
            return
        if not messagebox.askyesno(
            "Подтверждение отмены",
            f"Вернуть файлы последней операции на исходные места?\n\nПапка: {self.organizer.undo_folder}",
            parent=self.master,
        ):
            return
        try:
            outcome = self.organizer.undo()
        except OrganizerError as error:
            self._show_error(error)
            return
        self._show_outcome(outcome, undo=True)

    def _show_outcome(self, outcome: Outcome, *, undo: bool) -> None:
        for change in outcome.moved:
            source, target = (change.target, change.source) if undo else (change.source, change.target)
            self._log(f"{source} → {target}")
        verb = "Возвращено" if undo else "Изменено"
        summary = f"{verb} файлов: {len(outcome.moved)}."
        self._log(summary, "warning" if outcome.error else "success")
        self._invalidate(f"{summary} Создайте новый предварительный просмотр.")
        if outcome.error:
            self._status(f"{summary} Операция остановлена. Подробности в журнале.", WARNING)
            self._log(outcome.error, "error")
            messagebox.showwarning("Операция остановлена", f"{summary}\n\n{outcome.error}",
                                   parent=self.master)
        else:
            self._status(f"{summary} Создайте новый предварительный просмотр.", SUCCESS)
            messagebox.showinfo("Готово", summary, parent=self.master)


def main() -> None:
    ctk.set_appearance_mode("Dark")
    root = ctk.CTk()
    root.title("File Organizer 1.1")
    root.geometry("1160x780")
    root.minsize(1000, 700)
    root.iconbitmap(str(ASSETS / "file-organizer.ico"))
    root.configure(fg_color=BACKGROUND)
    Application(root)
    root.mainloop()


if __name__ == "__main__":
    main()
