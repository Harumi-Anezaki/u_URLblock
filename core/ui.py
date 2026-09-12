"""
ui.py

Provides the floating, topmost GUI overlay (Time Keeper) using CustomTkinter.
Displays real-time usage progress bars, countdowns, and security status.
"""

import os
import sys
import json
import datetime
import customtkinter as ctk
import ctypes
from ctypes import wintypes
from typing import Dict, Any, List, Optional
from data_manager import UsageManager, WRITABLE_DIR, save_config, load_config


class OverlayApp:
    """
    Floating topmost dashboard displaying live site usage countdowns, block list status, and security alerts.
    """

    def __init__(self, root: ctk.CTk, manager: UsageManager, config: Dict[str, Any]) -> None:
        """
        Initializes the overlay application window and UI widgets.

        Args:
            root (ctk.CTk): The main CustomTkinter root window.
            manager (UsageManager): The data manager instance for usage tracking.
            config (Dict[str, Any]): Application configuration dictionary.
        """
        self.root: ctk.CTk = root
        self.manager: UsageManager = manager
        self.config: Dict[str, Any] = config
        self.time_limits: Dict[str, int] = config.get("TIME_LIMITS", {})
        self.block_list: List[str] = config.get("BLOCK_LIST", [])
        self.white_list: List[str] = config.get("WHITE_LIST", [])

        self.root.title("Time Keeper")
        self.root.geometry("280x450+50+50")
        self.root.attributes('-topmost', True)
        self.root.protocol("WM_DELETE_WINDOW", self.disable_event)
        self.root.resizable(True, True)
        self.root.minsize(250, 400)

        self.config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
        self.last_config_mtime = os.path.getmtime(self.config_path) if os.path.exists(self.config_path) else 0

        # Status Bar Area (Bottom)
        self.status_var: ctk.StringVar = ctk.StringVar(value="System Running...")
        self.status_frame: ctk.CTkFrame = ctk.CTkFrame(root, height=35, fg_color="#1f538d", corner_radius=0)
        self.status_frame.pack(side='bottom', fill='x')
        self.status_frame.pack_propagate(False)

        self.settings_btn = ctk.CTkButton(
            self.status_frame,
            text="⚙️ Settings",
            width=50,
            height=24,
            fg_color="transparent",
            hover_color="#3b73b5",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.open_settings_editor
        )
        self.settings_btn.pack(side='right', padx=5, pady=5)

        self.status_label: ctk.CTkLabel = ctk.CTkLabel(
            self.status_frame,
            textvariable=self.status_var,
            font=ctk.CTkFont(family="Meiryo UI", size=11, weight="bold"),
            text_color="white"
        )
        self.status_label.pack(side='left', expand=True, padx=(50, 0))

        # Tab Bar Area (Middle-bottom)
        self.tab_frame = ctk.CTkFrame(root, fg_color="transparent")
        self.tab_frame.pack(side='bottom', fill='x', padx=10, pady=(5, 10))
        
        self.current_tab = "Time Limits"
        self.tabs = ["Time Limits", "Block List", "Allow List"]
        self.tab_button = ctk.CTkSegmentedButton(
            self.tab_frame,
            values=self.tabs,
            command=self.on_tab_changed,
            font=ctk.CTkFont(family="Meiryo UI", size=11, weight="bold")
        )
        self.tab_button.pack(fill='x')
        self.tab_button.set(self.current_tab)

        # Content Area (Top)
        self.header_label = ctk.CTkLabel(
            root,
            text="⏳ Today's Usage",
            font=ctk.CTkFont(family="Meiryo UI", size=16, weight="bold")
        )
        self.header_label.pack(side='top', anchor='w', padx=15, pady=(10, 0))

        self.content_frame = ctk.CTkFrame(root, fg_color="transparent")
        self.content_frame.pack(side='top', fill='both', expand=True, padx=10, pady=(5, 0))

        self.time_limit_scroll = ctk.CTkScrollableFrame(self.content_frame, fg_color="transparent")
        self.block_list_scroll = ctk.CTkScrollableFrame(self.content_frame, fg_color="transparent")
        self.white_list_scroll = ctk.CTkScrollableFrame(self.content_frame, fg_color="transparent")

        self.progress_bars: Dict[str, ctk.CTkProgressBar] = {}
        self.time_labels: Dict[str, ctk.CTkLabel] = {}
        self.block_list_widgets: List[ctk.CTkLabel] = []
        self.white_list_widgets: List[ctk.CTkLabel] = []

        self.populate_lists()
        self.on_tab_changed(self.current_tab)

        self.update_gui()

    def on_tab_changed(self, tab_name: str) -> None:
        self.current_tab = tab_name
        self.time_limit_scroll.pack_forget()
        self.block_list_scroll.pack_forget()
        self.white_list_scroll.pack_forget()

        if tab_name == "Time Limits":
            self.header_label.configure(text="⏳ Today's Usage")
            self.time_limit_scroll.pack(fill='both', expand=True)
        elif tab_name == "Block List":
            self.header_label.configure(text=f"🚫 Block List ({len(self.block_list)})")
            self.block_list_scroll.pack(fill='both', expand=True)
        elif tab_name == "Allow List":
            self.header_label.configure(text=f"✅ Allow List ({len(self.white_list)})")
            self.white_list_scroll.pack(fill='both', expand=True)

    def populate_lists(self) -> None:
        for pb in self.progress_bars.values(): pb.master.destroy()
        self.progress_bars.clear()
        self.time_labels.clear()
        for domain in self.time_limits:
            self.create_domain_card(self.time_limit_scroll, domain)

        for w in self.block_list_widgets: w.destroy()
        self.block_list_widgets.clear()
        for item in self.block_list:
            lbl = ctk.CTkLabel(
                self.block_list_scroll,
                text=f"• {item}",
                font=ctk.CTkFont(family="Consolas", size=13)
            )
            lbl.pack(anchor='w', padx=5, pady=3)
            self.block_list_widgets.append(lbl)

        for w in self.white_list_widgets: w.destroy()
        self.white_list_widgets.clear()
        for item in self.white_list:
            lbl = ctk.CTkLabel(
                self.white_list_scroll,
                text=f"✓ {item}",
                font=ctk.CTkFont(family="Consolas", size=13),
                text_color="#198754"
            )
            lbl.pack(anchor='w', padx=5, pady=3)
            self.white_list_widgets.append(lbl)

        # Update header if currently on that tab
        self.on_tab_changed(self.current_tab)

    def open_settings_editor(self):
        try:
            editor_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings_editor.pyw")
            ctypes.windll.shell32.ShellExecuteW(
                None, 
                "open", 
                sys.executable, 
                f'"{editor_path}"', 
                None, 
                1
            )
        except Exception:
            pass

    def create_domain_card(self, parent: Any, domain: str) -> None:
        """
        Creates a visual card with domain label, countdown timer, and progress bar.

        Args:
            parent (Any): The parent widget frame.
            domain (str): The domain name to display.
        """
        card = ctk.CTkFrame(
            parent,
            corner_radius=8,
            fg_color=("white", "#2b2b2b"),
            border_width=1,
            border_color=("gray85", "gray25")
        )
        card.pack(fill='x', pady=5, padx=2)

        top_row = ctk.CTkFrame(card, fg_color="transparent")
        top_row.pack(fill='x', padx=10, pady=(8, 0))

        info_row = ctk.CTkFrame(card, fg_color="transparent", height=18)
        info_row.pack(fill='x', padx=10, pady=(0, 5))
        info_row.pack_propagate(False)

        domain_lbl = ctk.CTkLabel(
            top_row,
            text=domain,
            font=ctk.CTkFont(family="Meiryo UI", size=12, weight="bold"),
            anchor="w"
        )
        domain_lbl.pack(side='left', fill='x', expand=True)

        time_lbl = ctk.CTkLabel(
            top_row,
            text="--:--",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            text_color="gray",
            width=55,
            anchor="e"
        )
        time_lbl.pack(side='right')
        self.time_labels[domain] = time_lbl

        domain_config = self.time_limits.get(domain, {})
        max_sec = domain_config.get("max_seconds", 0) if isinstance(domain_config, dict) else 0
        allow_windows = domain_config.get("allow_windows", []) if isinstance(domain_config, dict) else []
        
        info_texts = []
        if max_sec > 0:
            info_texts.append(f"{max_sec//60}m")
        if allow_windows:
            win_str = ",".join([f"{w.get('start', '')}~{w.get('end', '')}" for w in allow_windows])
            if win_str:
                info_texts.append(win_str)
        
        info_str = " | ".join(info_texts)

        if info_str:
            info_lbl = ctk.CTkLabel(
                info_row,
                text=info_str,
                font=ctk.CTkFont(family="Meiryo UI", size=10),
                text_color="#aaaaaa",
                anchor="w"
            )
            info_lbl.pack(side='left', fill='x', expand=True)

        pb = ctk.CTkProgressBar(card, height=6, corner_radius=3, progress_color="#1f538d")
        pb.pack(fill='x', padx=10, pady=(0, 8))
        pb.set(0)
        self.progress_bars[domain] = pb



    def disable_event(self) -> None:
        """Disables window closing via the close button to ensure persistent monitoring."""
        pass

    def update_gui(self) -> None:
        """
        Periodic GUI update loop. Reloads tracking data from disk and refreshes countdown timers and status.
        """
        if os.path.exists(self.config_path):
            current_mtime = os.path.getmtime(self.config_path)
            if current_mtime > self.last_config_mtime:
                self.last_config_mtime = current_mtime
                self.config = load_config()
                self.time_limits = self.config.get("TIME_LIMITS", {})
                self.block_list = self.config.get("BLOCK_LIST", [])
                self.white_list = self.config.get("WHITE_LIST", [])
                
                self.populate_lists()

        today_str = datetime.date.today().isoformat()
        if self.manager.data["date"] != today_str:
            self.manager.data = {"date": today_str, "usage": {k: 0 for k in self.time_limits}}
            self.manager.save_data()

        self.manager.data = self.manager.load_data()

        for domain, domain_config in self.time_limits.items():
            used = self.manager.get_usage(domain)
            limit = domain_config.get("max_seconds", 0)
            remaining = max(0, limit - used)
            rem_min = remaining // 60
            rem_sec = remaining % 60

            if domain not in self.progress_bars: continue
            pb = self.progress_bars[domain]
            fraction = min(1.0, used / limit) if limit > 0 else 1.0
            pb.set(fraction)

            lbl = self.time_labels[domain]
            if used >= limit:
                lbl.configure(text="Time Up", text_color="#ff4a4a")
                pb.configure(progress_color="#ff4a4a")
            else:
                lbl.configure(text=f"{rem_min:02d}:{rem_sec:02d}", text_color="#ffffff")
                if fraction > 0.8:
                    pb.configure(progress_color="#e6a23c")
                else:
                    pb.configure(progress_color="#1f538d")

        try:
            status_path = os.path.join(WRITABLE_DIR, "status.txt")
            if os.path.exists(status_path):
                with open(status_path, "r", encoding="utf-8") as f:
                    status_text = f.read().strip()
                self.set_status(status_text)
        except BaseException:
            pass

        self.root.after(200, self.update_gui)

    def set_status(self, text: str) -> None:
        """
        Updates the bottom status label and panel color based on the current monitoring state.

        Args:
            text (str): Status text string from the background monitor.
        """
        self.status_var.set(text)
        if "BLOCKED" in text or "TIME UP" in text:
            self.status_frame.configure(fg_color="#ff4a4a")
        elif "Counting" in text:
            self.status_frame.configure(fg_color="#e6a23c")
        elif "Allowed" in text:
            self.status_frame.configure(fg_color="#4caf50")
        else:
            self.status_frame.configure(fg_color="#1f538d")
