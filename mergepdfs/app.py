"""MergePdfs GUI (tkinter)."""

from __future__ import annotations

import queue
import threading
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import WINDOW_TITLE
from .core import default_output_name, find_pdfs, merge_pdfs, normalize_pattern

PATTERN_HINT = (
    "예: *_table  (확장자 .pdf 는 생략 가능 / 와일드카드가 없으면 '포함' 검색)"
)


class MergePdfsApp(ttk.Frame):
    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master, padding=12)
        self.master.title(WINDOW_TITLE)
        self.master.minsize(680, 480)

        self.folder_var = tk.StringVar()
        self.pattern_var = tk.StringVar(value="*_table")
        self.recursive_var = tk.BooleanVar(value=False)
        self.output_var = tk.StringVar()
        self.status_var = tk.StringVar(value="폴더와 파일명 패턴을 지정하세요.")

        self.files: list[Path] = []
        self.events: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None

        self._build()
        self.pack(fill="both", expand=True)
        self.after(100, self._drain_events)

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        self.columnconfigure(1, weight=1)

        ttk.Label(self, text="폴더").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(self, textvariable=self.folder_var).grid(
            row=0, column=1, sticky="ew", padx=6, pady=4
        )
        ttk.Button(self, text="폴더 선택...", command=self.choose_folder).grid(
            row=0, column=2, sticky="ew", pady=4
        )

        ttk.Label(self, text="파일명").grid(row=1, column=0, sticky="w", pady=4)
        pattern_entry = ttk.Entry(self, textvariable=self.pattern_var)
        pattern_entry.grid(row=1, column=1, sticky="ew", padx=6, pady=4)
        pattern_entry.bind("<Return>", lambda _event: self.search())
        ttk.Button(self, text="찾기", command=self.search).grid(
            row=1, column=2, sticky="ew", pady=4
        )

        ttk.Label(self, text=PATTERN_HINT, foreground="#666666").grid(
            row=2, column=1, columnspan=2, sticky="w", padx=6
        )

        ttk.Checkbutton(
            self,
            text="하위 폴더까지 검색 (recursive)",
            variable=self.recursive_var,
            command=self.search_if_ready,
        ).grid(row=3, column=1, sticky="w", padx=6, pady=(8, 4))

        ttk.Label(self, text="저장 파일").grid(row=4, column=0, sticky="w", pady=4)
        ttk.Entry(self, textvariable=self.output_var).grid(
            row=4, column=1, sticky="ew", padx=6, pady=4
        )
        ttk.Button(self, text="다른 이름으로...", command=self.choose_output).grid(
            row=4, column=2, sticky="ew", pady=4
        )

        list_frame = ttk.LabelFrame(self, text="합칠 파일 (위에서부터 순서대로)")
        list_frame.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(10, 6))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        self.rowconfigure(5, weight=1)

        self.listbox = tk.Listbox(list_frame, activestyle="none")
        self.listbox.grid(row=0, column=0, sticky="nsew")
        scroll_y = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x = ttk.Scrollbar(
            list_frame, orient="horizontal", command=self.listbox.xview
        )
        scroll_x.grid(row=1, column=0, sticky="ew")
        self.listbox.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(0, 6))

        self.merge_button = ttk.Button(self, text="합치기", command=self.start_merge)
        self.merge_button.grid(row=7, column=2, sticky="ew")

        ttk.Label(self, textvariable=self.status_var, anchor="w").grid(
            row=7, column=0, columnspan=2, sticky="ew"
        )

    # --------------------------------------------------------------- 동작
    def choose_folder(self) -> None:
        folder = filedialog.askdirectory(title="PDF가 들어 있는 폴더를 선택하세요")
        if folder:
            self.folder_var.set(folder)
            self.search()

    def choose_output(self) -> None:
        initial_dir = self.folder_var.get().strip() or "."
        initial_file = Path(self.output_var.get().strip()).name or default_output_name(
            self.pattern_var.get()
        )
        path = filedialog.asksaveasfilename(
            title="저장할 파일 이름",
            defaultextension=".pdf",
            filetypes=[("PDF 파일", "*.pdf")],
            initialdir=initial_dir,
            initialfile=initial_file,
        )
        if path:
            self.output_var.set(path)

    def search_if_ready(self) -> None:
        if self.folder_var.get().strip():
            self.search()

    def resolved_output(self) -> Path:
        folder = Path(self.folder_var.get().strip()).expanduser()
        raw = self.output_var.get().strip()
        if not raw:
            return folder / default_output_name(self.pattern_var.get())
        path = Path(raw).expanduser()
        if not path.is_absolute():
            path = folder / path
        if path.suffix.lower() != ".pdf":
            path = path.with_suffix(".pdf")
        return path

    def search(self) -> list[Path]:
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showinfo(WINDOW_TITLE, "먼저 폴더를 선택하세요.")
            return []

        output = self.resolved_output()
        if not self.output_var.get().strip():
            self.output_var.set(str(output))

        try:
            self.files = find_pdfs(
                folder,
                self.pattern_var.get(),
                recursive=self.recursive_var.get(),
                exclude=[output],
            )
        except NotADirectoryError as exc:
            messagebox.showerror(WINDOW_TITLE, str(exc))
            return []
        except OSError as exc:
            messagebox.showerror(WINDOW_TITLE, f"폴더를 읽는 중 오류가 발생했습니다.\n{exc}")
            return []

        root = Path(folder).expanduser()
        self.listbox.delete(0, tk.END)
        for path in self.files:
            try:
                label = str(path.relative_to(root))
            except ValueError:
                label = str(path)
            self.listbox.insert(tk.END, label)

        self.status_var.set(
            f"'{normalize_pattern(self.pattern_var.get())}' 패턴으로 "
            f"{len(self.files)}개의 PDF를 찾았습니다."
        )
        return self.files

    def start_merge(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        files = self.search()
        if not files:
            messagebox.showinfo(WINDOW_TITLE, "조건에 맞는 PDF 파일이 없습니다.")
            return

        output = self.resolved_output()
        if output.exists() and not messagebox.askyesno(
            WINDOW_TITLE, f"이미 파일이 있습니다. 덮어쓸까요?\n{output}"
        ):
            return

        self.merge_button.configure(state="disabled")
        self.progress.configure(maximum=len(files), value=0)
        self.status_var.set("합치는 중...")

        def run() -> None:
            try:
                result = merge_pdfs(
                    files,
                    output,
                    progress=lambda i, total, path: self.events.put(("progress", (i, path))),
                )
                self.events.put(("done", result))
            except Exception as exc:  # 작업 스레드의 예외를 UI로 전달
                traceback.print_exc()
                self.events.put(("error", exc))

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    # ------------------------------------------------- 작업 스레드 -> UI
    def _drain_events(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "progress":
                    index, path = payload
                    self.progress.configure(value=index)
                    self.status_var.set(f"({index}/{len(self.files)}) {path.name}")
                elif kind == "done":
                    self._on_done(payload)
                elif kind == "error":
                    self._on_error(payload)
        except queue.Empty:
            pass
        self.after(100, self._drain_events)

    def _on_done(self, result) -> None:
        self.merge_button.configure(state="normal")
        self.progress.configure(value=self.progress["maximum"])
        summary = (
            f"완료: {result.merged_count}개 파일, {result.pages}페이지\n"
            f"저장 위치: {result.output}"
        )
        if result.failed:
            details = "\n".join(f"- {p.name}: {why}" for p, why in result.failed[:10])
            more = "" if len(result.failed) <= 10 else f"\n... 외 {len(result.failed) - 10}개"
            messagebox.showwarning(
                WINDOW_TITLE,
                f"{summary}\n\n건너뛴 파일 {len(result.failed)}개:\n{details}{more}",
            )
        else:
            messagebox.showinfo(WINDOW_TITLE, summary)
        self.status_var.set(
            f"완료 - {result.merged_count}개 파일 / {result.pages}페이지 -> {result.output}"
        )

    def _on_error(self, exc: Exception) -> None:
        self.merge_button.configure(state="normal")
        self.progress.configure(value=0)
        self.status_var.set("오류가 발생했습니다.")
        messagebox.showerror(WINDOW_TITLE, f"합치는 중 오류가 발생했습니다.\n{exc}")


def main() -> None:
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    MergePdfsApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
