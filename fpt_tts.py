"""
FPT.AI Text-to-Speech Tool
A modern GUI application for converting text to speech using FPT.AI API.
Uses Windows Media Player COM for audio playback (no extra dependencies needed).
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import requests
import threading
import os
import time
import json
import tempfile
import webbrowser
import subprocess
from pathlib import Path

# Windows-specific audio playback via winmm
import ctypes

winmm = ctypes.windll.winmm


def mci_send(command: str) -> str:
    """Send MCI command for audio playback."""
    buf = ctypes.create_unicode_buffer(256)
    err = winmm.mciSendStringW(command, buf, 255, 0)
    return buf.value


# ─── Configuration ───────────────────────────────────────────────────────────

API_URL = "https://api.fpt.ai/hmi/tts/v5"
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

VOICES = {
    "Ban Mai (Nữ - Bắc)": "banmai",
    "Lan Nhi (Nữ - Nam)": "lannhi",
    "Lê Minh (Nam - Bắc)": "leminh",
    "Mỹ An (Nữ - Trung)": "myan",
    "Thu Minh (Nữ - Bắc)": "thuminh",
    "Gia Huy (Nam - Trung)": "giahuy",
    "Linh San (Nữ - Nam)": "linhsan",
    "Minh Quang (Nam - Nam)": "minhquang",
    "Ngọc Lam (Nữ - Trung)": "ngoclam",
}

SPEEDS = {
    "Nhanh nhất (+3)": "3",
    "Nhanh (+2)": "2",
    "Hơi nhanh (+1)": "1",
    "Bình thường (0)": "0",
    "Hơi chậm (-1)": "-1",
    "Chậm (-2)": "-2",
    "Chậm nhất (-3)": "-3",
}

# ─── Color Theme ─────────────────────────────────────────────────────────────

COLORS = {
    "bg_dark": "#0f0f1a",
    "bg_card": "#1a1a2e",
    "bg_input": "#16213e",
    "bg_hover": "#1f2b47",
    "accent": "#e94560",
    "accent_hover": "#ff6b81",
    "accent2": "#0f3460",
    "text": "#eaeaea",
    "text_dim": "#8892b0",
    "text_muted": "#5a6480",
    "success": "#00d68f",
    "warning": "#ffaa00",
    "border": "#2a2a4a",
    "highlight": "#533483",
}


def load_config():
    """Load saved configuration."""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_config(config):
    """Save configuration to file."""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class AudioPlayer:
    """Simple audio player using Windows MCI commands."""

    def __init__(self):
        self.is_loaded = False
        self.is_playing = False
        self.is_paused = False
        self._alias = "fpt_audio"

    def load(self, filepath):
        """Load an audio file."""
        self.stop()
        filepath = filepath.replace("/", "\\")
        mci_send(f'open "{filepath}" alias {self._alias}')
        self.is_loaded = True

    def play(self):
        """Play the loaded audio."""
        if self.is_loaded:
            if self.is_paused:
                mci_send(f"resume {self._alias}")
            else:
                mci_send(f"play {self._alias}")
            self.is_playing = True
            self.is_paused = False

    def pause(self):
        """Pause playback."""
        if self.is_playing:
            mci_send(f"pause {self._alias}")
            self.is_paused = True
            self.is_playing = False

    def stop(self):
        """Stop and close playback."""
        mci_send(f"stop {self._alias}")
        mci_send(f"close {self._alias}")
        self.is_loaded = False
        self.is_playing = False
        self.is_paused = False

    def get_status(self):
        """Check if still playing."""
        result = mci_send(f"status {self._alias} mode")
        return result


class FPTVoiceApp:
    def __init__(self, root):
        self.root = root
        self.root.title("FPT.AI Voice Tool")
        self.root.geometry("950x850")
        self.root.minsize(900, 800)
        self.root.configure(bg=COLORS["bg_dark"])

        self.player = AudioPlayer()
        self.current_audio_path = None
        self.current_async_url = None
        self.config = load_config()
        self.api_keys = []  # List of API keys

        self._setup_styles()
        self._build_ui()
        self._load_saved_values()

        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_styles(self):
        """Configure ttk styles for modern look."""
        self.style = ttk.Style()
        self.style.theme_use("clam")

        self.style.configure(".", background=COLORS["bg_dark"], foreground=COLORS["text"])

        self.style.configure("Card.TFrame", background=COLORS["bg_card"])
        self.style.configure("Dark.TFrame", background=COLORS["bg_dark"])

        self.style.configure(
            "Title.TLabel",
            background=COLORS["bg_dark"],
            foreground=COLORS["accent"],
            font=("Segoe UI", 22, "bold"),
        )
        self.style.configure(
            "Subtitle.TLabel",
            background=COLORS["bg_dark"],
            foreground=COLORS["text_dim"],
            font=("Segoe UI", 10),
        )
        self.style.configure(
            "CardTitle.TLabel",
            background=COLORS["bg_card"],
            foreground=COLORS["text"],
            font=("Segoe UI", 11, "bold"),
        )
        self.style.configure(
            "CardText.TLabel",
            background=COLORS["bg_card"],
            foreground=COLORS["text_dim"],
            font=("Segoe UI", 9),
        )
        self.style.configure(
            "Status.TLabel",
            background=COLORS["bg_dark"],
            foreground=COLORS["text_dim"],
            font=("Segoe UI", 9),
        )

        self.style.configure(
            "Custom.TCombobox",
            fieldbackground=COLORS["bg_input"],
            background=COLORS["bg_input"],
            foreground=COLORS["text"],
            arrowcolor=COLORS["accent"],
            borderwidth=0,
        )
        self.style.map(
            "Custom.TCombobox",
            fieldbackground=[("readonly", COLORS["bg_input"])],
            selectbackground=[("readonly", COLORS["bg_input"])],
            selectforeground=[("readonly", COLORS["text"])],
        )

        self.style.configure(
            "Custom.Horizontal.TProgressbar",
            background=COLORS["accent"],
            troughcolor=COLORS["bg_card"],
            borderwidth=0,
            lightcolor=COLORS["accent"],
            darkcolor=COLORS["accent"],
        )

    def _build_ui(self):
        """Build the main user interface with tabs."""
        main_frame = tk.Frame(self.root, bg=COLORS["bg_dark"])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)

        # ── Header ──
        header_frame = tk.Frame(main_frame, bg=COLORS["bg_dark"])
        header_frame.pack(fill=tk.X, pady=(0, 10))

        title_label = ttk.Label(header_frame, text="🔊 FPT.AI Voice Tool", style="Title.TLabel")
        title_label.pack(side=tk.LEFT)

        subtitle = ttk.Label(
            header_frame, text="TTS • STT • Audio Extractor", style="Subtitle.TLabel"
        )
        subtitle.pack(side=tk.LEFT, padx=(10, 0), pady=(8, 0))

        # ── API Keys Section (shared across tabs) ──
        api_frame = self._create_card(main_frame, "🔑 API Keys — mỗi key = 1 luồng song song")

        api_input_row = tk.Frame(api_frame, bg=COLORS["bg_card"])
        api_input_row.pack(fill=tk.X, padx=15, pady=(0, 6))

        self.api_key_var = tk.StringVar()
        self.api_entry = tk.Entry(
            api_input_row, textvariable=self.api_key_var,
            font=("Consolas", 10), bg=COLORS["bg_input"],
            fg=COLORS["text"], insertbackground=COLORS["accent"], relief=tk.FLAT,
        )
        self.api_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5, padx=(0, 6))
        self.api_entry.bind("<Return>", lambda e: self._add_api_key())

        add_key_btn = tk.Button(
            api_input_row, text="➕ Thêm", font=("Segoe UI", 9, "bold"),
            bg=COLORS["success"], fg="white", relief=tk.FLAT, cursor="hand2",
            command=self._add_api_key, padx=10, pady=3,
        )
        add_key_btn.pack(side=tk.LEFT, padx=(0, 4))

        remove_key_btn = tk.Button(
            api_input_row, text="🗑 Xóa", font=("Segoe UI", 9),
            bg=COLORS["accent"], fg="white", relief=tk.FLAT, cursor="hand2",
            command=self._remove_api_key, padx=10, pady=3,
        )
        remove_key_btn.pack(side=tk.LEFT)

        api_list_frame = tk.Frame(api_frame, bg=COLORS["bg_card"])
        api_list_frame.pack(fill=tk.X, padx=15, pady=(0, 4))

        self.api_keys_listbox = tk.Listbox(
            api_list_frame, font=("Consolas", 9), bg=COLORS["bg_input"],
            fg=COLORS["text_dim"], relief=tk.FLAT, height=2,
            selectbackground=COLORS["highlight"], selectforeground=COLORS["text"],
            activestyle="none", borderwidth=0,
        )
        self.api_keys_listbox.pack(fill=tk.X)

        self.key_count_label = ttk.Label(
            api_frame, text="0 keys", style="CardText.TLabel"
        )
        self.key_count_label.pack(anchor=tk.W, padx=15, pady=(0, 6))

        # ── Notebook (Tabs) ──
        self.style.configure("Tab.TNotebook", background=COLORS["bg_dark"], borderwidth=0)
        self.style.configure("Tab.TNotebook.Tab",
            background=COLORS["bg_card"], foreground=COLORS["text_dim"],
            font=("Segoe UI", 10, "bold"), padding=[15, 6],
        )
        self.style.map("Tab.TNotebook.Tab",
            background=[("selected", COLORS["accent2"])],
            foreground=[("selected", COLORS["text"])],
        )

        self.notebook = ttk.Notebook(main_frame, style="Tab.TNotebook")
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        # Tab 1: Text-to-Speech
        tts_tab = tk.Frame(self.notebook, bg=COLORS["bg_dark"])
        self.notebook.add(tts_tab, text="  🔊 Text to Speech  ")
        self._build_tts_tab(tts_tab)

        # Tab 2: Speech-to-Text
        stt_tab = tk.Frame(self.notebook, bg=COLORS["bg_dark"])
        self.notebook.add(stt_tab, text="  🎙 Speech to Text  ")
        self._build_stt_tab(stt_tab)

        # Tab 3: Audio Extractor
        extract_tab = tk.Frame(self.notebook, bg=COLORS["bg_dark"])
        self.notebook.add(extract_tab, text="  🎬 Audio Extractor  ")
        self._build_extract_tab(extract_tab)

        # ── Status Bar (shared) ──
        status_frame = tk.Frame(main_frame, bg=COLORS["bg_dark"])
        status_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=(5, 0))

        self.status_var = tk.StringVar(value="Sẵn sàng")
        self.status_label = ttk.Label(
            status_frame, textvariable=self.status_var, style="Status.TLabel"
        )
        self.status_label.pack(side=tk.LEFT)

        # Progress Bar
        self.progress = ttk.Progressbar(
            main_frame, style="Custom.Horizontal.TProgressbar",
            mode="indeterminate", length=200,
        )

    def _build_tts_tab(self, parent):
        """Build the Text-to-Speech tab content."""
        # ── Settings Row ──
        settings_frame = tk.Frame(parent, bg=COLORS["bg_dark"])
        settings_frame.pack(fill=tk.X, pady=(8, 8))
        settings_frame.columnconfigure(0, weight=2)
        settings_frame.columnconfigure(1, weight=1)
        settings_frame.columnconfigure(2, weight=1)

        voice_card = self._create_card(settings_frame, "🎙 Giọng đọc", grid=(0, 0), padx=(0, 5))
        voice_inner = tk.Frame(voice_card, bg=COLORS["bg_card"])
        voice_inner.pack(fill=tk.X, padx=15, pady=(0, 12))

        self.voice_var = tk.StringVar(value="Ban Mai (Nữ - Bắc)")
        self.voice_combo = ttk.Combobox(
            voice_inner, textvariable=self.voice_var,
            values=list(VOICES.keys()), state="readonly",
            style="Custom.TCombobox", font=("Segoe UI", 10),
        )
        self.voice_combo.pack(fill=tk.X, ipady=4)

        speed_card = self._create_card(settings_frame, "⚡ Tốc độ", grid=(0, 1), padx=(5, 5))
        speed_inner = tk.Frame(speed_card, bg=COLORS["bg_card"])
        speed_inner.pack(fill=tk.X, padx=15, pady=(0, 12))

        self.speed_var = tk.StringVar(value="Bình thường (0)")
        self.speed_combo = ttk.Combobox(
            speed_inner, textvariable=self.speed_var,
            values=list(SPEEDS.keys()), state="readonly",
            style="Custom.TCombobox", font=("Segoe UI", 10),
        )
        self.speed_combo.pack(fill=tk.X, ipady=4)

        format_card = self._create_card(settings_frame, "📁 Định dạng", grid=(0, 2), padx=(5, 0))
        format_inner = tk.Frame(format_card, bg=COLORS["bg_card"])
        format_inner.pack(fill=tk.X, padx=15, pady=(0, 12))

        self.format_var = tk.StringVar(value="mp3")
        self.format_combo = ttk.Combobox(
            format_inner, textvariable=self.format_var,
            values=["mp3", "wav"], state="readonly",
            style="Custom.TCombobox", font=("Segoe UI", 10),
        )
        self.format_combo.pack(fill=tk.X, ipady=4)

        # ── Text Input ──
        text_card = self._create_card(parent, "📝 Nội dung văn bản")
        text_inner = tk.Frame(text_card, bg=COLORS["bg_card"])
        text_inner.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 5))

        self.text_input = scrolledtext.ScrolledText(
            text_inner, font=("Segoe UI", 11), bg=COLORS["bg_input"],
            fg=COLORS["text"], insertbackground=COLORS["accent"],
            relief=tk.FLAT, wrap=tk.WORD, height=6,
            selectbackground=COLORS["highlight"], selectforeground=COLORS["text"],
        )
        self.text_input.pack(fill=tk.BOTH, expand=True)
        self.text_input.bind("<KeyRelease>", self._update_char_count)

        count_frame = tk.Frame(text_card, bg=COLORS["bg_card"])
        count_frame.pack(fill=tk.X, padx=15, pady=(0, 8))
        self.char_count_label = ttk.Label(
            count_frame, text="0 / 5.000 ký tự", style="CardText.TLabel"
        )
        self.char_count_label.pack(side=tk.RIGHT)

        # ── Action Buttons ──
        btn_frame = tk.Frame(parent, bg=COLORS["bg_dark"])
        btn_frame.pack(fill=tk.X, pady=(5, 5))

        self.convert_btn = tk.Button(
            btn_frame, text="🚀  Chuyển đổi", font=("Segoe UI", 12, "bold"),
            bg=COLORS["accent"], fg="white", relief=tk.FLAT, cursor="hand2",
            command=self._convert_text, padx=25, pady=8,
            activebackground=COLORS["accent_hover"], activeforeground="white",
        )
        self.convert_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.play_btn = tk.Button(
            btn_frame, text="▶  Phát", font=("Segoe UI", 11),
            bg=COLORS["accent2"], fg=COLORS["text"], relief=tk.FLAT,
            cursor="hand2", command=self._play_audio, padx=18, pady=8,
            state=tk.DISABLED, activebackground=COLORS["bg_hover"],
        )
        self.play_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.stop_btn = tk.Button(
            btn_frame, text="⏹  Dừng", font=("Segoe UI", 11),
            bg=COLORS["bg_card"], fg=COLORS["text"], relief=tk.FLAT,
            cursor="hand2", command=self._stop_audio, padx=18, pady=8,
            state=tk.DISABLED, activebackground=COLORS["bg_hover"],
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.save_btn = tk.Button(
            btn_frame, text="💾  Lưu file", font=("Segoe UI", 11),
            bg=COLORS["bg_card"], fg=COLORS["text"], relief=tk.FLAT,
            cursor="hand2", command=self._save_audio, padx=18, pady=8,
            state=tk.DISABLED, activebackground=COLORS["bg_hover"],
        )
        self.save_btn.pack(side=tk.RIGHT)

        # ── History Panel ──
        history_card = self._create_card(parent, "📋 Lịch sử chuyển đổi")
        history_inner = tk.Frame(history_card, bg=COLORS["bg_card"])
        history_inner.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))

        self.history_list = tk.Listbox(
            history_inner, font=("Segoe UI", 9), bg=COLORS["bg_input"],
            fg=COLORS["text_dim"], relief=tk.FLAT, height=3,
            selectbackground=COLORS["highlight"], selectforeground=COLORS["text"],
            activestyle="none", borderwidth=0,
        )
        self.history_list.pack(fill=tk.BOTH, expand=True)
        self.history_list.bind("<Double-Button-1>", self._on_history_double_click)
        self.history_data = []

    def _build_stt_tab(self, parent):
        """Build the Speech-to-Text tab content."""
        # ── File Selection ──
        file_card = self._create_card(parent, "🎵 Chọn file âm thanh")
        file_inner = tk.Frame(file_card, bg=COLORS["bg_card"])
        file_inner.pack(fill=tk.X, padx=15, pady=(0, 12))

        self.stt_file_var = tk.StringVar(value="Chưa chọn file...")
        stt_file_label = tk.Entry(
            file_inner, textvariable=self.stt_file_var,
            font=("Consolas", 10), bg=COLORS["bg_input"],
            fg=COLORS["text_dim"], relief=tk.FLAT, state="readonly",
            readonlybackground=COLORS["bg_input"],
        )
        stt_file_label.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5, padx=(0, 6))

        stt_browse_btn = tk.Button(
            file_inner, text="📂 Duyệt...", font=("Segoe UI", 9, "bold"),
            bg=COLORS["accent2"], fg=COLORS["text"], relief=tk.FLAT,
            cursor="hand2", command=self._browse_stt_file, padx=10, pady=3,
        )
        stt_browse_btn.pack(side=tk.LEFT)

        # ── Convert Button ──
        stt_btn_frame = tk.Frame(parent, bg=COLORS["bg_dark"])
        stt_btn_frame.pack(fill=tk.X, pady=(8, 8))

        self.stt_convert_btn = tk.Button(
            stt_btn_frame, text="🎙  Nhận dạng giọng nói", font=("Segoe UI", 12, "bold"),
            bg=COLORS["accent"], fg="white", relief=tk.FLAT, cursor="hand2",
            command=self._convert_stt, padx=25, pady=8,
            activebackground=COLORS["accent_hover"], activeforeground="white",
        )
        self.stt_convert_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.stt_copy_btn = tk.Button(
            stt_btn_frame, text="📋  Copy text", font=("Segoe UI", 11),
            bg=COLORS["bg_card"], fg=COLORS["text"], relief=tk.FLAT,
            cursor="hand2", command=self._copy_stt_result, padx=18, pady=8,
            state=tk.DISABLED, activebackground=COLORS["bg_hover"],
        )
        self.stt_copy_btn.pack(side=tk.LEFT)

        # ── Result Output ──
        result_card = self._create_card(parent, "📝 Kết quả nhận dạng")
        result_inner = tk.Frame(result_card, bg=COLORS["bg_card"])
        result_inner.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))

        self.stt_result = scrolledtext.ScrolledText(
            result_inner, font=("Segoe UI", 12), bg=COLORS["bg_input"],
            fg=COLORS["text"], insertbackground=COLORS["accent"],
            relief=tk.FLAT, wrap=tk.WORD, height=10,
            selectbackground=COLORS["highlight"], selectforeground=COLORS["text"],
        )
        self.stt_result.pack(fill=tk.BOTH, expand=True)
        self.stt_result.insert("1.0", "Kết quả sẽ hiển thị ở đây...")
        self.stt_result.configure(state=tk.DISABLED)

    def _build_extract_tab(self, parent):
        """Build the Audio Extractor tab content."""
        # ── Video File Selection ──
        video_card = self._create_card(parent, "🎬 Chọn file video")
        video_inner = tk.Frame(video_card, bg=COLORS["bg_card"])
        video_inner.pack(fill=tk.X, padx=15, pady=(0, 12))

        self.extract_file_var = tk.StringVar(value="Chưa chọn file...")
        extract_file_label = tk.Entry(
            video_inner, textvariable=self.extract_file_var,
            font=("Consolas", 10), bg=COLORS["bg_input"],
            fg=COLORS["text_dim"], relief=tk.FLAT, state="readonly",
            readonlybackground=COLORS["bg_input"],
        )
        extract_file_label.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5, padx=(0, 6))

        extract_browse_btn = tk.Button(
            video_inner, text="📂 Duyệt...", font=("Segoe UI", 9, "bold"),
            bg=COLORS["accent2"], fg=COLORS["text"], relief=tk.FLAT,
            cursor="hand2", command=self._browse_extract_file, padx=10, pady=3,
        )
        extract_browse_btn.pack(side=tk.LEFT)

        # ── Output format ──
        fmt_card = self._create_card(parent, "🎵 Định dạng xuất")
        fmt_inner = tk.Frame(fmt_card, bg=COLORS["bg_card"])
        fmt_inner.pack(fill=tk.X, padx=15, pady=(0, 12))

        self.extract_fmt_var = tk.StringVar(value="mp3")
        for fmt_val in ["mp3", "wav", "aac", "flac"]:
            rb = tk.Radiobutton(
                fmt_inner, text=fmt_val.upper(), variable=self.extract_fmt_var,
                value=fmt_val, font=("Segoe UI", 10), bg=COLORS["bg_card"],
                fg=COLORS["text"], selectcolor=COLORS["bg_input"],
                activebackground=COLORS["bg_card"], activeforeground=COLORS["text"],
                indicatoron=0, padx=15, pady=5, relief=tk.FLAT,
                cursor="hand2", borderwidth=0,
            )
            rb.pack(side=tk.LEFT, padx=(0, 5))

        # ── Extract Button ──
        extract_btn_frame = tk.Frame(parent, bg=COLORS["bg_dark"])
        extract_btn_frame.pack(fill=tk.X, pady=(8, 8))

        self.extract_btn = tk.Button(
            extract_btn_frame, text="🎵  Tách audio", font=("Segoe UI", 12, "bold"),
            bg=COLORS["accent"], fg="white", relief=tk.FLAT, cursor="hand2",
            command=self._extract_audio, padx=25, pady=8,
            activebackground=COLORS["accent_hover"], activeforeground="white",
        )
        self.extract_btn.pack(side=tk.LEFT)

        # ── Info/Log ──
        info_card = self._create_card(parent, "📝 Thông tin")
        info_inner = tk.Frame(info_card, bg=COLORS["bg_card"])
        info_inner.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))

        self.extract_log = scrolledtext.ScrolledText(
            info_inner, font=("Consolas", 9), bg=COLORS["bg_input"],
            fg=COLORS["text_dim"], relief=tk.FLAT, wrap=tk.WORD, height=6,
            state=tk.DISABLED,
        )
        self.extract_log.pack(fill=tk.BOTH, expand=True)

    def _create_card(self, parent, title, grid=None, padx=0):
        """Create a styled card frame with a title."""
        card = tk.Frame(
            parent,
            bg=COLORS["bg_card"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )

        if grid:
            row, col = grid
            card.grid(row=row, column=col, sticky="nsew", padx=padx, pady=5)
        else:
            card.pack(fill=tk.X, pady=5)

        title_label = ttk.Label(card, text=title, style="CardTitle.TLabel")
        title_label.pack(anchor=tk.W, padx=15, pady=(10, 8))

        return card

    def _load_saved_values(self):
        """Load previously saved configuration values."""
        # Load API keys list
        if "api_keys" in self.config:
            for key in self.config["api_keys"]:
                if key and key not in self.api_keys:
                    self.api_keys.append(key)
        elif "api_key" in self.config and self.config["api_key"]:
            # Migrate from old single-key config
            self.api_keys.append(self.config["api_key"])
        self._refresh_key_listbox()
        if "voice" in self.config:
            self.voice_var.set(self.config["voice"])
        if "speed" in self.config:
            self.speed_var.set(self.config["speed"])
        if "format" in self.config:
            self.format_var.set(self.config["format"])

    def _save_current_config(self):
        """Save current configuration."""
        self.config["api_keys"] = self.api_keys[:]
        self.config["voice"] = self.voice_var.get()
        self.config["speed"] = self.speed_var.get()
        self.config["format"] = self.format_var.get()
        save_config(self.config)

    def _add_api_key(self):
        """Add a new API key to the list."""
        key = self.api_key_var.get().strip()
        if not key:
            return
        if key in self.api_keys:
            messagebox.showinfo("Trùng", "Key này đã có trong danh sách.")
            return
        self.api_keys.append(key)
        self.api_key_var.set("")
        self._refresh_key_listbox()
        self._save_current_config()

    def _remove_api_key(self):
        """Remove the selected API key."""
        selection = self.api_keys_listbox.curselection()
        if not selection:
            messagebox.showinfo("Chọn key", "Hãy chọn key cần xóa trong danh sách.")
            return
        idx = selection[0]
        self.api_keys.pop(idx)
        self._refresh_key_listbox()
        self._save_current_config()

    def _refresh_key_listbox(self):
        """Refresh the API keys listbox display."""
        self.api_keys_listbox.delete(0, tk.END)
        for i, key in enumerate(self.api_keys):
            masked = key[:8] + "..." + key[-4:] if len(key) > 16 else key[:4] + "..."
            self.api_keys_listbox.insert(tk.END, f"  Key {i+1}: {masked}")
        count = len(self.api_keys)
        if count == 0:
            self.key_count_label.configure(text="0 keys — hãy thêm ít nhất 1 API key")
        elif count == 1:
            self.key_count_label.configure(text="1 key — chế độ tuần tự")
        else:
            self.key_count_label.configure(text=f"{count} keys — {count} luồng song song")

    def _update_char_count(self, event=None):
        """Update the character count display."""
        text = self.text_input.get("1.0", tk.END).strip()
        count = len(text)
        color = COLORS["text_dim"] if count <= 5000 else COLORS["accent"]
        self.char_count_label.configure(foreground=color)
        self.char_count_label.configure(text=f"{count:,} / 5.000 ký tự".replace(",", "."))

    def _set_status(self, message, color=None):
        """Update the status bar."""
        self.status_var.set(message)
        if color:
            self.status_label.configure(foreground=color)
        else:
            self.status_label.configure(foreground=COLORS["text_dim"])

    def _show_progress(self, show=True):
        """Show or hide the progress bar."""
        if show:
            self.progress.pack(fill=tk.X, pady=(5, 0))
            self.progress.start(15)
        else:
            self.progress.stop()
            self.progress.pack_forget()

    def _convert_text(self):
        """Start the text-to-speech conversion."""
        if not self.api_keys:
            messagebox.showwarning("Thiếu API Key", "Vui lòng thêm ít nhất 1 API Key từ console.fpt.ai")
            return

        text = self.text_input.get("1.0", tk.END).strip()
        if len(text) < 3:
            messagebox.showwarning("Văn bản quá ngắn", "Nội dung phải có ít nhất 3 ký tự.")
            return
        if len(text) > 5000:
            messagebox.showwarning(
                "Văn bản quá dài", "Nội dung tối đa 5.000 ký tự mỗi lần chuyển đổi."
            )
            return

        self._save_current_config()

        self.convert_btn.configure(state=tk.DISABLED, text="⏳  Đang xử lý...")
        self.play_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.DISABLED)
        self.save_btn.configure(state=tk.DISABLED)
        self._show_progress(True)
        num_keys = len(self.api_keys)
        self._set_status(f"Đang xử lý ({num_keys} luồng)...", COLORS["warning"])

        thread = threading.Thread(target=self._do_convert, args=(self.api_keys[:], text), daemon=True)
        thread.start()

    @staticmethod
    def _split_text_chunks(text, max_len=80):
        """Split text into chunks of ≤max_len characters at sentence/word boundaries."""
        chunks = []
        # Sentence-ending punctuation for Vietnamese
        sentence_ends = {'.', '!', '?', ';', ',', ':', '…'}

        while text:
            text = text.strip()
            if not text:
                break
            if len(text) <= max_len:
                chunks.append(text)
                break

            # Try to find a sentence boundary within max_len
            best_cut = -1
            for i in range(min(max_len, len(text)) - 1, -1, -1):
                if text[i] in sentence_ends:
                    best_cut = i + 1
                    break

            # If no sentence boundary, try word boundary (space)
            if best_cut <= 0:
                for i in range(min(max_len, len(text)) - 1, -1, -1):
                    if text[i] == ' ':
                        best_cut = i
                        break

            # Last resort: hard cut at max_len
            if best_cut <= 0:
                best_cut = max_len

            chunk = text[:best_cut].strip()
            if chunk:
                chunks.append(chunk)
            text = text[best_cut:]

        return chunks

    def _send_chunk_to_api(self, api_key, chunk_text, headers, chunk_idx):
        """Send a single chunk to the API and return (chunk_idx, async_url, request_id) or error."""
        try:
            response = requests.post(
                API_URL, headers=headers, data=chunk_text.encode("utf-8"), timeout=30
            )
            result = response.json()
            print(f"[LOG] Chunk {chunk_idx}: status={response.status_code}, body={response.text[:200]}")

            if result.get("error") != 0:
                return (chunk_idx, None, None, result.get("message", "API error"))

            return (chunk_idx, result.get("async", ""), result.get("request_id", ""), None)
        except Exception as e:
            return (chunk_idx, None, None, str(e))

    def _poll_audio(self, async_url, chunk_idx, max_attempts=10):
        """Poll for audio readiness. Returns (chunk_idx, audio_data) or (chunk_idx, None)."""
        for attempt in range(max_attempts):
            time.sleep(3)
            try:
                resp = requests.get(async_url, timeout=15)
                size = len(resp.content)
                ct = resp.headers.get("Content-Type", "")
                print(f"[LOG] Poll chunk {chunk_idx}, attempt {attempt+1}/{max_attempts}: status={resp.status_code}, size={size}, type={ct}")
                # Success: status 200 and actual audio content
                if resp.status_code == 200 and size > 500 and "xml" not in ct.lower() and "html" not in ct.lower():
                    return (chunk_idx, resp.content)
                # 403/404 means file not ready yet on S3, keep polling
                if resp.status_code in (403, 404):
                    if attempt == 0:
                        print(f"[LOG]   404 body: {resp.text[:300]}")
                    continue
            except Exception as e:
                print(f"[LOG] Poll chunk {chunk_idx} error: {e}")
        print(f"[LOG] ⚠ Chunk {chunk_idx}: polling hết {max_attempts} lần, URL có thể bị lỗi")
        return (chunk_idx, None)

    def _convert_single_chunk(self, api_key, chunk_text, headers, chunk_idx, max_retries=3):
        """Send a chunk to API and poll for audio, with retries on failure."""
        current_text = chunk_text
        for retry in range(max_retries):
            if retry > 0:
                # Add trailing spaces to force API to generate a DIFFERENT URL hash
                current_text = chunk_text + (" " * retry)
                print(f"[LOG] 🔄 Retry {retry}/{max_retries} cho chunk {chunk_idx} (text modified +{retry} spaces)")
                time.sleep(2)

            print(f"[LOG] Chunk {chunk_idx} full text: [{current_text}]")

            # Send to API
            idx, async_url, req_id, error = self._send_chunk_to_api(api_key, current_text, headers, chunk_idx)
            if error:
                print(f"[LOG] ❌ Chunk {chunk_idx} API error (retry {retry}): {error}")
                continue

            print(f"[LOG] ✅ Chunk {chunk_idx} → {async_url} (retry={retry})")

            # Poll for audio
            _, audio_data = self._poll_audio(async_url, chunk_idx, max_attempts=12)
            if audio_data:
                return (chunk_idx, audio_data)

            print(f"[LOG] ⚠ Chunk {chunk_idx}: URL {async_url} bị lỗi, sẽ thử gửi lại với text khác...")

        return (chunk_idx, None)

    def _do_convert(self, api_keys, text):
        """Perform the actual API call with parallel chunking (1 key = 1 worker)."""
        from concurrent.futures import ThreadPoolExecutor, as_completed

        try:
            voice_name = VOICES.get(self.voice_var.get(), "banmai")
            speed_val = SPEEDS.get(self.speed_var.get(), "0")
            fmt = self.format_var.get()
            num_keys = len(api_keys)

            # Split text into chunks
            chunks = self._split_text_chunks(text, max_len=80)
            total = len(chunks)

            print(f"\n{'='*60}")
            print(f"[LOG] Text: {len(text)} chars → {total} chunks")
            print(f"[LOG] API keys: {num_keys} → {num_keys} parallel workers")
            for i, c in enumerate(chunks):
                key_idx = i % num_keys
                print(f"[LOG]   Chunk {i} (key {key_idx}): ({len(c)} chars) [{c}]")

            self.root.after(
                0, self._set_status,
                f"Đang xử lý {total} đoạn ({num_keys} luồng)...", COLORS["warning"],
            )

            # ── Process chunks: round-robin assign each chunk to an API key ──
            # Each key gets its own worker → no rate limiting per key
            def process_chunk(chunk_idx, chunk_text, assigned_key):
                headers = {
                    "api_key": assigned_key,
                    "voice": voice_name,
                    "speed": speed_val,
                    "format": fmt,
                    "Cache-Control": "no-cache",
                }
                key_label = assigned_key[:6] + "..."
                print(f"[LOG] Chunk {chunk_idx} using key {key_label}")
                return self._convert_single_chunk(assigned_key, chunk_text, headers, chunk_idx)

            audio_parts = [None] * total
            with ThreadPoolExecutor(max_workers=num_keys) as pool:
                futures = {}
                for i, chunk in enumerate(chunks):
                    assigned_key = api_keys[i % num_keys]
                    future = pool.submit(process_chunk, i, chunk, assigned_key)
                    futures[future] = i

                done_count = 0
                for future in as_completed(futures):
                    idx, data = future.result()
                    done_count += 1
                    if data is None:
                        print(f"[LOG] ❌ Chunk {idx}: thất bại sau tất cả retries")
                        self.root.after(0, self._conversion_failed,
                                        f"Không tải được audio chunk {idx+1}/{total}")
                        return
                    audio_parts[idx] = data
                    print(f"[LOG] ✅ Chunk {idx} done: {len(data)} bytes ({done_count}/{total})")
                    self.root.after(
                        0, self._set_status,
                        f"Đã xong {done_count}/{total} đoạn...", COLORS["warning"],
                    )

            # ── Concatenate audio ──
            print(f"[LOG] Ghép {total} file âm thanh...")
            if fmt == "mp3":
                combined = b"".join(audio_parts)
            else:
                combined = self._merge_wav_files(audio_parts, chunks)

            os.makedirs(OUTPUT_DIR, exist_ok=True)
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            out_path = os.path.join(OUTPUT_DIR, f"fpt_tts_{timestamp}.{fmt}")
            with open(out_path, "wb") as f:
                f.write(combined)

            total_size = len(combined)
            print(f"[LOG] ✅ Hoàn thành! File: {out_path} ({total_size:,} bytes)")

            self.root.after(0, self._conversion_success, out_path, "", text)

        except requests.exceptions.Timeout:
            self.root.after(0, self._conversion_failed, "Hết thời gian chờ kết nối.")
        except requests.exceptions.ConnectionError:
            self.root.after(0, self._conversion_failed, "Không thể kết nối đến FPT.AI.")
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.root.after(0, self._conversion_failed, f"Lỗi: {str(e)}")

    @staticmethod
    def _trim_pcm_silence(pcm_data, sample_width, num_channels, sample_rate, threshold=300, margin_ms=30):
        """Trim leading and trailing silence from raw PCM data."""
        import struct

        if not pcm_data:
            return pcm_data

        frame_size = sample_width * num_channels
        num_frames = len(pcm_data) // frame_size
        margin_frames = int(sample_rate * margin_ms / 1000)

        if num_frames == 0:
            return pcm_data

        # Parse samples to find first/last non-silent frame
        fmt_char = '<h' if sample_width == 2 else '<b'
        first_sound = 0
        last_sound = num_frames - 1

        for i in range(num_frames):
            offset = i * frame_size
            for ch in range(num_channels):
                sample = struct.unpack_from(fmt_char, pcm_data, offset + ch * sample_width)[0]
                if abs(sample) > threshold:
                    first_sound = i
                    break
            else:
                continue
            break

        for i in range(num_frames - 1, -1, -1):
            offset = i * frame_size
            for ch in range(num_channels):
                sample = struct.unpack_from(fmt_char, pcm_data, offset + ch * sample_width)[0]
                if abs(sample) > threshold:
                    last_sound = i
                    break
            else:
                continue
            break

        # Apply margins
        start = max(0, first_sound - margin_frames)
        end = min(num_frames, last_sound + margin_frames + 1)

        trimmed = pcm_data[start * frame_size : end * frame_size]
        print(f"[LOG]   Trim: {num_frames} frames → {end - start} frames (cut {num_frames - (end - start)} silent frames)")
        return trimmed

    @staticmethod
    def _merge_wav_files(wav_parts, chunk_texts=None):
        """Merge multiple WAV binary data into one WAV file with smart silence trimming + crossfade."""
        import struct
        import array

        PUNCTUATION = set('.,:;!?…。，；！？')

        sample_rate = 0
        num_channels = 0
        bits_per_sample = 0
        pcm_chunks = []

        # Step 1: Extract PCM from each WAV part
        for idx, part in enumerate(wav_parts):
            if len(part) < 44:
                continue
            riff = part[:4]
            if riff != b"RIFF":
                pcm_chunks.append(part)
                continue
            num_channels = struct.unpack_from("<H", part, 22)[0]
            sample_rate = struct.unpack_from("<I", part, 24)[0]
            bits_per_sample = struct.unpack_from("<H", part, 34)[0]
            sample_width = bits_per_sample // 8
            # Find data chunk
            pos = 12
            chunk_pcm = b""
            while pos < len(part) - 8:
                chunk_id = part[pos:pos+4]
                chunk_size = struct.unpack_from("<I", part, pos+4)[0]
                if chunk_id == b"data":
                    chunk_pcm = part[pos+8:pos+8+chunk_size]
                    break
                pos += 8 + chunk_size

            if chunk_pcm:
                pcm_chunks.append(chunk_pcm)

        if not sample_rate or not pcm_chunks:
            return b"".join(wav_parts)

        # Step 2: Smart merge - check text boundaries to decide trim/crossfade
        sample_width = bits_per_sample // 8
        frame_size = sample_width * num_channels
        crossfade_ms = 80
        crossfade_frames = int(sample_rate * crossfade_ms / 1000)

        all_pcm = pcm_chunks[0]
        for i in range(1, len(pcm_chunks)):
            # Check if this boundary has punctuation
            has_punct = False
            if chunk_texts and i - 1 < len(chunk_texts):
                prev_text = chunk_texts[i - 1].strip()
                if prev_text and prev_text[-1] in PUNCTUATION:
                    has_punct = True

            if has_punct:
                # Natural pause at punctuation - just concatenate as-is
                print(f"[LOG]   Chunk {i-1}→{i}: giữ nguyên (có dấu câu)")
                all_pcm = all_pcm + pcm_chunks[i]
            else:
                # No punctuation: trim silence + crossfade for smooth transition
                print(f"[LOG]   Chunk {i-1}→{i}: trim + crossfade (không có dấu câu)")

                # Trim trailing silence from previous
                trimmed_tail = FPTVoiceApp._trim_pcm_silence(
                    all_pcm, sample_width, num_channels, sample_rate,
                    threshold=200, margin_ms=15
                )
                # Trim leading silence from next
                trimmed_head = FPTVoiceApp._trim_pcm_silence(
                    pcm_chunks[i], sample_width, num_channels, sample_rate,
                    threshold=200, margin_ms=15
                )

                # Apply crossfade
                overlap_bytes = crossfade_frames * frame_size
                actual_overlap = min(overlap_bytes, len(trimmed_tail), len(trimmed_head))
                actual_overlap = (actual_overlap // frame_size) * frame_size
                actual_frames = actual_overlap // frame_size

                if actual_frames > 0 and sample_width == 2:
                    tail = trimmed_tail[-actual_overlap:]
                    head = trimmed_head[:actual_overlap]

                    tail_samples = array.array('h')
                    tail_samples.frombytes(tail)
                    head_samples = array.array('h')
                    head_samples.frombytes(head)

                    blended = array.array('h')
                    for j in range(len(tail_samples)):
                        t = j / len(tail_samples)
                        mixed = int(tail_samples[j] * (1.0 - t) + head_samples[j] * t)
                        mixed = max(-32768, min(32767, mixed))
                        blended.append(mixed)

                    all_pcm = trimmed_tail[:-actual_overlap] + blended.tobytes() + trimmed_head[actual_overlap:]
                else:
                    all_pcm = trimmed_tail + trimmed_head

        # Step 3: Build WAV header
        byte_rate = sample_rate * num_channels * bits_per_sample // 8
        block_align = num_channels * bits_per_sample // 8
        data_size = len(all_pcm)
        file_size = 36 + data_size

        header = struct.pack(
            "<4sI4s4sIHHIIHH4sI",
            b"RIFF", file_size, b"WAVE",
            b"fmt ", 16, 1,
            num_channels, sample_rate, byte_rate, block_align, bits_per_sample,
            b"data", data_size,
        )
        return header + all_pcm

    def _conversion_success(self, audio_path, async_url, text):
        """Handle successful conversion."""
        self.current_audio_path = audio_path
        self.current_async_url = async_url

        self.convert_btn.configure(state=tk.NORMAL, text="🚀  Chuyển đổi")
        self.play_btn.configure(state=tk.NORMAL)
        self.save_btn.configure(state=tk.NORMAL)
        self._show_progress(False)
        self._set_status(
            f"✅ Chuyển đổi thành công! File: {os.path.basename(audio_path)}", COLORS["success"]
        )

        preview = text[:60] + "..." if len(text) > 60 else text
        self.history_data.append({"path": audio_path, "url": async_url, "text": preview})
        self.history_list.insert(
            tk.END,
            f"[{time.strftime('%H:%M:%S')}] {self.voice_var.get()} — {preview}",
        )
        self.history_list.see(tk.END)

    def _conversion_partial(self, async_url, text, message):
        """Handle partial conversion (URL received but file not ready)."""
        self.current_async_url = async_url
        self.convert_btn.configure(state=tk.NORMAL, text="🚀  Chuyển đổi")
        self._show_progress(False)
        self._set_status(f"⚠ {message}", COLORS["warning"])

        if messagebox.askyesno(
            "File chưa sẵn sàng",
            f"File âm thanh chưa sẵn sàng.\n\nBạn có muốn mở link trong trình duyệt?\n{async_url}",
        ):
            webbrowser.open(async_url)

    def _conversion_failed(self, error_msg):
        """Handle failed conversion."""
        self.convert_btn.configure(state=tk.NORMAL, text="🚀  Chuyển đổi")
        self._show_progress(False)
        self._set_status(f"❌ {error_msg}", COLORS["accent"])
        messagebox.showerror("Lỗi chuyển đổi", error_msg)

    def _play_audio(self):
        """Play the converted audio file."""
        if not self.current_audio_path or not os.path.exists(self.current_audio_path):
            messagebox.showwarning("Không có file", "Chưa có file âm thanh để phát.")
            return

        try:
            if self.player.is_paused:
                self.player.play()
                self.play_btn.configure(text="⏸  Tạm dừng", command=self._pause_audio)
                self.stop_btn.configure(state=tk.NORMAL)
                self._set_status("🔊 Đang phát âm thanh...", COLORS["success"])
                self._check_playback()
                return

            self.player.load(self.current_audio_path)
            self.player.play()

            self.play_btn.configure(text="⏸  Tạm dừng", command=self._pause_audio)
            self.stop_btn.configure(state=tk.NORMAL)
            self._set_status("🔊 Đang phát âm thanh...", COLORS["success"])

            self._check_playback()

        except Exception as e:
            messagebox.showerror("Lỗi phát", f"Không thể phát file: {str(e)}")

    def _pause_audio(self):
        """Pause audio playback."""
        self.player.pause()
        self.play_btn.configure(text="▶  Tiếp tục", command=self._play_audio)
        self._set_status("⏸ Đã tạm dừng", COLORS["text_dim"])

    def _stop_audio(self):
        """Stop audio playback."""
        self.player.stop()
        self.play_btn.configure(text="▶  Phát", command=self._play_audio, state=tk.NORMAL)
        self.stop_btn.configure(state=tk.DISABLED)
        self._set_status("Sẵn sàng", COLORS["text_dim"])

    def _check_playback(self):
        """Check if audio is still playing."""
        status = self.player.get_status()
        if status == "playing":
            self.root.after(500, self._check_playback)
        elif not self.player.is_paused:
            self.player.stop()
            self.play_btn.configure(text="▶  Phát", command=self._play_audio)
            self.stop_btn.configure(state=tk.DISABLED)
            self._set_status("✅ Phát xong", COLORS["success"])

    def _save_audio(self):
        """Save the audio file to a user-selected location."""
        if not self.current_audio_path or not os.path.exists(self.current_audio_path):
            messagebox.showwarning("Không có file", "Chưa có file âm thanh để lưu.")
            return

        ext = self.format_var.get()
        filetypes = [("Audio files", f"*.{ext}"), ("All files", "*.*")]
        default_name = f"fpt_voice_{time.strftime('%Y%m%d_%H%M%S')}.{ext}"

        save_path = filedialog.asksaveasfilename(
            defaultextension=f".{ext}",
            filetypes=filetypes,
            initialfile=default_name,
            title="Lưu file âm thanh",
        )

        if save_path:
            try:
                import shutil

                shutil.copy2(self.current_audio_path, save_path)
                self._set_status(f"💾 Đã lưu: {save_path}", COLORS["success"])
                messagebox.showinfo("Thành công", f"File đã lưu tại:\n{save_path}")
            except Exception as e:
                messagebox.showerror("Lỗi lưu file", f"Không thể lưu file: {str(e)}")

    def _on_history_double_click(self, event):
        """Handle double-click on history item to reload that audio."""
        selection = self.history_list.curselection()
        if selection:
            idx = selection[0]
            if idx < len(self.history_data):
                item = self.history_data[idx]
                self.current_audio_path = item["path"]
                self.current_async_url = item["url"]
                self.play_btn.configure(state=tk.NORMAL)
                self.save_btn.configure(state=tk.NORMAL)
                self._set_status(
                    f"Đã chọn: {os.path.basename(item['path'])}", COLORS["text_dim"]
                )

    # ═════════════════════════════════════════════════════════════
    # ── Speech-to-Text Methods ──
    # ═════════════════════════════════════════════════════════════

    def _browse_stt_file(self):
        """Browse for an audio file for STT."""
        path = filedialog.askopenfilename(
            title="Chọn file âm thanh",
            filetypes=[
                ("Audio files", "*.wav *.mp3 *.m4a *.flac *.ogg *.wma *.aac"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self.stt_file_var.set(path)

    def _convert_stt(self):
        """Start speech-to-text conversion."""
        file_path = self.stt_file_var.get()
        if not file_path or file_path == "Chưa chọn file...":
            messagebox.showwarning("Thiếu file", "Vui lòng chọn file âm thanh.")
            return
        if not os.path.exists(file_path):
            messagebox.showerror("Lỗi", "File không tồn tại.")
            return
        if not self.api_keys:
            messagebox.showwarning("Thiếu API Key", "Vui lòng thêm ít nhất 1 API Key.")
            return

        self.stt_convert_btn.configure(state=tk.DISABLED, text="⏳  Đang nhận dạng...")
        self._show_progress(True)
        self._set_status("Đang gửi file đến FPT.AI ASR...", COLORS["warning"])

        thread = threading.Thread(
            target=self._do_stt, args=(self.api_keys[0], file_path), daemon=True
        )
        thread.start()

    def _do_stt(self, api_key, file_path):
        """Perform STT API call in background."""
        STT_URL = "https://api.fpt.ai/hmi/asr/general"
        try:
            with open(file_path, "rb") as f:
                audio_data = f.read()

            headers = {"api_key": api_key}
            print(f"[STT] Sending {len(audio_data)} bytes to ASR API...")

            response = requests.post(
                STT_URL, headers=headers, data=audio_data, timeout=60
            )
            result = response.json()
            print(f"[STT] Response: {result}")

            status = result.get("status", -1)
            if status == 0:
                # Success
                hypotheses = result.get("hypotheses", [])
                text_parts = [h.get("utterance", "") for h in hypotheses]
                full_text = " ".join(text_parts)

                self.root.after(0, self._stt_success, full_text)
            elif status == 1:
                self.root.after(0, self._stt_failed, "Không phát hiện giọng nói trong file.")
            elif status == 9:
                self.root.after(0, self._stt_failed, "Hệ thống đang bận. Vui lòng thử lại.")
            else:
                msg = result.get("message", f"Lỗi không xác định (status={status})")
                self.root.after(0, self._stt_failed, msg)

        except requests.exceptions.Timeout:
            self.root.after(0, self._stt_failed, "Hết thời gian chờ kết nối.")
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.root.after(0, self._stt_failed, f"Lỗi: {str(e)}")

    def _stt_success(self, text):
        """Handle successful STT conversion."""
        self.stt_convert_btn.configure(state=tk.NORMAL, text="🎙  Nhận dạng giọng nói")
        self.stt_copy_btn.configure(state=tk.NORMAL)
        self._show_progress(False)
        self._set_status("✅ Nhận dạng thành công!", COLORS["success"])

        self.stt_result.configure(state=tk.NORMAL)
        self.stt_result.delete("1.0", tk.END)
        self.stt_result.insert("1.0", text)
        self.stt_result.configure(state=tk.DISABLED)

    def _stt_failed(self, error_msg):
        """Handle failed STT conversion."""
        self.stt_convert_btn.configure(state=tk.NORMAL, text="🎙  Nhận dạng giọng nói")
        self._show_progress(False)
        self._set_status(f"❌ {error_msg}", COLORS["accent"])
        messagebox.showerror("Lỗi STT", error_msg)

    def _copy_stt_result(self):
        """Copy STT result text to clipboard."""
        self.stt_result.configure(state=tk.NORMAL)
        text = self.stt_result.get("1.0", tk.END).strip()
        self.stt_result.configure(state=tk.DISABLED)
        if text and text != "Kết quả sẽ hiển thị ở đây...":
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self._set_status("📋 Đã copy text vào clipboard!", COLORS["success"])
        else:
            messagebox.showinfo("Trống", "Chưa có kết quả để copy.")

    # ═════════════════════════════════════════════════════════════
    # ── Audio Extractor Methods ──
    # ═════════════════════════════════════════════════════════════

    def _browse_extract_file(self):
        """Browse for a video file to extract audio from."""
        path = filedialog.askopenfilename(
            title="Chọn file video",
            filetypes=[
                ("Video files", "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm *.ts *.m4v"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self.extract_file_var.set(path)

    def _extract_log_append(self, text):
        """Append text to the extraction log."""
        self.extract_log.configure(state=tk.NORMAL)
        self.extract_log.insert(tk.END, text + "\n")
        self.extract_log.see(tk.END)
        self.extract_log.configure(state=tk.DISABLED)

    def _extract_audio(self):
        """Start audio extraction from video."""
        video_path = self.extract_file_var.get()
        if not video_path or video_path == "Chưa chọn file...":
            messagebox.showwarning("Thiếu file", "Vui lòng chọn file video.")
            return
        if not os.path.exists(video_path):
            messagebox.showerror("Lỗi", "File không tồn tại.")
            return

        out_fmt = self.extract_fmt_var.get()
        # Output file next to video
        base_name = os.path.splitext(os.path.basename(video_path))[0]
        out_dir = os.path.dirname(video_path)
        out_path = os.path.join(out_dir, f"{base_name}_audio.{out_fmt}")

        self.extract_btn.configure(state=tk.DISABLED, text="⏳  Đang tách...")
        self._show_progress(True)
        self._set_status("Đang tách audio từ video...", COLORS["warning"])

        # Clear log
        self.extract_log.configure(state=tk.NORMAL)
        self.extract_log.delete("1.0", tk.END)
        self.extract_log.configure(state=tk.DISABLED)

        thread = threading.Thread(
            target=self._do_extract, args=(video_path, out_path, out_fmt), daemon=True
        )
        thread.start()

    def _do_extract(self, video_path, out_path, out_fmt):
        """Perform audio extraction using ffmpeg."""
        try:
            self.root.after(0, self._extract_log_append, f"📂 Input: {video_path}")
            self.root.after(0, self._extract_log_append, f"📂 Output: {out_path}")
            self.root.after(0, self._extract_log_append, f"🎵 Format: {out_fmt.upper()}")
            self.root.after(0, self._extract_log_append, "")

            # Find ffmpeg binary
            ffmpeg_bin = "ffmpeg"
            ffmpeg_candidates = [
                os.path.expanduser("~/source/FFmpeg/bin/ffmpeg.exe"),
                os.path.expanduser("~/ffmpeg/bin/ffmpeg.exe"),
                r"C:\ffmpeg\bin\ffmpeg.exe",
                r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
            ]
            for candidate in ffmpeg_candidates:
                if os.path.isfile(candidate):
                    ffmpeg_bin = candidate
                    break

            try:
                result = subprocess.run(
                    [ffmpeg_bin, "-version"], capture_output=True, text=True, timeout=5
                )
                version_line = result.stdout.split("\n")[0] if result.stdout else "unknown"
                self.root.after(0, self._extract_log_append, f"✅ FFmpeg: {version_line}")
            except FileNotFoundError:
                self.root.after(0, self._extract_failed,
                    "FFmpeg không tìm thấy!\n\n"
                    "Cài đặt FFmpeg:\n"
                    "1. Tải từ https://ffmpeg.org/download.html\n"
                    "2. Thêm vào PATH"
                )
                return

            # Build ffmpeg command
            codec_map = {"mp3": "libmp3lame", "wav": "pcm_s16le", "aac": "aac", "flac": "flac"}
            codec = codec_map.get(out_fmt, "copy")

            cmd = [
                ffmpeg_bin, "-y", "-i", video_path,
                "-vn",  # no video
                "-acodec", codec,
                "-q:a", "2",  # quality
                out_path,
            ]

            self.root.after(0, self._extract_log_append, f"🔧 Command: {' '.join(cmd)}")
            self.root.after(0, self._extract_log_append, "\n⏳ Đang xử lý...")

            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300
            )

            if proc.returncode == 0 and os.path.exists(out_path):
                size_mb = os.path.getsize(out_path) / (1024 * 1024)
                self.root.after(0, self._extract_log_append,
                    f"\n✅ Thành công! File: {os.path.basename(out_path)} ({size_mb:.1f} MB)"
                )
                self.root.after(0, self._extract_success, out_path)
            else:
                error = proc.stderr[-500:] if proc.stderr else "Unknown error"
                self.root.after(0, self._extract_log_append, f"\n❌ Lỗi FFmpeg:\n{error}")
                self.root.after(0, self._extract_failed, f"FFmpeg error: {error[:200]}")

        except subprocess.TimeoutExpired:
            self.root.after(0, self._extract_failed, "Quá thời gian xử lý (5 phút).")
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.root.after(0, self._extract_failed, f"Lỗi: {str(e)}")

    def _extract_success(self, out_path):
        """Handle successful extraction."""
        self.extract_btn.configure(state=tk.NORMAL, text="🎵  Tách audio")
        self._show_progress(False)
        self._set_status(f"✅ Tách thành công! {os.path.basename(out_path)}", COLORS["success"])

    def _extract_failed(self, error_msg):
        """Handle failed extraction."""
        self.extract_btn.configure(state=tk.NORMAL, text="🎵  Tách audio")
        self._show_progress(False)
        self._set_status(f"❌ {error_msg[:100]}", COLORS["accent"])
        messagebox.showerror("Lỗi tách audio", error_msg)

    def _on_close(self):
        """Handle window close event."""
        self._save_current_config()
        try:
            self.player.stop()
        except Exception:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    app = FPTVoiceApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
