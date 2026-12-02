import os
import platform
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox
import customtkinter as ctk
import pandas as pd
from Matcher_V2 import Matcher

ctk.set_appearance_mode("System")

TOKENS = {
    "canvas":         ("#F3F5F4", "#101412"),
    "sidebar":        ("#E9EEEB", "#161B18"),
    "surface":        ("#FFFFFF", "#1A211E"),
    "surface_subtle": ("#F7F9F8", "#141A17"),
    "border":         ("#DCE3DF", "#28322D"),
    "divider":        ("#E6ECE9", "#242D28"),
    "text_primary":   ("#131B17", "#EDF2EF"),
    "text_secondary": ("#4E5D55", "#9AA9A1"),
    "text_muted":     ("#687770", "#7D8C84"),
    "accent":         ("#146C43", "#2EA86E"),
    "accent_hover":   ("#0F5132", "#25905D"),
    "accent_soft":    ("#DFEFE6", "#1D382B"),
    "accent_text":    ("#FFFFFF", "#0A1711"),
    "nav_hover":      ("#DFE7E2", "#1F2823"),
    "nav_active":     ("#D8E7DF", "#1F352A"),
    "console_bg":     ("#181E1B", "#0C100E"),
    "console_fg":     ("#D7E2DC", "#D7E2DC"),
    "status_ready":   ("#146C43", "#34D399"),
    "status_pending": ("#9A6700", "#E5B567"),
}

DEFAULT_WEIGHTS = {"faculty": "40", "gender": "120", "interest": "2"}
DEFAULT_LOTTERY = 40


def pick_platform_fonts(root):
    """Select native UI sans and monospace fonts on macOS, Windows, or Linux."""
    available = set(tkfont.families(root))
    sys_name = platform.system()

    if sys_name == "Darwin":
        sans_candidates = ["SF Pro Text", "SF Pro Display", "Helvetica Neue", "Avenir Next"]
        mono_candidates = ["SF Mono", "Menlo", "Monaco"]
    elif sys_name == "Windows":
        sans_candidates = ["Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Calibri"]
        mono_candidates = ["Cascadia Code", "Consolas", "Courier New"]
    else:
        sans_candidates = ["Inter", "Ubuntu", "Cantarell", "DejaVu Sans"]
        mono_candidates = ["JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono"]

    sans = next((f for f in sans_candidates if f in available), "Helvetica")
    mono = next((f for f in mono_candidates if f in available), "Courier")
    return sans, mono


class MatcherApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("NUS Buddy Matcher")
        self.geometry("980x780")
        self.minsize(840, 640)
        self.configure(fg_color=TOKENS["canvas"])

        # Platform-native typography (strict 3-size body hierarchy + console mono)
        sans, mono = pick_platform_fonts(self)
        self.f_brand   = ctk.CTkFont(family=sans, size=18, weight="bold")
        self.f_title   = ctk.CTkFont(family=sans, size=22, weight="bold")
        self.f_section = ctk.CTkFont(family=sans, size=14, weight="bold")
        self.f_body    = ctk.CTkFont(family=sans, size=14)
        self.f_meta    = ctk.CTkFont(family=sans, size=13)
        self.f_meta_b  = ctk.CTkFont(family=sans, size=13, weight="bold")
        self.f_btn     = ctk.CTkFont(family=sans, size=14, weight="bold")
        self.f_mono    = ctk.CTkFont(family=mono, size=12)

        # File paths & metadata
        self.exchanger_file = ctk.StringVar(value="")
        self.buddy_file = ctk.StringVar(value="")
        self.exch_display = ctk.StringVar(value="No file selected")
        self.buddy_display = ctk.StringVar(value="No file selected")
        self.exch_meta = ctk.StringVar(value="Microsoft Forms export (.xlsx or .csv)")
        self.buddy_meta = ctk.StringVar(value="Microsoft Forms export (.xlsx or .csv)")

        # Settings state
        self.fac_pts = ctk.StringVar(value=DEFAULT_WEIGHTS["faculty"])
        self.gen_pts = ctk.StringVar(value=DEFAULT_WEIGHTS["gender"])
        self.int_pts = ctk.StringVar(value=DEFAULT_WEIGHTS["interest"])
        self.lottery_val = ctk.IntVar(value=DEFAULT_LOTTERY)

        # Dynamic mapping state
        self.exch_info_vars = {}
        self.buddy_info_vars = {}
        self.exch_pref_vars = {}
        self.buddy_pref_vars = {}
        self.exch_count_var = ctk.StringVar(value="")
        self.buddy_count_var = ctk.StringVar(value="")

        # UI navigation & log state
        self.active_view = None
        self.views = {}
        self.nav_buttons = {}
        self.nav_indicators = {}
        self.nav_status_dots = {}
        self.log_visible = True

        self._build_layout()
        self._bind_shortcuts()
        self.select_view("overview")
        self._refresh_readiness()

    # --------------------------------------------------------------------------
    # Shell Layout: Left Navigation Rail (macOS Sidebar / Fluent 2 NavigationView)
    #               + Main Workspace + Persistent Run Bar & Activity Log
    # --------------------------------------------------------------------------
    def _build_layout(self):
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left Navigation Rail
        self.sidebar = ctk.CTkFrame(
            self, width=232, corner_radius=0,
            fg_color=TOKENS["sidebar"], border_width=0
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(6, weight=1)

        # Right border hairline separating sidebar from workspace
        sep = ctk.CTkFrame(self.sidebar, width=1, corner_radius=0, fg_color=TOKENS["border"])
        sep.place(relx=1.0, rely=0.0, relheight=1.0, anchor="ne")

        # Brand Header
        brand_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_box.grid(row=0, column=0, sticky="ew", padx=20, pady=(24, 22))
        ctk.CTkLabel(
            brand_box, text="NUS Buddy", font=self.f_brand,
            text_color=TOKENS["text_primary"], anchor="w"
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand_box, text="Matching Engine V2", font=self.f_meta,
            text_color=TOKENS["text_muted"], anchor="w"
        ).pack(anchor="w", pady=(1, 0))

        # 4 Navigation Destinations
        nav_items = [
            ("overview",  "Overview"),
            ("files",     "Files & Settings"),
            ("exchanger", "Exchanger Map"),
            ("buddy",     "Buddy Map"),
        ]
        for idx, (key, label) in enumerate(nav_items, start=1):
            row_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent", height=40)
            row_frame.grid(row=idx, column=0, sticky="ew", padx=12, pady=3)
            row_frame.grid_columnconfigure(1, weight=1)

            # Active left accent pill (Fluent 2 / macOS style)
            indicator = ctk.CTkFrame(row_frame, width=3, height=20, corner_radius=2, fg_color="transparent")
            indicator.grid(row=0, column=0, padx=(2, 6), pady=10, sticky="ns")

            btn = ctk.CTkButton(
                row_frame, text=label, anchor="w", height=38, corner_radius=8,
                font=self.f_body, fg_color="transparent",
                hover_color=TOKENS["nav_hover"],
                text_color=TOKENS["text_secondary"],
                command=lambda k=key: self.select_view(k)
            )
            btn.grid(row=0, column=1, sticky="ew")

            # Subtle status dot for mapping/file readiness
            dot = ctk.CTkLabel(row_frame, text="", width=14, font=self.f_meta, text_color=TOKENS["status_ready"])
            dot.grid(row=0, column=2, padx=(0, 6))

            self.nav_buttons[key] = btn
            self.nav_indicators[key] = indicator
            self.nav_status_dots[key] = dot

        # Appearance Switcher at Sidebar Footer (Apple HIG / Fluent 2 Personalization)
        footer_side = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer_side.grid(row=7, column=0, sticky="ew", padx=16, pady=(12, 20))

        ctk.CTkLabel(
            footer_side, text="Appearance", font=self.f_meta,
            text_color=TOKENS["text_muted"], anchor="w"
        ).pack(anchor="w", padx=4, pady=(0, 6))

        self.theme_switch = ctk.CTkSegmentedButton(
            footer_side, values=["System", "Light", "Dark"],
            font=self.f_meta, height=32, corner_radius=8,
            fg_color=TOKENS["surface_subtle"],
            selected_color=TOKENS["accent"],
            selected_hover_color=TOKENS["accent_hover"],
            unselected_color=TOKENS["surface_subtle"],
            unselected_hover_color=TOKENS["nav_hover"],
            text_color=TOKENS["text_primary"],
            command=self._change_appearance
        )
        self.theme_switch.set("System")
        self.theme_switch.pack(fill="x")

        shortcut_mod = "Cmd" if platform.system() == "Darwin" else "Ctrl"
        ctk.CTkLabel(
            footer_side, text=f"{shortcut_mod}+1 to 4 switch views",
            font=self.f_meta, text_color=TOKENS["text_muted"]
        ).pack(anchor="w", padx=4, pady=(10, 0))

        # Main Right Workspace (Content Stack + Persistent Footer)
        self.main_area = ctk.CTkFrame(self, corner_radius=0, fg_color=TOKENS["canvas"])
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_columnconfigure(0, weight=1)
        self.main_area.grid_rowconfigure(0, weight=1)
        self.main_area.grid_rowconfigure(1, weight=0)

        # Content Container
        self.content_stack = ctk.CTkFrame(self.main_area, corner_radius=0, fg_color="transparent")
        self.content_stack.grid(row=0, column=0, sticky="nsew")
        self.content_stack.grid_columnconfigure(0, weight=1)
        self.content_stack.grid_rowconfigure(0, weight=1)

        # Build the 4 views
        self._build_overview_view()
        self._build_files_view()
        self._build_mapping_view("exchanger")
        self._build_mapping_view("buddy")

        # Persistent Bottom Action Bar & Collapsible Activity Console
        self._build_footer_dock()

    # --------------------------------------------------------------------------
    # View 1: Overview (Landing Tab explaining the workflow)
    # --------------------------------------------------------------------------
    def _build_overview_view(self):
        frame = ctk.CTkScrollableFrame(self.content_stack, corner_radius=0, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        wrap = ctk.CTkFrame(frame, fg_color="transparent")
        wrap.grid(row=0, column=0, sticky="nsew", padx=32, pady=(26, 20))
        wrap.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            wrap, text="Welcome to NUS Buddy Matcher",
            font=self.f_title, text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            wrap,
            text="Pair incoming exchange students with local NUS buddies using global score optimization and flexible column mapping.",
            font=self.f_body, text_color=TOKENS["text_secondary"],
            anchor="w", justify="left", wraplength=620
        ).grid(row=1, column=0, sticky="w", pady=(6, 22))

        # Workflow Panel (clean elevated surface, separated by 1px hairlines)
        panel = ctk.CTkFrame(
            wrap, corner_radius=14, fg_color=TOKENS["surface"],
            border_width=1, border_color=TOKENS["border"]
        )
        panel.grid(row=2, column=0, sticky="ew")
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            panel, text="How the matching workflow runs",
            font=self.f_section, text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, sticky="w", padx=22, pady=(18, 12))

        steps = [
            ("1", "Load registration sheets",
             "Select your Exchanger and Buddy spreadsheets (.xlsx or .csv) under Files & Settings. Headers are read automatically."),
            ("2", "Configure lottery and weights",
             "Choose what percentage of willing buddies can receive a second exchanger, then tune Faculty, Gender, and Interest weights."),
            ("3", "Verify column mapping",
             "Open Exchanger Map and Buddy Map to confirm the auto-detected preference columns and choose which fields appear in exports."),
            ("4", "Run matching and export CSVs",
             "Click Begin Matching below. Results save beside your Buddy file as split MailMerge CSVs (1 Exchanger, 2 Exchangers, Unmatched, and Exchanger list)."),
        ]

        row_cursor = 1
        for idx, (num, title, desc) in enumerate(steps):
            if idx > 0:
                ctk.CTkFrame(panel, height=1, fg_color=TOKENS["divider"]).grid(
                    row=row_cursor, column=0, sticky="ew", padx=22
                )
                row_cursor += 1

            step_row = ctk.CTkFrame(panel, fg_color="transparent")
            step_row.grid(row=row_cursor, column=0, sticky="ew", padx=22, pady=12)
            step_row.grid_columnconfigure(1, weight=1)

            num_circle = ctk.CTkLabel(
                step_row, text=num, width=28, height=28, corner_radius=14,
                fg_color=TOKENS["accent_soft"], text_color=TOKENS["accent"],
                font=self.f_meta_b
            )
            num_circle.grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 14), pady=(2, 0))

            ctk.CTkLabel(
                step_row, text=title, font=self.f_section,
                text_color=TOKENS["text_primary"], anchor="w"
            ).grid(row=0, column=1, sticky="w")

            ctk.CTkLabel(
                step_row, text=desc, font=self.f_meta,
                text_color=TOKENS["text_secondary"], anchor="w", justify="left", wraplength=540
            ).grid(row=1, column=1, sticky="w", pady=(2, 0))
            row_cursor += 1

        # Bottom spacing inside panel
        ctk.CTkFrame(panel, height=8, fg_color="transparent").grid(row=row_cursor, column=0)

        # Single Clear Primary CTA to begin workflow
        cta_row = ctk.CTkFrame(wrap, fg_color="transparent")
        cta_row.grid(row=3, column=0, sticky="ew", pady=(18, 0))

        ctk.CTkButton(
            cta_row, text="Start with Files & Settings", height=42, corner_radius=10,
            font=self.f_btn, fg_color=TOKENS["accent"], hover_color=TOKENS["accent_hover"],
            text_color=TOKENS["accent_text"], width=230,
            command=lambda: self.select_view("files")
        ).pack(side="left")

        ctk.CTkLabel(
            cta_row, text="You can switch freely between tabs at any time.",
            font=self.f_meta, text_color=TOKENS["text_muted"]
        ).pack(side="left", padx=(16, 0))

        self.views["overview"] = frame

    # --------------------------------------------------------------------------
    # View 2: Files & Settings (Overhaul of user's mockup)
    # --------------------------------------------------------------------------
    def _build_files_view(self):
        frame = ctk.CTkScrollableFrame(self.content_stack, corner_radius=0, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        wrap = ctk.CTkFrame(frame, fg_color="transparent")
        wrap.grid(row=0, column=0, sticky="nsew", padx=32, pady=(26, 20))
        wrap.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            wrap, text="Files & Settings",
            font=self.f_title, text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            wrap, text="Import your registration spreadsheets and adjust matching priorities.",
            font=self.f_body, text_color=TOKENS["text_secondary"], anchor="w"
        ).grid(row=1, column=0, sticky="w", pady=(4, 18))

        # Section 1: Data Files
        files_panel = ctk.CTkFrame(
            wrap, corner_radius=14, fg_color=TOKENS["surface"],
            border_width=1, border_color=TOKENS["border"]
        )
        files_panel.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        files_panel.grid_columnconfigure(0, weight=1)

        self._add_file_row(
            files_panel, row=0, label="Exchanger data file",
            display_var=self.exch_display, meta_var=self.exch_meta,
            command=self.browse_exchanger
        )
        ctk.CTkFrame(files_panel, height=1, fg_color=TOKENS["divider"]).grid(
            row=1, column=0, sticky="ew", padx=22
        )
        self._add_file_row(
            files_panel, row=2, label="Buddy data file",
            display_var=self.buddy_display, meta_var=self.buddy_meta,
            command=self.browse_buddy
        )

        # Section 2: Lottery Win Chance
        lottery_panel = ctk.CTkFrame(
            wrap, corner_radius=14, fg_color=TOKENS["surface"],
            border_width=1, border_color=TOKENS["border"]
        )
        lottery_panel.grid(row=3, column=0, sticky="ew", pady=(0, 14))
        lottery_panel.grid_columnconfigure(0, weight=1)

        lot_header = ctk.CTkFrame(lottery_panel, fg_color="transparent")
        lot_header.grid(row=0, column=0, sticky="ew", padx=22, pady=(16, 4))
        lot_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            lot_header, text="Lottery win chance", font=self.f_section,
            text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, sticky="w")

        self.lottery_readout = ctk.CTkLabel(
            lot_header, text=f"{DEFAULT_LOTTERY}%", font=self.f_section,
            text_color=TOKENS["accent"], anchor="e"
        )
        self.lottery_readout.grid(row=0, column=1, sticky="e")

        self.lottery_slider = ctk.CTkSlider(
            lottery_panel, from_=0, to=100, number_of_steps=20,
            button_color=TOKENS["accent"], button_hover_color=TOKENS["accent_hover"],
            progress_color=TOKENS["accent"], fg_color=TOKENS["border"],
            height=18, command=self._on_slider_change
        )
        self.lottery_slider.set(DEFAULT_LOTTERY)
        self.lottery_slider.grid(row=1, column=0, sticky="ew", padx=22, pady=(6, 4))

        scale_row = ctk.CTkFrame(lottery_panel, fg_color="transparent")
        scale_row.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 14))
        scale_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            scale_row,
            text="Percentage of eligible buddies who can receive more than 1 exchanger.",
            font=self.f_meta, text_color=TOKENS["text_secondary"], anchor="w"
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            scale_row, text="0 to 100%", font=self.f_meta,
            text_color=TOKENS["text_muted"], anchor="e"
        ).grid(row=0, column=1, sticky="e")

        # Section 3: Algorithm Weights (3-Column Horizontal Grid matching user's mockup)
        weights_panel = ctk.CTkFrame(
            wrap, corner_radius=14, fg_color=TOKENS["surface"],
            border_width=1, border_color=TOKENS["border"]
        )
        weights_panel.grid(row=4, column=0, sticky="ew")
        weights_panel.grid_columnconfigure(0, weight=1)

        w_header = ctk.CTkFrame(weights_panel, fg_color="transparent")
        w_header.grid(row=0, column=0, sticky="ew", padx=22, pady=(16, 10))
        w_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            w_header, text="Algorithm weights", font=self.f_section,
            text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            w_header, text="Reset defaults", width=104, height=28, corner_radius=6,
            font=self.f_meta, fg_color="transparent",
            hover_color=TOKENS["nav_hover"], text_color=TOKENS["accent"],
            command=self._reset_weights
        ).grid(row=0, column=1, sticky="e")

        w_grid = ctk.CTkFrame(weights_panel, fg_color="transparent")
        w_grid.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 8))
        for c in range(3):
            w_grid.grid_columnconfigure(c, weight=1, uniform="weights")

        weight_specs = [
            (0, "Faculty", self.fac_pts, "Explicit form question"),
            (1, "Gender", self.gen_pts, "Highest priority tier"),
            (2, "Interest", self.int_pts, "Points per shared hobby"),
        ]
        for col_idx, title, var, hint in weight_specs:
            pad_l = 0 if col_idx == 0 else 8
            pad_r = 0 if col_idx == 2 else 8
            cell = ctk.CTkFrame(w_grid, fg_color="transparent")
            cell.grid(row=0, column=col_idx, sticky="ew", padx=(pad_l, pad_r))
            cell.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                cell, text=title, font=self.f_meta_b,
                text_color=TOKENS["text_primary"], anchor="w"
            ).grid(row=0, column=0, sticky="w", pady=(0, 4))

            ctk.CTkEntry(
                cell, textvariable=var, height=38, corner_radius=8,
                font=self.f_body, fg_color=TOKENS["surface_subtle"],
                border_color=TOKENS["border"], border_width=1,
                text_color=TOKENS["text_primary"]
            ).grid(row=1, column=0, sticky="ew")

            ctk.CTkLabel(
                cell, text=hint, font=self.f_meta,
                text_color=TOKENS["text_muted"], anchor="w"
            ).grid(row=2, column=0, sticky="w", pady=(4, 0))

        ctk.CTkFrame(weights_panel, height=12, fg_color="transparent").grid(row=2, column=0)

        self.views["files"] = frame

    def _add_file_row(self, parent, row, label, display_var, meta_var, command):
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=0, sticky="ew", padx=22, pady=15)
        box.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            box, text=label, font=self.f_section,
            text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        field = ctk.CTkFrame(
            box, height=40, corner_radius=8, fg_color=TOKENS["surface_subtle"],
            border_width=1, border_color=TOKENS["border"]
        )
        field.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        field.grid_propagate(False)
        field.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            field, textvariable=display_var, font=self.f_body,
            text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, sticky="ew", padx=12, pady=8)

        ctk.CTkButton(
            box, text="Browse...", width=108, height=40, corner_radius=8,
            font=self.f_meta_b, fg_color=TOKENS["accent_soft"],
            hover_color=TOKENS["nav_active"], text_color=TOKENS["accent"],
            command=command
        ).grid(row=1, column=1, sticky="e")

        ctk.CTkLabel(
            box, textvariable=meta_var, font=self.f_meta,
            text_color=TOKENS["text_muted"], anchor="w"
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(5, 0))

    # --------------------------------------------------------------------------
    # Views 3 & 4: Exchanger Map & Buddy Map (2-Column Desktop Split)
    # --------------------------------------------------------------------------
    def _build_mapping_view(self, target):
        frame = ctk.CTkFrame(self.content_stack, corner_radius=0, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)

        title = "Exchanger Map" if target == "exchanger" else "Buddy Map"
        subtitle = (
            "Confirm the auto-detected preference columns on the left and choose which student fields to export on the right."
        )

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=32, pady=(26, 14))
        ctk.CTkLabel(
            header, text=title, font=self.f_title,
            text_color=TOKENS["text_primary"], anchor="w"
        ).pack(anchor="w")
        ctk.CTkLabel(
            header, text=subtitle, font=self.f_body,
            text_color=TOKENS["text_secondary"], anchor="w", justify="left", wraplength=640
        ).pack(anchor="w", pady=(4, 0))

        body = ctk.CTkFrame(frame, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=32, pady=(0, 16))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        if target == "exchanger":
            self.exch_map_body = body
        else:
            self.buddy_map_body = body

        self._render_empty_mapping(target)
        self.views[target] = frame

    def _render_empty_mapping(self, target):
        body = self.exch_map_body if target == "exchanger" else self.buddy_map_body
        for w in body.winfo_children():
            w.destroy()

        empty = ctk.CTkFrame(
            body, corner_radius=14, fg_color=TOKENS["surface"],
            border_width=1, border_color=TOKENS["border"]
        )
        empty.grid(row=0, column=0, sticky="nsew")
        empty.grid_columnconfigure(0, weight=1)
        empty.grid_rowconfigure(0, weight=1)

        inner = ctk.CTkFrame(empty, fg_color="transparent")
        inner.grid(row=0, column=0)

        role = "Exchanger" if target == "exchanger" else "Buddy"
        cmd = self.browse_exchanger if target == "exchanger" else self.browse_buddy

        ctk.CTkLabel(
            inner, text=f"No {role.lower()} spreadsheet loaded yet",
            font=self.f_section, text_color=TOKENS["text_primary"]
        ).pack(pady=(0, 6))

        ctk.CTkLabel(
            inner, text=f"Load a {role.lower()} Excel or CSV file to auto-map its columns here.",
            font=self.f_meta, text_color=TOKENS["text_secondary"]
        ).pack(pady=(0, 16))

        ctk.CTkButton(
            inner, text=f"Select {role.lower()} file", height=38, width=190,
            corner_radius=8, font=self.f_meta_b,
            fg_color=TOKENS["accent"], hover_color=TOKENS["accent_hover"],
            text_color=TOKENS["accent_text"], command=cmd
        ).pack()

    def _populate_mapping_view(self, target, columns):
        body = self.exch_map_body if target == "exchanger" else self.buddy_map_body
        info_vars = self.exch_info_vars if target == "exchanger" else self.buddy_info_vars
        pref_vars = self.exch_pref_vars if target == "exchanger" else self.buddy_pref_vars
        count_var = self.exch_count_var if target == "exchanger" else self.buddy_count_var

        for w in body.winfo_children():
            w.destroy()
        info_vars.clear()
        pref_vars.clear()

        body.grid_columnconfigure(0, weight=1, uniform="mapcols")
        body.grid_columnconfigure(1, weight=1, uniform="mapcols")
        body.grid_rowconfigure(0, weight=1)

        # Left Panel: Core Preference Dropdowns (Required)
        left_panel = ctk.CTkFrame(
            body, corner_radius=14, fg_color=TOKENS["surface"],
            border_width=1, border_color=TOKENS["border"]
        )
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left_panel.grid_columnconfigure(0, weight=1)
        left_panel.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            left_panel, text="Core algorithm columns",
            font=self.f_section, text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))

        left_scroll = ctk.CTkScrollableFrame(left_panel, fg_color="transparent")
        left_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 12))
        left_scroll.grid_columnconfigure(0, weight=1)

        pref_labels = [
            "Faculty",
            "Same faculty preference",
            "Gender",
            "Same gender preference",
            "Interests",
        ]
        keywords = [
            ["faculty"],
            ["same faculty"],
            ["gender", "sex"],
            ["same gender"],
            ["interest", "hobby", "share"],
        ]
        if target == "buddy":
            pref_labels.append("Capacity (more than 1 exchanger)")
            keywords.append(["capacity", "how many", "number", "more than 1", "paired"])

        options = ["-- Select Column --"] + columns

        for i, label in enumerate(pref_labels):
            ctk.CTkLabel(
                left_scroll, text=label, font=self.f_meta_b,
                text_color=TOKENS["text_primary"], anchor="w"
            ).grid(row=i * 2, column=0, sticky="w", padx=10, pady=(8 if i > 0 else 2, 3))

            dropdown = ctk.CTkComboBox(
                left_scroll, values=options, height=36, corner_radius=8,
                font=self.f_meta, dropdown_font=self.f_meta,
                fg_color=TOKENS["surface_subtle"], border_color=TOKENS["border"],
                button_color=TOKENS["border"], button_hover_color=TOKENS["accent"],
                text_color=TOKENS["text_primary"],
                command=lambda _val: self._refresh_readiness()
            )

            best_guess = "-- Select Column --"
            for col in columns:
                col_low = col.lower()
                if i == 0 and "same faculty" in col_low:
                    continue
                if i == 2 and "same gender" in col_low:
                    continue
                if any(kw in col_low for kw in keywords[i]):
                    best_guess = col
                    break

            dropdown.set(best_guess)
            dropdown.configure(state="readonly")
            dropdown.grid(row=i * 2 + 1, column=0, sticky="ew", padx=10, pady=(0, 4))
            pref_vars[i] = dropdown

        # Right Panel: Output Columns for CSV MailMerge
        right_panel = ctk.CTkFrame(
            body, corner_radius=14, fg_color=TOKENS["surface"],
            border_width=1, border_color=TOKENS["border"]
        )
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_rowconfigure(2, weight=1)

        r_head = ctk.CTkFrame(right_panel, fg_color="transparent")
        r_head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 4))
        r_head.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            r_head, text="Export columns", font=self.f_section,
            text_color=TOKENS["text_primary"], anchor="w"
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            r_head, textvariable=count_var, font=self.f_meta,
            text_color=TOKENS["text_muted"], anchor="e"
        ).grid(row=0, column=1, sticky="e")

        # Select All / None bar
        bar = ctk.CTkFrame(right_panel, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 6))

        ctk.CTkButton(
            bar, text="Select all", width=76, height=26, corner_radius=6,
            font=self.f_meta, fg_color="transparent",
            hover_color=TOKENS["nav_hover"], text_color=TOKENS["accent"],
            command=lambda t=target: self._set_all_checks(t, True)
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            bar, text="Clear all", width=72, height=26, corner_radius=6,
            font=self.f_meta, fg_color="transparent",
            hover_color=TOKENS["nav_hover"], text_color=TOKENS["text_secondary"],
            command=lambda t=target: self._set_all_checks(t, False)
        ).pack(side="left")

        right_scroll = ctk.CTkScrollableFrame(right_panel, fg_color="transparent")
        right_scroll.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 12))

        for col in columns:
            var = ctk.BooleanVar(value=True)
            cb = ctk.CTkCheckBox(
                right_scroll, text=col, variable=var, font=self.f_meta,
                fg_color=TOKENS["accent"], hover_color=TOKENS["accent_hover"],
                border_color=TOKENS["border"], text_color=TOKENS["text_primary"],
                checkbox_width=18, checkbox_height=18, corner_radius=5,
                command=lambda t=target: self._update_check_count(t)
            )
            cb.pack(anchor="w", padx=8, pady=4)
            info_vars[col] = var

        self._update_check_count(target)
        self._refresh_readiness()

    # --------------------------------------------------------------------------
    # Persistent Footer: Action Bar + Collapsible Activity Console
    # --------------------------------------------------------------------------
    def _build_footer_dock(self):
        dock = ctk.CTkFrame(
            self.main_area, corner_radius=0, fg_color=TOKENS["surface"],
            border_width=0
        )
        dock.grid(row=1, column=0, sticky="ew")
        dock.grid_columnconfigure(0, weight=1)

        # Top hairline border
        ctk.CTkFrame(dock, height=1, fg_color=TOKENS["border"]).grid(row=0, column=0, sticky="ew")

        # Action Bar (Material 3 Expressive high-contrast primary action)
        action_bar = ctk.CTkFrame(dock, fg_color="transparent")
        action_bar.grid(row=1, column=0, sticky="ew", padx=28, pady=12)
        action_bar.grid_columnconfigure(0, weight=1)

        status_col = ctk.CTkFrame(action_bar, fg_color="transparent")
        status_col.grid(row=0, column=0, sticky="w")

        self.readiness_label = ctk.CTkLabel(
            status_col, text="Load Exchanger and Buddy files to begin",
            font=self.f_meta_b, text_color=TOKENS["text_secondary"], anchor="w"
        )
        self.readiness_label.pack(anchor="w")

        log_controls = ctk.CTkFrame(status_col, fg_color="transparent")
        log_controls.pack(anchor="w", pady=(2, 0))

        self.toggle_log_btn = ctk.CTkButton(
            log_controls, text="Hide activity log", width=110, height=22, corner_radius=5,
            font=self.f_meta, fg_color="transparent", hover_color=TOKENS["nav_hover"],
            text_color=TOKENS["text_muted"], anchor="w", command=self._toggle_log
        )
        self.toggle_log_btn.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            log_controls, text="Clear log", width=66, height=22, corner_radius=5,
            font=self.f_meta, fg_color="transparent", hover_color=TOKENS["nav_hover"],
            text_color=TOKENS["text_muted"], command=self._clear_log
        ).pack(side="left")

        self.run_btn = ctk.CTkButton(
            action_bar, text="Begin Matching", height=44, width=210, corner_radius=22,
            font=self.f_btn, fg_color=TOKENS["accent"], hover_color=TOKENS["accent_hover"],
            text_color=TOKENS["accent_text"], command=self.run_matching
        )
        self.run_btn.grid(row=0, column=1, sticky="e")

        # Sleek Activity Log Console
        self.console_wrap = ctk.CTkFrame(dock, fg_color="transparent")
        self.console_wrap.grid(row=2, column=0, sticky="ew", padx=28, pady=(0, 14))
        self.console_wrap.grid_columnconfigure(0, weight=1)

        self.console = ctk.CTkTextbox(
            self.console_wrap, height=84, corner_radius=10,
            font=self.f_mono, fg_color=TOKENS["console_bg"],
            text_color=TOKENS["console_fg"], border_width=1, border_color=TOKENS["border"]
        )
        self.console.grid(row=0, column=0, sticky="ew")
        self.console.insert("0.0", "Ready. Load your Exchanger and Buddy spreadsheets under Files & Settings.\n")
        self.console.configure(state="disabled")

    # --------------------------------------------------------------------------
    # Navigation, Theme & Keyboard Shortcuts
    # --------------------------------------------------------------------------
    def _bind_shortcuts(self):
        mod = "Command" if platform.system() == "Darwin" else "Control"
        self.bind(f"<{mod}-Key-1>", lambda _e: self.select_view("overview"))
        self.bind(f"<{mod}-Key-2>", lambda _e: self.select_view("files"))
        self.bind(f"<{mod}-Key-3>", lambda _e: self.select_view("exchanger"))
        self.bind(f"<{mod}-Key-4>", lambda _e: self.select_view("buddy"))
        self.bind(f"<{mod}-r>", lambda _e: self.run_matching())

    def select_view(self, key):
        if self.active_view == key:
            return
        for k, view in self.views.items():
            if k == key:
                view.grid(row=0, column=0, sticky="nsew")
            else:
                view.grid_forget()

        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(fg_color=TOKENS["nav_active"], text_color=TOKENS["text_primary"], font=self.f_section)
                self.nav_indicators[k].configure(fg_color=TOKENS["accent"])
            else:
                btn.configure(fg_color="transparent", text_color=TOKENS["text_secondary"], font=self.f_body)
                self.nav_indicators[k].configure(fg_color="transparent")

        self.active_view = key

    def _change_appearance(self, choice):
        ctk.set_appearance_mode(choice)

    def _on_slider_change(self, value):
        val = int(round(value))
        self.lottery_val.set(val)
        self.lottery_readout.configure(text=f"{val}%")

    def _reset_weights(self):
        self.fac_pts.set(DEFAULT_WEIGHTS["faculty"])
        self.gen_pts.set(DEFAULT_WEIGHTS["gender"])
        self.int_pts.set(DEFAULT_WEIGHTS["interest"])
        self.lottery_slider.set(DEFAULT_LOTTERY)
        self._on_slider_change(DEFAULT_LOTTERY)
        self.log("Settings reset to defaults (Faculty: 40, Gender: 120, Interest: 2, Lottery: 40%).")

    def _toggle_log(self):
        self.log_visible = not self.log_visible
        if self.log_visible:
            self.console_wrap.grid(row=2, column=0, sticky="ew", padx=28, pady=(0, 14))
            self.toggle_log_btn.configure(text="Hide activity log")
        else:
            self.console_wrap.grid_forget()
            self.toggle_log_btn.configure(text="Show activity log")

    def _clear_log(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    def log(self, message):
        self.console.configure(state="normal")
        self.console.insert("end", message + "\n")
        self.console.see("end")
        self.console.configure(state="disabled")
        self.update()

    # --------------------------------------------------------------------------
    # File Loading & Readiness Checks
    # --------------------------------------------------------------------------
    def browse_exchanger(self):
        filename = filedialog.askopenfilename(
            title="Select Exchanger Data File",
            filetypes=[("Excel files", "*.xlsx *.xls"), ("CSV files", "*.csv")]
        )
        if filename:
            self.exchanger_file.set(filename)
            self.load_columns(filename, "exchanger")

    def browse_buddy(self):
        filename = filedialog.askopenfilename(
            title="Select Buddy Data File",
            filetypes=[("Excel files", "*.xlsx *.xls"), ("CSV files", "*.csv")]
        )
        if filename:
            self.buddy_file.set(filename)
            self.load_columns(filename, "buddy")

    def load_columns(self, filename, target):
        try:
            if filename.lower().endswith((".xlsx", ".xls")):
                df = pd.read_excel(filename)
            else:
                df = pd.read_csv(filename, encoding="utf-8", encoding_errors="replace")
            columns = df.columns.tolist()
            row_count = len(df)
            short_name = os.path.basename(filename)

            if target == "exchanger":
                self.exch_display.set(short_name)
                self.exch_meta.set(f"{row_count} rows · {len(columns)} columns detected")
                self._populate_mapping_view("exchanger", columns)
                self.log(f"Loaded exchanger file: {short_name} ({row_count} rows, {len(columns)} columns).")
            else:
                self.buddy_display.set(short_name)
                self.buddy_meta.set(f"{row_count} rows · {len(columns)} columns detected")
                self._populate_mapping_view("buddy", columns)
                self.log(f"Loaded buddy file: {short_name} ({row_count} rows, {len(columns)} columns).")

        except Exception as e:
            messagebox.showerror("Error Reading File", f"Could not read file:\n{str(e)}")
            self.log(f"ERROR reading {target} file: {str(e)}")

    def _set_all_checks(self, target, state):
        vars_dict = self.exch_info_vars if target == "exchanger" else self.buddy_info_vars
        for var in vars_dict.values():
            var.set(state)
        self._update_check_count(target)

    def _update_check_count(self, target):
        vars_dict = self.exch_info_vars if target == "exchanger" else self.buddy_info_vars
        count_var = self.exch_count_var if target == "exchanger" else self.buddy_count_var
        selected = sum(1 for v in vars_dict.values() if v.get())
        count_var.set(f"{selected} of {len(vars_dict)} selected")

    def _is_mapping_complete(self, pref_vars):
        if not pref_vars:
            return False
        return all(pref_vars[i].get() != "-- Select Column --" for i in range(len(pref_vars)))

    def _refresh_readiness(self):
        has_exch = bool(self.exchanger_file.get())
        has_buddy = bool(self.buddy_file.get())
        exch_ok = has_exch and self._is_mapping_complete(self.exch_pref_vars)
        buddy_ok = has_buddy and self._is_mapping_complete(self.buddy_pref_vars)

        self.nav_status_dots["files"].configure(
            text="●" if (has_exch and has_buddy) else "",
            text_color=TOKENS["status_ready"]
        )
        self.nav_status_dots["exchanger"].configure(
            text="●" if has_exch else "",
            text_color=TOKENS["status_ready"] if exch_ok else TOKENS["status_pending"]
        )
        self.nav_status_dots["buddy"].configure(
            text="●" if has_buddy else "",
            text_color=TOKENS["status_ready"] if buddy_ok else TOKENS["status_pending"]
        )

        if not has_exch and not has_buddy:
            self.readiness_label.configure(
                text="Load Exchanger and Buddy files to begin",
                text_color=TOKENS["text_secondary"]
            )
        elif not has_exch or not has_buddy:
            missing = "Exchanger" if not has_exch else "Buddy"
            self.readiness_label.configure(
                text=f"Waiting for {missing} file under Files & Settings",
                text_color=TOKENS["status_pending"]
            )
        elif not exch_ok or not buddy_ok:
            missing_map = "Exchanger Map" if not exch_ok else "Buddy Map"
            self.readiness_label.configure(
                text=f"Complete required dropdowns in {missing_map}",
                text_color=TOKENS["status_pending"]
            )
        else:
            self.readiness_label.configure(
                text="Ready to match · Both files mapped",
                text_color=TOKENS["status_ready"]
            )

    # --------------------------------------------------------------------------
    # Execution (100% Compatible with Fixed Matcher_V2.py)
    # --------------------------------------------------------------------------
    def run_matching(self):
        exch_path = self.exchanger_file.get()
        buddy_path = self.buddy_file.get()

        if not exch_path or not buddy_path:
            self.select_view("files")
            messagebox.showwarning("Missing Files", "Please select both the Exchanger and Buddy spreadsheets first.")
            return

        exchanger_info_cols = [col for col, var in self.exch_info_vars.items() if var.get()]
        buddy_info_cols = [col for col, var in self.buddy_info_vars.items() if var.get()]

        exchanger_prefs = [self.exch_pref_vars[i].get() for i in range(len(self.exch_pref_vars))]
        buddy_prefs = [self.buddy_pref_vars[i].get() for i in range(len(self.buddy_pref_vars))]

        if "-- Select Column --" in exchanger_prefs:
            self.select_view("exchanger")
            messagebox.showwarning("Incomplete Mapping", "Please map all required columns under Exchanger Map.")
            return
        if "-- Select Column --" in buddy_prefs:
            self.select_view("buddy")
            messagebox.showwarning("Incomplete Mapping", "Please map all required columns under Buddy Map.")
            return

        try:
            f_pts = float(self.fac_pts.get())
            g_pts = float(self.gen_pts.get())
            i_pts = float(self.int_pts.get())
            matching_pts = [f_pts, g_pts, i_pts]
        except ValueError:
            self.select_view("files")
            messagebox.showerror("Invalid Input", "Algorithm weights must be valid numbers.")
            return

        if not self.log_visible:
            self._toggle_log()

        self.log("\nStarting matching run...")
        self.run_btn.configure(state="disabled", text="Matching...")
        self.update()

        try:
            output_dir = os.path.dirname(buddy_path)
            buddy_out = os.path.join(output_dir, "Final_Matchings_Buddy.csv")
            exch_out = os.path.join(output_dir, "Final_Matchings_Exchanger.csv")
            files = [exch_path, buddy_path, buddy_out, exch_out]

            matching_prefs = [2, int(self.lottery_val.get())]

            my_matcher = Matcher(
                files, exchanger_info_cols, exchanger_prefs,
                buddy_info_cols, buddy_prefs, matching_prefs, matching_pts
            )
            my_matcher.match()

            self.log(f"Success. Exported MailMerge CSVs to: {output_dir}")
            messagebox.showinfo(
                "Matching Complete",
                f"All matching CSVs have been saved to:\n{output_dir}"
            )

        except Exception as e:
            self.log(f"ERROR: {str(e)}")
            messagebox.showerror("Matching Error", f"An error occurred:\n{str(e)}")

        finally:
            self.run_btn.configure(state="normal", text="Begin Matching")


if __name__ == "__main__":
    app = MatcherApp()
    app.mainloop()