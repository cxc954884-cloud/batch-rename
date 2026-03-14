import json
import os
import uuid
import csv
import traceback
import urllib.request
import urllib.error
import sys
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox


class RenameApp(tk.Tk):
    APP_VERSION = "v1.0.0"

    def __init__(self):
        super().__init__()
        self.title(f"批量改名工具 {self.APP_VERSION}")
        self.geometry("980x680")
        self.minsize(880, 600)
        self.center_window()
        self.apply_theme()
        self.set_app_icon()
        self.folder_var = tk.StringVar()
        self.include_ext_var = tk.StringVar()
        self.exclude_ext_var = tk.StringVar()
        self.recursive_var = tk.BooleanVar(value=False)
        self.skip_hidden_var = tk.BooleanVar(value=True)
        self.strategy_var = tk.StringVar(value="前后缀")
        self.prefix_var = tk.StringVar()
        self.suffix_var = tk.StringVar()
        self.seq_prefix_var = tk.StringVar()
        self.seq_suffix_var = tk.StringVar()
        self.seq_start_var = tk.StringVar(value="1")
        self.seq_width_var = tk.StringVar(value="3")
        self.find_var = tk.StringVar()
        self.replace_var = tk.StringVar()
        self.case_var = tk.StringVar(value="小写")
        self.translate_url_var = tk.StringVar()
        self.translate_key_var = tk.StringVar()
        self.status_var = tk.StringVar(value="请选择文件夹")
        self.build_time_text = self.get_build_time_text()
        self.file_items = []
        self.preview_items = []
        self.last_mapping = []
        self.last_mapping_file = ""
        self.guide_window = None
        self.guide_mode_var = tk.StringVar(value="新手模式")
        self.guide_text_widget = None
        self.strategy_frames = {}
        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=16, pady=12)
        ttk.Label(top, text="目标文件夹").pack(side="left")
        folder_entry = ttk.Entry(top, textvariable=self.folder_var, width=70)
        folder_entry.pack(side="left", padx=8, fill="x", expand=True)
        ttk.Button(top, text="选择文件夹", command=self.choose_folder).pack(side="left")

        filter_box = ttk.LabelFrame(self, text="扫描范围")
        filter_box.pack(fill="x", padx=16, pady=4)
        ttk.Label(filter_box, text="包含扩展名").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        ttk.Entry(filter_box, textvariable=self.include_ext_var, width=26).grid(
            row=0, column=1, padx=8, pady=6, sticky="w"
        )
        ttk.Label(filter_box, text="排除扩展名").grid(row=0, column=2, padx=8, pady=6, sticky="w")
        ttk.Entry(filter_box, textvariable=self.exclude_ext_var, width=26).grid(
            row=0, column=3, padx=8, pady=6, sticky="w"
        )
        ttk.Checkbutton(filter_box, text="包含子目录", variable=self.recursive_var).grid(
            row=0, column=4, padx=12, pady=6, sticky="w"
        )
        ttk.Checkbutton(filter_box, text="忽略隐藏文件", variable=self.skip_hidden_var).grid(
            row=0, column=5, padx=8, pady=6, sticky="w"
        )

        strategy_box = ttk.LabelFrame(self, text="命名策略")
        strategy_box.pack(fill="x", padx=16, pady=8)
        ttk.Label(strategy_box, text="策略").grid(row=0, column=0, padx=8, pady=8, sticky="w")
        strategy_combo = ttk.Combobox(
            strategy_box,
            textvariable=self.strategy_var,
            values=["前后缀", "编号", "替换", "大小写规范化", "翻译为中文"],
            state="readonly",
            width=18,
        )
        strategy_combo.grid(row=0, column=1, padx=8, pady=8, sticky="w")
        strategy_combo.bind("<<ComboboxSelected>>", lambda _e: self.show_strategy_frame())

        self.strategy_frames["前后缀"] = self._build_prefix_suffix(strategy_box)
        self.strategy_frames["编号"] = self._build_sequence(strategy_box)
        self.strategy_frames["替换"] = self._build_replace(strategy_box)
        self.strategy_frames["大小写规范化"] = self._build_case(strategy_box)
        self.strategy_frames["翻译为中文"] = self._build_translate(strategy_box)
        self.show_strategy_frame()

        action_bar = ttk.Frame(self)
        action_bar.pack(fill="x", padx=16, pady=6)
        action_row1 = ttk.Frame(action_bar)
        action_row1.pack(fill="x")
        action_row2 = ttk.Frame(action_bar)
        action_row2.pack(fill="x", pady=(6, 0))
        ttk.Button(action_row1, text="预览", command=self.preview).pack(side="left")
        ttk.Button(action_row1, text="执行改名", command=self.apply_rename).pack(side="left", padx=8)
        ttk.Button(action_row1, text="导出清单", command=self.export_mapping).pack(side="left")
        ttk.Button(action_row1, text="回滚", command=self.rollback).pack(side="left", padx=8)
        ttk.Button(action_row2, text="清单回滚", command=self.rollback_from_file).pack(side="left")
        ttk.Button(action_row2, text="打开清单", command=self.open_mapping_file).pack(side="left", padx=8)
        ttk.Button(action_row2, text="刷新扫描", command=self.load_files).pack(side="left")
        ttk.Button(action_row2, text="清空预览", command=self.clear_preview).pack(side="left", padx=8)
        ttk.Button(action_row2, text="使用说明", command=self.show_user_guide).pack(side="left")

        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True, padx=16, pady=12)
        columns = ("original", "new", "status")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        self.tree.heading("original", text="原文件名")
        self.tree.heading("new", text="新文件名")
        self.tree.heading("status", text="状态")
        self.tree.column("original", width=360)
        self.tree.column("new", width=360)
        self.tree.column("status", width=120, anchor="center")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        status_bar = ttk.Frame(self)
        status_bar.pack(fill="x", padx=16, pady=(0, 10))
        ttk.Label(status_bar, text=f"版本 {self.APP_VERSION}").pack(side="left")
        ttk.Label(status_bar, text=f"构建时间 {self.build_time_text}").pack(side="left", padx=(12, 0))
        ttk.Label(status_bar, textvariable=self.status_var).pack(side="right")

    def center_window(self):
        self.update_idletasks()
        width = 980
        height = 680
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        pos_x = max((screen_width - width) // 2, 0)
        pos_y = max((screen_height - height) // 2, 0)
        self.geometry(f"{width}x{height}+{pos_x}+{pos_y}")

    def apply_theme(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        self.option_add("*Font", ("Microsoft YaHei UI", 10))
        style.configure("TButton", padding=(10, 6))
        style.configure("TLabelframe.Label", font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Treeview", rowheight=24)
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 10, "bold"))

    def set_app_icon(self):
        base_dir = os.path.dirname(__file__)
        candidates = [
            os.path.join(base_dir, "app.ico"),
            os.path.join(base_dir, "icon.ico"),
            os.path.join(base_dir, "favicon.ico"),
        ]
        for icon_path in candidates:
            if os.path.exists(icon_path):
                try:
                    self.iconbitmap(icon_path)
                except tk.TclError:
                    pass
                break

    def _build_prefix_suffix(self, parent):
        frame = ttk.Frame(parent)
        ttk.Label(frame, text="前缀").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.prefix_var, width=20).grid(row=0, column=1, padx=8, pady=6)
        ttk.Label(frame, text="后缀").grid(row=0, column=2, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.suffix_var, width=20).grid(row=0, column=3, padx=8, pady=6)
        return frame

    def _build_sequence(self, parent):
        frame = ttk.Frame(parent)
        ttk.Label(frame, text="前缀").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.seq_prefix_var, width=18).grid(row=0, column=1, padx=8, pady=6)
        ttk.Label(frame, text="后缀").grid(row=0, column=2, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.seq_suffix_var, width=18).grid(row=0, column=3, padx=8, pady=6)
        ttk.Label(frame, text="起始值").grid(row=0, column=4, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.seq_start_var, width=8).grid(row=0, column=5, padx=8, pady=6)
        ttk.Label(frame, text="位数").grid(row=0, column=6, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.seq_width_var, width=6).grid(row=0, column=7, padx=8, pady=6)
        return frame

    def _build_replace(self, parent):
        frame = ttk.Frame(parent)
        ttk.Label(frame, text="查找").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.find_var, width=28).grid(row=0, column=1, padx=8, pady=6)
        ttk.Label(frame, text="替换").grid(row=0, column=2, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.replace_var, width=28).grid(row=0, column=3, padx=8, pady=6)
        return frame

    def _build_case(self, parent):
        frame = ttk.Frame(parent)
        ttk.Label(frame, text="模式").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        for idx, label in enumerate(["小写", "大写", "标题"]):
            ttk.Radiobutton(frame, text=label, value=label, variable=self.case_var).grid(
                row=0, column=1 + idx, padx=8, pady=6
            )
        return frame

    def _build_translate(self, parent):
        frame = ttk.Frame(parent)
        ttk.Label(frame, text="接口地址").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.translate_url_var, width=50).grid(row=0, column=1, padx=8, pady=6)
        ttk.Label(frame, text="API Key").grid(row=1, column=0, padx=8, pady=6, sticky="w")
        ttk.Entry(frame, textvariable=self.translate_key_var, width=50, show="*").grid(
            row=1, column=1, padx=8, pady=6
        )
        return frame

    def show_strategy_frame(self):
        for frame in self.strategy_frames.values():
            frame.grid_forget()
        frame = self.strategy_frames.get(self.strategy_var.get())
        if frame:
            frame.grid(row=1, column=0, columnspan=8, padx=8, pady=8, sticky="w")

    def choose_folder(self):
        path = filedialog.askdirectory()
        if not path:
            return
        self.folder_var.set(path)
        self.load_files()

    def load_files(self):
        folder = self.folder_var.get().strip()
        if not folder or not os.path.isdir(folder):
            self.status_var.set("请选择有效文件夹")
            return
        include_exts = self.parse_extensions(self.include_ext_var.get())
        exclude_exts = self.parse_extensions(self.exclude_ext_var.get())
        items = []
        if self.recursive_var.get():
            for root, _, files in os.walk(folder):
                for name in files:
                    if self.skip_hidden_var.get() and name.startswith("."):
                        continue
                    base, ext = os.path.splitext(name)
                    if include_exts and ext.lower() not in include_exts:
                        continue
                    if exclude_exts and ext.lower() in exclude_exts:
                        continue
                    path = os.path.join(root, name)
                    items.append(
                        {
                            "name": name,
                            "base": base,
                            "ext": ext,
                            "path": path,
                            "dir": root,
                        }
                    )
        else:
            with os.scandir(folder) as it:
                for entry in it:
                    if entry.is_file():
                        name = entry.name
                        if self.skip_hidden_var.get() and name.startswith("."):
                            continue
                        base, ext = os.path.splitext(name)
                        if include_exts and ext.lower() not in include_exts:
                            continue
                        if exclude_exts and ext.lower() in exclude_exts:
                            continue
                        items.append(
                            {
                                "name": name,
                                "base": base,
                                "ext": ext,
                                "path": entry.path,
                                "dir": folder,
                            }
                        )
        items.sort(key=lambda x: x["name"].lower())
        self.file_items = items
        self.status_var.set(f"已加载 {len(items)} 个文件")
        self.preview_items = []
        self.refresh_table()

    def preview(self):
        if not self.file_items:
            self.load_files()
        if not self.file_items:
            messagebox.showinfo("提示", "文件夹中没有可处理的文件")
            return
        strategy = self.strategy_var.get()
        new_bases = self.build_new_bases(strategy)
        if new_bases is None:
            return
        sanitized_bases = []
        invalid_flags = []
        for idx, base in enumerate(new_bases):
            cleaned, changed = self.sanitize_base(base)
            if not cleaned:
                cleaned = f"文件_{idx + 1}"
                changed = True
            sanitized_bases.append(cleaned)
            invalid_flags.append(changed)
        new_names = []
        for item, new_base in zip(self.file_items, sanitized_bases):
            new_names.append(new_base + item["ext"])
        final_names, conflict_flags = self.ensure_unique_per_dir(new_names)
        self.preview_items = []
        conflict_count = 0
        invalid_count = 0
        for item, new_name, conflict, invalid in zip(
            self.file_items, final_names, conflict_flags, invalid_flags
        ):
            display_original = self.build_display_name(item["path"])
            display_new = self.build_display_name(os.path.join(item["dir"], new_name))
            if conflict:
                conflict_count += 1
            if invalid:
                invalid_count += 1
            if conflict and invalid:
                status = "冲突与非法字符"
                reason = "重名冲突+非法字符"
            elif conflict:
                status = "冲突已调整"
                reason = "重名冲突"
            elif invalid:
                status = "非法字符已替换"
                reason = "非法字符"
            else:
                status = "待执行"
                reason = ""
            self.preview_items.append(
                {
                    "original_path": item["path"],
                    "original_name": display_original,
                    "new_name": new_name,
                    "display_new": display_new,
                    "status": status,
                    "reason": reason,
                    "dir": item["dir"],
                }
            )
        self.status_var.set(
            f"预览完成 {len(self.preview_items)} 项，冲突 {conflict_count}，非法字符 {invalid_count}"
        )
        self.refresh_table()

    def build_new_bases(self, strategy):
        bases = [item["base"] for item in self.file_items]
        if strategy == "前后缀":
            return [self.prefix_var.get() + base + self.suffix_var.get() for base in bases]
        if strategy == "编号":
            try:
                start = int(self.seq_start_var.get())
                width = int(self.seq_width_var.get())
            except ValueError:
                messagebox.showerror("错误", "编号起始值和位数必须为数字")
                return None
            result = []
            index = start
            for _ in bases:
                num = str(index).zfill(width)
                result.append(self.seq_prefix_var.get() + num + self.seq_suffix_var.get())
                index += 1
            return result
        if strategy == "替换":
            find_text = self.find_var.get()
            replace_text = self.replace_var.get()
            return [base.replace(find_text, replace_text) for base in bases]
        if strategy == "大小写规范化":
            mode = self.case_var.get()
            if mode == "小写":
                return [base.lower() for base in bases]
            if mode == "大写":
                return [base.upper() for base in bases]
            return [base.title() for base in bases]
        if strategy == "翻译为中文":
            return self.translate_bases(bases)
        return bases

    def translate_bases(self, bases):
        url = self.translate_url_var.get().strip()
        if not url:
            messagebox.showerror("错误", "请填写翻译接口地址")
            return None
        payload = json.dumps({"texts": bases}, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        key = self.translate_key_var.get().strip()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                data = response.read().decode("utf-8")
            result = json.loads(data)
        except (urllib.error.URLError, json.JSONDecodeError):
            messagebox.showerror("错误", "翻译接口调用失败")
            return None
        translations = None
        if isinstance(result, dict):
            if "translations" in result and isinstance(result["translations"], list):
                translations = result["translations"]
            elif "data" in result and isinstance(result["data"], list):
                translations = []
                for item in result["data"]:
                    if isinstance(item, dict):
                        translations.append(item.get("translation") or item.get("text") or "")
                    else:
                        translations.append(str(item))
        if not translations or len(translations) != len(bases):
            messagebox.showerror("错误", "翻译结果格式不符合预期")
            return None
        return translations

    def ensure_unique_per_dir(self, names):
        used = {}
        result = []
        flags = []
        for item, name in zip(self.file_items, names):
            directory = item["dir"]
            if directory not in used:
                used[directory] = set()
            local_used = used[directory]
            candidate = name
            changed = False
            if candidate in local_used:
                base, ext = os.path.splitext(candidate)
                index = 1
                while True:
                    candidate = f"{base}_{index}{ext}"
                    if candidate not in local_used:
                        break
                    index += 1
                changed = True
            local_used.add(candidate)
            result.append(candidate)
            flags.append(changed)
        return result, flags

    def refresh_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for item in self.preview_items:
            self.tree.insert("", "end", values=(item["original_name"], item["display_new"], item["status"]))

    def apply_rename(self):
        if not self.preview_items:
            self.preview()
        if not self.preview_items:
            return
        if not messagebox.askyesno("确认", "确定执行批量改名吗？"):
            return
        mappings = []
        staged = []
        try:
            for item in self.preview_items:
                original_path = item["original_path"]
                target_dir = item["dir"]
                temp_name = f".tmp_{uuid.uuid4().hex}{os.path.splitext(original_path)[1]}"
                temp_path = os.path.join(target_dir, temp_name)
                os.rename(original_path, temp_path)
                staged.append(
                    {
                        "original_path": original_path,
                        "temp_path": temp_path,
                        "new_path": os.path.join(target_dir, item["new_name"]),
                    }
                )
        except OSError:
            for stage in staged:
                if os.path.exists(stage["temp_path"]):
                    os.rename(stage["temp_path"], stage["original_path"])
            messagebox.showerror("错误", "改名过程中出现问题，已回滚")
            return
        try:
            for stage, preview in zip(staged, self.preview_items):
                os.rename(stage["temp_path"], stage["new_path"])
                preview["status"] = "已完成"
                mappings.append(
                    {
                        "original_path": stage["original_path"],
                        "new_path": stage["new_path"],
                        "status": "renamed",
                        "reason": "",
                    }
                )
        except OSError:
            for stage in staged:
                if os.path.exists(stage["temp_path"]):
                    os.rename(stage["temp_path"], stage["original_path"])
                elif os.path.exists(stage["new_path"]):
                    os.rename(stage["new_path"], stage["original_path"])
            messagebox.showerror("错误", "执行失败，已尽力回滚")
            return
        self.last_mapping = mappings
        self.last_mapping_file = self.save_mapping_file(mappings)
        if self.last_mapping_file:
            self.status_var.set(f"改名完成 {len(mappings)} 项，清单已保存")
        else:
            self.status_var.set(f"改名完成 {len(mappings)} 项")
        self.load_files()
        self.refresh_table()

    def rollback(self):
        if not self.last_mapping:
            messagebox.showinfo("提示", "暂无可回滚记录，请使用清单回滚")
            return
        if not messagebox.askyesno("确认", "确定回滚上一次改名吗？"):
            return
        staged = []
        try:
            for record in self.last_mapping:
                if record["status"] != "renamed":
                    continue
                current_path = record["new_path"]
                if not os.path.exists(current_path):
                    continue
                target_dir = os.path.dirname(current_path)
                temp_name = f".tmp_{uuid.uuid4().hex}{os.path.splitext(current_path)[1]}"
                temp_path = os.path.join(target_dir, temp_name)
                os.rename(current_path, temp_path)
                staged.append(
                    {
                        "original_path": record["original_path"],
                        "temp_path": temp_path,
                    }
                )
        except OSError:
            for stage in staged:
                if os.path.exists(stage["temp_path"]):
                    os.rename(stage["temp_path"], stage["original_path"])
            messagebox.showerror("错误", "回滚过程中出现问题")
            return
        try:
            for stage in staged:
                os.rename(stage["temp_path"], stage["original_path"])
        except OSError:
            messagebox.showerror("错误", "回滚失败，请检查文件状态")
            return
        self.status_var.set("回滚完成")
        self.load_files()

    def rollback_from_file(self):
        file_path = filedialog.askopenfilename(
            title="选择清单文件",
            filetypes=[("JSON 文件", "*.json"), ("CSV 文件", "*.csv")],
        )
        if not file_path:
            return
        records = self.load_mapping_file(file_path)
        if not records:
            messagebox.showerror("错误", "清单解析失败或为空")
            return
        if not messagebox.askyesno("确认", "确定根据清单执行回滚吗？"):
            return
        success = self.rollback_by_records(records)
        if success:
            self.status_var.set("清单回滚完成")
            self.load_files()

    def export_mapping(self):
        records = self.last_mapping
        if not records:
            records = [
                {
                    "original_path": item["original_path"],
                    "new_path": os.path.join(item["dir"], item["new_name"]),
                    "status": item["status"],
                    "reason": item["reason"],
                }
                for item in self.preview_items
            ]
        if not records:
            messagebox.showinfo("提示", "暂无可导出的清单")
            return
        file_path = filedialog.asksaveasfilename(
            title="导出清单",
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json"), ("CSV 文件", "*.csv")],
        )
        if not file_path:
            return
        if file_path.lower().endswith(".csv"):
            with open(file_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["original_path", "new_path", "status", "reason"])
                writer.writeheader()
                writer.writerows(records)
        else:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
        self.status_var.set("导出完成")

    def save_mapping_file(self, records):
        folder = self.folder_var.get().strip()
        if not folder:
            return ""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(folder, f"rename_mapping_{timestamp}.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
        except OSError:
            return ""
        return file_path

    def open_mapping_file(self):
        file_path = self.last_mapping_file
        if not file_path or not os.path.exists(file_path):
            messagebox.showinfo("提示", "暂无可打开的清单文件")
            return
        try:
            os.startfile(file_path)
        except OSError:
            messagebox.showerror("错误", "无法打开清单文件")

    def clear_preview(self):
        self.preview_items = []
        self.refresh_table()
        self.status_var.set("已清空预览")

    def show_user_guide(self):
        if self.guide_window and self.guide_window.winfo_exists():
            self.guide_window.deiconify()
            self.guide_window.lift()
            self.guide_window.focus_force()
            return
        self.guide_window = tk.Toplevel(self)
        self.guide_window.title("使用说明")
        self.guide_window.geometry("780x560")
        self.guide_window.minsize(700, 500)
        top_bar = ttk.Frame(self.guide_window)
        top_bar.pack(fill="x", padx=12, pady=(12, 0))
        ttk.Label(top_bar, text="说明模式").pack(side="left")
        mode_combo = ttk.Combobox(
            top_bar,
            textvariable=self.guide_mode_var,
            values=["新手模式", "高级模式"],
            state="readonly",
            width=12,
        )
        mode_combo.pack(side="left", padx=8)
        mode_combo.bind("<<ComboboxSelected>>", lambda _e: self.update_guide_text())
        container = ttk.Frame(self.guide_window)
        container.pack(fill="both", expand=True, padx=12, pady=12)
        text = tk.Text(container, wrap="word")
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.guide_text_widget = text
        self.update_guide_text()
        text.configure(state="disabled")
        bottom = ttk.Frame(self.guide_window)
        bottom.pack(fill="x", padx=12, pady=(0, 12))
        ttk.Button(bottom, text="复制说明", command=self.copy_user_guide).pack(side="left")
        ttk.Button(bottom, text="关闭", command=self.guide_window.destroy).pack(side="right")
        self.guide_window.bind("<Destroy>", self.on_guide_window_destroy)

    def on_guide_window_destroy(self, _event):
        self.guide_window = None
        self.guide_text_widget = None

    def copy_user_guide(self):
        content = self.get_user_guide_text()
        self.clipboard_clear()
        self.clipboard_append(content)
        self.status_var.set(f"{self.guide_mode_var.get()}说明已复制到剪贴板")

    def update_guide_text(self):
        if not self.guide_text_widget:
            return
        self.guide_text_widget.configure(state="normal")
        self.guide_text_widget.delete("1.0", "end")
        self.guide_text_widget.insert("1.0", self.get_user_guide_text())
        self.guide_text_widget.configure(state="disabled")

    def get_user_guide_text(self):
        if self.guide_mode_var.get() == "高级模式":
            return self.get_advanced_guide_text()
        return self.get_beginner_guide_text()

    def get_beginner_guide_text(self):
        return """批量改名工具使用说明（新手模式）

一、快速上手
1. 点击“选择文件夹”，选择需要处理的目录。
2. 在“扫描范围”里设置包含/排除扩展名。
3. 选择命名策略并填写参数。
4. 点击“预览”确认新文件名。
5. 点击“执行改名”完成批量处理。

二、扫描范围说明
1. 包含扩展名：只处理指定后缀，支持逗号或分号分隔，例如：jpg,png;webp
2. 排除扩展名：跳过指定后缀，例如：json,txt
3. 包含子目录：勾选后会递归扫描子文件夹。
4. 忽略隐藏文件：勾选后跳过以 . 开头的文件。

三、命名策略说明
1. 前后缀：新文件名 = 前缀 + 原文件主名 + 后缀
2. 编号：按起始值和位数生成连续编号
3. 替换：将文件主名中的查找内容替换为目标内容
4. 大小写规范化：支持小写、大写、标题格式
5. 翻译为中文：调用你配置的翻译接口批量转换文件主名

四、预览与冲突处理
1. 预览表会展示“原文件名/新文件名/状态”。
2. 出现重名时会自动追加 _1、_2 等后缀。
3. 出现非法字符时会自动替换为下划线。

五、回滚与清单
1. 每次执行改名后会自动生成 rename_mapping_时间戳.json。
2. “回滚”用于撤销本次运行中的上一次改名。
3. “清单回滚”可选择历史 JSON/CSV 清单执行回滚。
4. “导出清单”可导出当前映射，便于审计和留档。

六、建议与注意事项
1. 正式目录操作前建议先在测试目录试跑。
2. 先预览再执行，避免参数误填造成批量误改。
3. 请保留清单文件，便于后续快速回滚。
4. 对系统目录和受保护目录操作前确认权限。
"""

    def get_advanced_guide_text(self):
        return """批量改名工具使用说明（高级模式）

一、扫描与过滤策略
1. 包含扩展名和排除扩展名支持逗号/分号分隔，内部统一转为小写后缀集合。
2. 包含子目录会对目录执行递归扫描，未勾选时仅处理当前目录文件。
3. 忽略隐藏文件仅针对以 . 开头的文件名生效。

二、命名规则细节
1. 预览阶段只变更文件主名，扩展名保持不变。
2. 前后缀规则是直接拼接，不会自动添加分隔符。
3. 编号规则按起始值递增并使用位数左侧补零。
4. 替换规则是主名字符串替换，不处理扩展名。
5. 大小写规范化提供 lower/upper/title 三种处理方式。

三、冲突与合法性
1. 非法字符 <>:\"/\\|?* 会替换为下划线。
2. 清理后为空名时，会自动生成 文件_序号。
3. 同目录重名时自动追加 _1、_2 直到唯一。

四、执行与回滚机制
1. 执行改名采用两阶段流程：先改临时名，再改目标名。
2. 执行中异常会触发回退，尽量恢复到原始文件名。
3. 回滚支持“上次改名回滚”和“按清单回滚”两种入口。
4. 清单记录字段为 original_path/new_path/status/reason。

五、进阶使用建议
1. 先用“包含扩展名”缩小处理范围，再逐步扩大到全量目录。
2. 高风险批量改名前先导出清单，执行后立即抽样核对结果。
3. 如需多轮改名，建议每轮都先预览并单独保留对应清单。
"""

    def load_mapping_file(self, file_path):
        if file_path.lower().endswith(".csv"):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    records = []
                    for row in reader:
                        records.append(
                            {
                                "original_path": row.get("original_path", ""),
                                "new_path": row.get("new_path", ""),
                                "status": row.get("status", ""),
                                "reason": row.get("reason", ""),
                            }
                        )
            except OSError:
                return []
        else:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError):
                return []
            if isinstance(data, dict):
                records = data.get("records", [])
            else:
                records = data
        return self.normalize_records(records)

    def normalize_records(self, records):
        normalized = []
        if not isinstance(records, list):
            return normalized
        for record in records:
            if not isinstance(record, dict):
                continue
            original_path = record.get("original_path")
            new_path = record.get("new_path")
            status = record.get("status", "renamed")
            if not original_path or not new_path:
                continue
            normalized.append(
                {
                    "original_path": original_path,
                    "new_path": new_path,
                    "status": status,
                    "reason": record.get("reason", ""),
                }
            )
        return normalized

    def rollback_by_records(self, records):
        staged = []
        try:
            for record in records:
                if record.get("status") != "renamed":
                    continue
                current_path = record.get("new_path")
                original_path = record.get("original_path")
                if not current_path or not original_path:
                    continue
                if not os.path.exists(current_path):
                    continue
                target_dir = os.path.dirname(current_path)
                temp_name = f".tmp_{uuid.uuid4().hex}{os.path.splitext(current_path)[1]}"
                temp_path = os.path.join(target_dir, temp_name)
                os.rename(current_path, temp_path)
                staged.append(
                    {
                        "original_path": original_path,
                        "temp_path": temp_path,
                    }
                )
        except OSError:
            for stage in staged:
                if os.path.exists(stage["temp_path"]):
                    os.rename(stage["temp_path"], stage["original_path"])
            messagebox.showerror("错误", "回滚过程中出现问题")
            return False
        try:
            for stage in staged:
                os.rename(stage["temp_path"], stage["original_path"])
        except OSError:
            messagebox.showerror("错误", "回滚失败，请检查文件状态")
            return False
        return True

    def build_display_name(self, path):
        root = self.folder_var.get().strip()
        if root and path.startswith(root):
            rel = os.path.relpath(path, root)
            return rel.replace("\\", "/")
        return os.path.basename(path)

    def parse_extensions(self, text):
        raw = [part.strip().lower() for part in text.replace(";", ",").split(",")]
        exts = set()
        for part in raw:
            if not part:
                continue
            if not part.startswith("."):
                part = "." + part
            exts.add(part)
        return exts

    def sanitize_base(self, base):
        invalid_chars = '<>:"/\\|?*'
        cleaned = "".join("_" if ch in invalid_chars else ch for ch in base)
        cleaned = cleaned.strip().rstrip(" .")
        return cleaned, cleaned != base

    def get_build_time_text(self):
        try:
            if getattr(sys, "frozen", False):
                target = sys.executable
            else:
                target = __file__
            stamp = os.path.getmtime(target)
            return datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M:%S")
        except OSError:
            return "未知"

    def report_callback_exception(self, exc, val, tb):
        detail = "".join(traceback.format_exception(exc, val, tb))
        self.status_var.set("发生异常，请查看错误提示")
        messagebox.showerror("程序异常", f"{val}\n\n{detail}")


if __name__ == "__main__":
    app = RenameApp()
    app.mainloop()
