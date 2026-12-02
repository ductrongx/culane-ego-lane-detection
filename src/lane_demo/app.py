"""Tkinter interface for comparing two methods on the same image or video."""

from pathlib import Path
import queue
import subprocess
import sys
from threading import Lock, Thread
import tkinter as tk
from tkinter import filedialog, ttk

import cv2
from PIL import Image, ImageTk

from .media import MediaJob
from .plugins import discover


BACKGROUND = "#10151e"
SURFACE = "#182230"
VIEWPORT = "#0b1119"
BORDER = "#344457"
TEXT = "#f4f7fb"
MUTED = "#a5b4c7"
ACCENT = "#70e2a9"
BASELINE = "#ffbf74"
ERROR = "#ffaaaa"
FONT = "Segoe UI"


class Panel:
    def __init__(self, parent, column, title, color):
        self.frame = tk.Frame(parent, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        self.frame.grid(row=0, column=column, sticky="nsew", padx=(0, 6) if column == 0 else (6, 0))
        heading = tk.Frame(self.frame, bg=SURFACE)
        heading.pack(fill="x", padx=16, pady=12)
        tk.Label(heading, text=title, bg=SURFACE, fg=color, font=(FONT, 13, "bold")).pack(anchor="w")
        self.name = tk.Label(heading, text="", bg=SURFACE, fg=MUTED, font=(FONT, 10), anchor="w")
        self.name.pack(fill="x", anchor="w")
        self.canvas = tk.Canvas(self.frame, bg=VIEWPORT, highlightthickness=0, width=1, height=1)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._resize)
        self.picture = None
        self.photo = None
        self.image_item = self.canvas.create_image(0, 0)
        self.placeholder = self.canvas.create_text(0, 0, text="Chưa có kết quả", fill=MUTED, font=(FONT, 12))

    def display(self, image):
        self.picture = None if image is None else Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        self._resize()

    def _resize(self, _event=None):
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        center = width / 2, height / 2
        self.canvas.coords(self.placeholder, *center)
        self.canvas.coords(self.image_item, *center)
        if self.picture is None:
            self.photo = None
            self.canvas.itemconfigure(self.image_item, image="")
            self.canvas.itemconfigure(self.placeholder, state="normal")
            return
        self.canvas.itemconfigure(self.placeholder, state="hidden")
        ratio = min(width / self.picture.width, height / self.picture.height)
        size = max(1, round(self.picture.width * ratio)), max(1, round(self.picture.height * ratio))
        self.photo = ImageTk.PhotoImage(self.picture.resize(size, Image.Resampling.BILINEAR), master=self.canvas)
        self.canvas.itemconfigure(self.image_item, image=self.photo)


class App:
    def __init__(self, root, source_root: Path):
        self.root = root
        self.source_root = source_root
        self.plugins = discover(source_root)
        self.worker_lock = Lock()
        self.batch_process = None
        self.batch_results = queue.Queue()
        self.job = None
        self.path = None
        self.mode = "image"
        self.playing = False
        self.finished = False
        self.has_preview = False
        self.last_metadata = ""
        root.title("Lane Demo")
        root.geometry("1180x740")
        root.minsize(820, 500)
        root.configure(bg=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._style()
        self._build()
        self.poll_id = root.after(20, self._poll)

    def _style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        for button, background, foreground in (("Action", ACCENT, BACKGROUND), ("Control", SURFACE, TEXT)):
            key = f"{button}.TButton"
            style.configure(key, background=background, foreground=foreground, padding=(16, 9),
                            bordercolor=BORDER, focuscolor=foreground, font=(FONT, 11, "bold"))
            style.map(key, background=[("disabled", "#202b3b"), ("pressed", "#397461"),
                                       ("active", "#8aebbb" if button == "Action" else "#27384b")],
                      foreground=[("disabled", MUTED), ("pressed", TEXT)])
        style.configure("Plugin.TCombobox", fieldbackground=SURFACE, background=SURFACE, foreground=TEXT,
                        selectbackground=SURFACE, selectforeground=TEXT, arrowcolor=TEXT,
                        bordercolor=BORDER, padding=5)
        style.map("Plugin.TCombobox", fieldbackground=[("readonly", SURFACE)],
                  foreground=[("readonly", TEXT)], selectbackground=[("readonly", SURFACE)])
        style.configure("Video.TCheckbutton", background=BACKGROUND, foreground=TEXT,
                        indicatorbackground=SURFACE, indicatorforeground=ACCENT, focuscolor=ACCENT,
                        font=(FONT, 10))
        style.map("Video.TCheckbutton", background=[("active", BACKGROUND)],
                  foreground=[("disabled", MUTED)], indicatorbackground=[("selected", "#31544e")])
        self.root.option_add("*TCombobox*Listbox.background", SURFACE)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#31544e")
        self.root.option_add("*TCombobox*Listbox.selectForeground", TEXT)

    def _build(self):
        shell = tk.Frame(self.root, bg=BACKGROUND)
        shell.pack(fill="both", expand=True, padx=24, pady=20)
        header = tk.Frame(shell, bg=BACKGROUND)
        header.pack(fill="x", pady=(0, 18))
        tk.Label(header, text="Lane Demo", bg=BACKGROUND, fg=TEXT, font=(FONT, 27, "bold")).pack(side="left")
        tk.Label(header, text="So sánh hai phương pháp trên cùng khung hình", bg=BACKGROUND,
                 fg=MUTED, font=(FONT, 11)).pack(side="left", padx=18, pady=(8, 0))

        controls = tk.Frame(shell, bg=BACKGROUND)
        controls.pack(fill="x", pady=(0, 16))
        for mode, title, style in (("image", "Mở ảnh", "Action"), ("video", "Mở video", "Control")):
            ttk.Button(controls, text=title, style=f"{style}.TButton",
                       command=lambda selected=mode: self.open(selected)).pack(side="left", padx=(0, 8))
        self.play_button = ttk.Button(controls, text="Tạm dừng", style="Control.TButton",
                                      command=self.toggle_play, state="disabled")
        self.play_button.pack(side="left")
        self.package = tk.StringVar(value="lane_curvature")
        packages = ttk.Combobox(controls, textvariable=self.package, values=list(self.plugins), state="readonly",
                                width=19, style="Plugin.TCombobox", font=(FONT, 11))
        packages.pack(side="right")
        packages.bind("<<ComboboxSelected>>", self._switch_plugin)
        tk.Label(controls, text="Package", bg=BACKGROUND, fg=MUTED, font=(FONT, 11)).pack(side="right", padx=12)

        source_row = tk.Frame(shell, bg=BACKGROUND)
        source_row.pack(fill="x", pady=(0, 12))
        repo_root = Path(self.source_root).resolve().parent
        self.sample = tk.StringVar(value="Video mẫu…")
        sample_paths = sorted((repo_root / "data_linh" / "videos").glob("*.mp4"))
        sample_paths += sorted((repo_root / "output" / "lane_submission" / "samples").glob("*.mp4"))
        self.sample_paths = {path.name: path for path in sample_paths}
        tk.Label(source_row, text="Video mẫu", bg=BACKGROUND, fg=MUTED, font=(FONT, 11)).pack(side="left", padx=(0, 8))
        samples = ttk.Combobox(source_row, textvariable=self.sample,
                               values=["Video mẫu…", *self.sample_paths], state="readonly",
                               width=30, style="Plugin.TCombobox", font=(FONT, 11))
        samples.pack(side="left")
        samples.bind("<<ComboboxSelected>>", self._open_sample)
        self.batch_button = ttk.Button(source_row, text="Chọn nhiều video…", style="Control.TButton",
                                       command=self._open_batch_dialog)
        self.batch_button.pack(side="left", padx=(8, 0))

        stage = tk.Frame(shell, bg=BACKGROUND)
        stage.pack(fill="both", expand=True)
        stage.columnconfigure((0, 1), weight=1, uniform="comparison")
        stage.rowconfigure(0, weight=1)
        self.panels = (Panel(stage, 0, "Baseline", BASELINE), Panel(stage, 1, "Phương pháp P", ACCENT))
        self.panels[0].name.configure(text="B0 · Khớp đường thẳng")
        self.panels[1].name.configure(text="P · Tìm hai biên có độ cong chung")

        footer = tk.Frame(shell, bg=BACKGROUND)
        footer.pack(fill="x", pady=(14, 0))
        self.status = tk.Label(footer, bg=BACKGROUND, fg=TEXT, font=(FONT, 11), justify="left", anchor="w")
        self.status.pack(fill="x")
        options = tk.Frame(footer, bg=BACKGROUND)
        options.pack(fill="x")
        self.details = tk.Label(options, bg=BACKGROUND, fg=MUTED, font=(FONT, 10), anchor="w")
        self.video_tracking = tk.BooleanVar(value=False)
        self.tracking_button = ttk.Checkbutton(options, text="Theo dõi video (bản mở rộng)",
                                               variable=self.video_tracking, style="Video.TCheckbutton",
                                               command=self._switch_tracking, state="disabled")
        self.tracking_button.pack(side="right")
        self.details.pack(side="left", fill="x", expand=True)
        footer.bind("<Configure>", lambda event: self.status.configure(wraplength=event.width))
        self.status.configure(text="Chọn ảnh hoặc video để chạy so sánh.")

    def open(self, mode):
        types = (("Ảnh", "*.jpg *.jpeg *.png *.bmp *.webp"),) if mode == "image" else (
            ("Video", "*.mp4 *.avi *.mov *.mkv *.webm"),)
        path = filedialog.askopenfilename(parent=self.root, title="Mở ảnh" if mode == "image" else "Mở video",
                                         filetypes=(*types, ("Tất cả tệp", "*.*")))
        if path:
            self.video_tracking.set(False)
            self.start(Path(path), mode)

    def _open_batch_dialog(self):
        names = list(self.sample_paths)
        if not names:
            return
        window = tk.Toplevel(self.root)
        window.title("Chọn video để chạy")
        window.configure(bg=BACKGROUND)
        tk.Label(window, text="Chọn các video (Ctrl/Shift để chọn nhiều)",
                 bg=BACKGROUND, fg=TEXT, font=(FONT, 11)).pack(padx=12, pady=(12, 6), anchor="w")
        body = tk.Frame(window, bg=BACKGROUND)
        body.pack(fill="both", expand=True, padx=12)
        chooser = tk.Listbox(body, selectmode="extended", bg=SURFACE, fg=TEXT, height=12, width=46,
                             selectbackground="#31544e", selectforeground=TEXT, font=(FONT, 10))
        scroll = tk.Scrollbar(body, command=chooser.yview)
        chooser.configure(yscrollcommand=scroll.set)
        chooser.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        for name in names:
            chooser.insert("end", name)
        for index in range(min(6, len(names))):
            chooser.selection_set(index)

        def start():
            chosen = [self.sample_paths[chooser.get(index)] for index in chooser.curselection()]
            window.destroy()
            if chosen:
                self._run_batch(chosen)

        buttons = tk.Frame(window, bg=BACKGROUND)
        buttons.pack(fill="x", padx=12, pady=10)
        ttk.Button(buttons, text="Chạy", style="Action.TButton", command=start).pack(side="right")
        ttk.Button(buttons, text="Hủy", style="Control.TButton", command=window.destroy).pack(side="right", padx=(0, 8))

    def _run_batch(self, paths):
        if self.batch_process is not None:
            return
        self.status.configure(text=f"Đang chạy {len(paths)} video…", fg=TEXT)
        self.batch_button.configure(state="disabled")
        self.batch_process = True
        repo = Path(self.source_root).resolve().parent
        package = self.package.get()

        def worker():
            command = [sys.executable, str(repo / "scripts" / "run_lane_batch.py"),
                       "--count", str(len(paths)), "--package", package,
                       *[str(path) for path in paths]]
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       text=True, bufsize=1)
            tail, done = [], 0
            assert process.stdout is not None
            for line in process.stdout:
                tail = (tail + [line.rstrip()])[-5:]
                if "ms/frame" in line:
                    done += 1
                    self.batch_results.put(("progress", done, len(paths), ""))
            self.batch_results.put(("done", process.wait(), len(paths), "\n".join(tail)))

        Thread(target=worker, daemon=True).start()

    def _open_sample(self, _event=None):
        path = self.sample_paths.get(self.sample.get())
        if path:
            self.video_tracking.set(False)
            self.start(path, "video")

    def start(self, path, mode):
        if self.job:
            self.job.cancel()
        self.path, self.mode = path, mode
        self.playing, self.finished, self.has_preview = mode == "video", False, False
        self.last_metadata = ""
        for panel in self.panels:
            panel.display(None)
            panel.name.configure(text="")
        self.play_button.configure(text="Tạm dừng", state="disabled")
        self.tracking_button.configure(state="disabled")
        self.status.configure(text=f"Đang xử lý {path.name}…", fg=TEXT)
        self.details.configure(text="")
        self.job = MediaJob(path, mode, self.plugins[self.package.get()], self.worker_lock,
                            tracking=self.video_tracking.get())
        self.job.start()

    def _switch_plugin(self, _event=None):
        self.video_tracking.set(False)
        if self.path:
            self.start(self.path, self.mode)
        else:
            for panel in self.panels:
                panel.name.configure(text="")

    def _switch_tracking(self):
        if self.path and self.mode == "video":
            self.start(self.path, self.mode)

    def toggle_play(self):
        if self.finished:
            self.start(self.path, "video")
            return
        self.playing = not self.playing
        self.job.pause(not self.playing)
        self.play_button.configure(text="Tạm dừng" if self.playing else "Tiếp tục")
        self.status.configure(text=self.path.name if self.playing else f"Đã tạm dừng · {self.path.name}")

    def _poll(self):
        while not self.batch_results.empty():
            kind, value, count, message = self.batch_results.get()
            if kind == "progress":
                self.status.configure(text=f"Đang chạy video {value}/{count}…", fg=TEXT)
                continue
            self.batch_process = None
            self.batch_button.configure(state="normal")
            repo = Path(self.source_root).resolve().parent
            if value == 0:
                self.status.configure(text=f"Xong {count} video · {repo / 'data_linh/output/batch'}", fg=TEXT)
            else:
                lines = message.strip().splitlines()
                self.status.configure(text="Batch lỗi: " + (lines[-1] if lines else "unknown"), fg=ERROR)
        if self.job and not self.finished:
            preview, self.finished, error = self.job.update()
            if preview:
                self._display(preview)
            if self.finished:
                if error:
                    self.status.configure(text=f"Không thể xử lý {self.path.name} · {error}", fg=ERROR)
                elif self.mode == "video":
                    self.status.configure(text=f"Đã phát xong · {self.path.name}")
                if self.mode == "video" and self.has_preview:
                    self.play_button.configure(text="Phát lại", state="normal")
        self.poll_id = self.root.after(20, self._poll)

    def _display(self, preview):
        self.has_preview = True
        self.status.configure(text=self.path.name if self.playing or self.mode == "image"
                              else f"Đã tạm dừng · {self.path.name}", fg=TEXT)
        if self.mode == "video":
            self.play_button.configure(state="normal")
            if preview.supports_tracking:
                self.tracking_button.configure(state="normal")
            total = f"/{preview.total_frames}" if preview.total_frames else ""
            mode = "Có theo dõi" if preview.tracking_enabled else "Từng khung"
            details = f"{mode} · Khung {preview.frame_number}{total} · {preview.time_seconds:.1f} giây"
        else:
            details = "Ảnh đã xử lý"
        details += f" · {preview.processing_ms:.0f} ms cho cả hai phương pháp"
        if details != self.last_metadata:
            self.details.configure(text=details)
            self.last_metadata = details
        for panel, label, image in zip(self.panels, preview.labels,
                                       (preview.comparison.baseline, preview.comparison.proposed)):
            if panel.name.cget("text") != label:
                panel.name.configure(text=label)
            panel.display(image)

    def close(self):
        if self.job:
            self.job.cancel()
        self.root.after_cancel(self.poll_id)
        self.root.destroy()
