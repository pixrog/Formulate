import ctypes
import os
import sys
import json
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk

if os.name == "nt":
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("custom.formulate.gui.1")
from form_engine import normalize_form_url, scan_google_form, run_submissions

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


class FormFillerApp(ctk.CTk):
    
    def __init__(self):
        super().__init__()
        self.title("Formulate")
        self.geometry("950x740")
        
        # Load custom window icon if available
        base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        icon_path = os.path.join(base_path, "app_icon.ico")
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)

        self.question_widgets = []  # Holds UI references per question
        self.stop_requested = False
        self.is_running = False

        self._build_ui()

    def _build_ui(self):
        # --- Top Section: URL & Scan ---
        top_frame = ctk.CTkFrame(self)
        top_frame.pack(fill="x", padx=15, pady=(15, 8))

        ctk.CTkLabel(top_frame, text="Google Form URL:", font=("Arial", 13, "bold")).grid(
            row=0, column=0, padx=10, pady=10, sticky="w"
        )
        self.url_entry = ctk.CTkEntry(
            top_frame, placeholder_text="Paste /edit or /viewform link here...", width=520
        )
        self.url_entry.grid(row=0, column=1, padx=5, pady=10, sticky="ew")
        self.url_entry.bind("<FocusOut>", self._auto_clean_url)

        self.scan_btn = ctk.CTkButton(
            top_frame, text="Auto-Scan Form", command=self.start_scan_thread, width=140
        )
        self.scan_btn.grid(row=0, column=2, padx=10, pady=10)

        top_frame.columnconfigure(1, weight=1)

        # --- Preset & Manual Add Controls ---
        toolbar_frame = ctk.CTkFrame(self, fg_color="transparent")
        toolbar_frame.pack(fill="x", padx=15, pady=4)

        ctk.CTkButton(
            toolbar_frame, text="+ Add Question Manually", width=160, command=self.add_empty_question
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            toolbar_frame, text="Save Preset (JSON)", width=140, fg_color="#2b7a78", command=self.save_preset
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            toolbar_frame, text="Load Preset (JSON)", width=140, fg_color="#3aafa9", command=self.load_preset
        ).pack(side="left", padx=4)

        # --- Middle Section: Scrollable Questions & Response Pools ---
        self.scroll_frame = ctk.CTkScrollableFrame(
            self, label_text="Detected Questions & Response Pools (One response per line)"
        )
        self.scroll_frame.pack(fill="both", expand=True, padx=15, pady=8)

        # --- Bottom Section: Run Controls & Logs ---
        bottom_frame = ctk.CTkFrame(self)
        bottom_frame.pack(fill="x", padx=15, pady=(4, 15))

        controls_row = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        controls_row.pack(fill="x", padx=10, pady=8)

        ctk.CTkLabel(controls_row, text="Submissions Count:").pack(side="left", padx=(0, 6))
        self.count_entry = ctk.CTkEntry(controls_row, width=70)
        self.count_entry.insert(0, "10")
        self.count_entry.pack(side="left", padx=(0, 15))

        self.headless_var = ctk.BooleanVar(value=False)
        self.headless_check = ctk.CTkCheckBox(
            controls_row, text="Headless Mode (Hide Browser)", variable=self.headless_var
        )
        self.headless_check.pack(side="left", padx=(0, 20))

        self.start_btn = ctk.CTkButton(
            controls_row, text="▶ Start Submissions", fg_color="#2e7d32", hover_color="#1b5e20",
            command=self.start_run_thread
        )
        self.start_btn.pack(side="left", padx=6)

        self.stop_btn = ctk.CTkButton(
            controls_row, text="■ Stop", fg_color="#c62828", hover_color="#8e0000",
            state="disabled", command=self.request_stop
        )
        self.stop_btn.pack(side="left", padx=6)

        self.progress_label = ctk.CTkLabel(controls_row, text="Progress: 0 / 0")
        self.progress_label.pack(side="right", padx=10)

        self.log_box = ctk.CTkTextbox(bottom_frame, height=110, state="disabled")
        self.log_box.pack(fill="x", padx=10, pady=(0, 10))

    def _auto_clean_url(self, _event=None):
        raw = self.url_entry.get().strip()
        if raw:
            cleaned = normalize_form_url(raw)
            self.url_entry.delete(0, tk.END)
            self.url_entry.insert(0, cleaned)

    def log(self, message: str):
        def _append():
            self.log_box.configure(state="normal")
            self.log_box.insert(tk.END, message + "\n")
            self.log_box.see(tk.END)
            self.log_box.configure(state="disabled")
        self.after(0, _append)

    def update_progress(self, current: int, total: int):
        self.after(0, lambda: self.progress_label.configure(text=f"Progress: {current} / {total}"))

    def clear_questions(self):
        for item in self.question_widgets:
            item["frame"].destroy()
        self.question_widgets.clear()

    def add_question_card(self, q_data: dict):
        card = ctk.CTkFrame(self.scroll_frame, border_width=1)
        card.pack(fill="x", padx=6, pady=6)

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=8, pady=(6, 2))

        ctk.CTkLabel(header, text="Page:").pack(side="left", padx=(0, 4))
        page_entry = ctk.CTkEntry(header, width=45)
        page_entry.insert(0, str(q_data.get("page", 1)))
        page_entry.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(header, text="Type:").pack(side="left", padx=(0, 4))
        type_menu = ctk.CTkOptionMenu(header, values=["radio", "checkbox", "dropdown", "text"], width=115)
        type_menu.set(q_data.get("type", "radio"))
        type_menu.pack(side="left", padx=(0, 10))

        title_entry = ctk.CTkEntry(header, placeholder_text="Exact Question Title")
        title_entry.insert(0, q_data.get("title", ""))
        title_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        def remove_self():
            card.destroy()
            self.question_widgets.remove(entry_dict)

        ctk.CTkButton(
            header, text="✕", width=32, fg_color="#757575", hover_color="#424242", command=remove_self
        ).pack(side="right")

        # Response Pool Textbox (one option/answer per line)
        pool_box = ctk.CTkTextbox(card, height=75)
        pool_box.pack(fill="x", padx=8, pady=(2, 8))
        pool_lines = "\n".join(q_data.get("pool", []))
        pool_box.insert("1.0", pool_lines)

        entry_dict = {
            "frame": card,
            "page_entry": page_entry,
            "type_menu": type_menu,
            "title_entry": title_entry,
            "pool_box": pool_box,
        }
        self.question_widgets.append(entry_dict)

    def add_empty_question(self):
        self.add_question_card({
            "page": 1,
            "type": "text",
            "title": "New Question",
            "pool": ["Sample answer 1", "Sample answer 2"],
        })

    def collect_config(self) -> list[dict]:
        configs = []
        for item in self.question_widgets:
            try:
                p_num = int(item["page_entry"].get().strip())
            except ValueError:
                p_num = 1
            raw_pool = item["pool_box"].get("1.0", tk.END).splitlines()
            pool = [line.strip() for line in raw_pool if line.strip()]
            configs.append({
                "page": p_num,
                "type": item["type_menu"].get(),
                "title": item["title_entry"].get().strip(),
                "pool": pool,
            })
        return configs

    def save_preset(self):
        self._auto_clean_url()
        data = {
            "url": self.url_entry.get().strip(),
            "count": self.count_entry.get().strip(),
            "headless": self.headless_var.get(),
            "questions": self.collect_config(),
        }
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("JSON files", "*.json")]
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self.log(f"Saved preset to {path}")

    def load_preset(self):
        path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if not path:
            return
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, data.get("url", ""))
        self.count_entry.delete(0, tk.END)
        self.count_entry.insert(0, str(data.get("count", 10)))
        self.headless_var.set(bool(data.get("headless", False)))

        self.clear_questions()
        for q in data.get("questions", []):
            self.add_question_card(q)
        self.log(f"Loaded preset from {path}")

    def start_scan_thread(self):
        self._auto_clean_url()
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Please paste a Google Form URL first.")
            return

        is_headless = self.headless_var.get()
        self.scan_btn.configure(state="disabled", text="Scanning...")
        threading.Thread(
            target=self._scan_worker, args=(url, is_headless), daemon=True
        ).start()

    def _scan_worker(self, url: str, is_headless: bool):
        try:
            questions = scan_google_form(
                url, headless=is_headless, log_callback=self.log
            )
            def _populate():
                self.clear_questions()
                for q in questions:
                    self.add_question_card(q)
            self.after(0, _populate)
        except Exception as exc:
            self.log(f"Scan error: {exc}")
        finally:
            self.after(0, lambda: self.scan_btn.configure(state="normal", text="Auto-Scan Form"))

    def start_run_thread(self):
        if self.is_running:
            return
        self._auto_clean_url()
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Please enter a Google Form URL.")
            return

        try:
            target = int(self.count_entry.get().strip())
            if target < 1:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Invalid Count", "Enter a valid number of submissions (1 or more).")
            return

        configs = self.collect_config()
        is_headless = self.headless_var.get()
        self.stop_requested = False
        self.is_running = True
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.update_progress(0, target)
        threading.Thread(
            target=self._run_worker,
            args=(url, target, configs, is_headless),
            daemon=True,
        ).start()

    def _run_worker(
        self, url: str, target: int, configs: list[dict], is_headless: bool
    ):
        try:
            run_submissions(
                raw_url=url,
                target_count=target,
                questions_config=configs,
                stop_flag_fn=lambda: self.stop_requested,
                headless=is_headless,
                log_callback=self.log,
                progress_callback=self.update_progress,
            )
        finally:
            self.is_running = False
            self.after(0, lambda: self.start_btn.configure(state="normal"))
            self.after(0, lambda: self.stop_btn.configure(state="disabled"))

    def request_stop(self):
        self.stop_requested = True
        self.log("Stop requested... finishing current action safely.")


if __name__ == "__main__":
    app = FormFillerApp()
    app.mainloop()
