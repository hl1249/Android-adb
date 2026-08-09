"""ADB 与 scrcpy 图形控制台（无需第三方依赖）。"""

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText


# PyInstaller 单文件模式下，工具会被释放到临时目录；普通 Python 运行时则使用脚本目录。
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ADB = ROOT / "platform-tools-latest-windows" / "platform-tools" / "adb.exe"
SCRCPY = ROOT / "scrcpy-win64-v4.1" / "scrcpy-win64-v4.1" / "scrcpy.exe"
if not ADB.exists():
    ADB = ROOT / "scrcpy-win64-v4.1" / "scrcpy-win64-v4.1" / "adb.exe"
CONFIG_FILE = Path(os.environ.get("APPDATA", str(Path.home()))) / "ADB-scrcpy控制台" / "wireless_history.json"


class AdbScrcpyApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ADB & scrcpy 控制台")
        self.geometry("860x620")
        self.minsize(720, 500)
        self.output_queue = queue.Queue()
        self.device_var = tk.StringVar()
        self.address_var = tk.StringVar()
        self.wireless_history = self._load_wireless_history()
        self.bitrate_var = tk.StringVar(value="8M")
        self.max_size_var = tk.StringVar(value="1920")
        self.screen_off_var = tk.BooleanVar(value=False)
        self.always_on_top_var = tk.BooleanVar(value=False)
        self._build_ui()
        self.after(100, self._drain_output)
        self.refresh_devices()

    def _build_ui(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        tools = ttk.LabelFrame(outer, text="工具状态", padding=8)
        tools.pack(fill="x")
        adb_status = "✓" if ADB.exists() else "✗"
        scrcpy_status = "✓" if SCRCPY.exists() else "✗"
        ttk.Label(tools, text=f"ADB {adb_status}  {ADB}").pack(anchor="w")
        ttk.Label(tools, text=f"scrcpy {scrcpy_status}  {SCRCPY}").pack(anchor="w")

        device_box = ttk.LabelFrame(outer, text="当前选中设备", padding=8)
        device_box.pack(fill="x", pady=(10, 0))
        ttk.Label(device_box, text="当前设备：").grid(row=0, column=0, sticky="w")
        self.device_combo = ttk.Combobox(device_box, textvariable=self.device_var, state="readonly")
        self.device_combo.grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(device_box, text="刷新设备", command=self.refresh_devices).grid(row=0, column=2)
        ttk.Button(device_box, text="清空所有设备", command=self.clear_all_devices).grid(row=0, column=3, padx=(5, 0))

        ttk.Label(device_box, text="无线地址：").grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.address_combo = ttk.Combobox(device_box, textvariable=self.address_var, values=self.wireless_history)
        self.address_combo.grid(row=1, column=1, sticky="ew", padx=6, pady=(8, 0))
        wireless_buttons = ttk.Frame(device_box)
        wireless_buttons.grid(row=1, column=2, pady=(8, 0))
        ttk.Button(wireless_buttons, text="连接", command=self.connect_wireless).pack(side="left")
        ttk.Button(wireless_buttons, text="断开", command=self.disconnect_wireless).pack(side="left", padx=(5, 0))
        self.auto_wireless_button = ttk.Button(wireless_buttons, text="自动无线连接", command=self.auto_wireless_connect)
        self.auto_wireless_button.pack(side="left", padx=(5, 0))
        device_box.columnconfigure(1, weight=1)

        actions = ttk.LabelFrame(outer, text="常用操作", padding=8)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(actions, text="启动 ADB 服务", command=lambda: self.run_adb(["start-server"])).pack(side="left")
        ttk.Button(actions, text="固定 5555 端口", command=self.set_fixed_tcpip_port).pack(side="left", padx=5)
        ttk.Button(actions, text="断开有线（停止 ADB）", command=self.disconnect_wired).pack(side="left", padx=5)
        ttk.Button(actions, text="唤醒屏幕", command=lambda: self.run_adb(["shell", "input", "keyevent", "KEYCODE_WAKEUP"])).pack(side="left", padx=5)
        ttk.Button(actions, text="锁定屏幕", command=lambda: self.run_adb(["shell", "input", "keyevent", "KEYCODE_SLEEP"])).pack(side="left", padx=5)
        ttk.Button(actions, text="截图到桌面", command=self.screenshot).pack(side="left", padx=5)

        mirror = ttk.LabelFrame(outer, text="scrcpy 投屏", padding=8)
        mirror.pack(fill="x", pady=(10, 0))
        ttk.Label(mirror, text="码率：").grid(row=0, column=0, sticky="w")
        ttk.Combobox(mirror, textvariable=self.bitrate_var, values=["2M", "4M", "8M", "12M", "20M"], width=8, state="readonly").grid(row=0, column=1, sticky="w")
        ttk.Label(mirror, text="最大宽度：").grid(row=0, column=2, padx=(15, 0), sticky="w")
        ttk.Combobox(mirror, textvariable=self.max_size_var, values=["1024", "1280", "1920", "2560"], width=8, state="readonly").grid(row=0, column=3, sticky="w")
        ttk.Label(mirror, text="兼容模式：无音频 · OpenGL").grid(row=0, column=4, padx=(15, 0))
        ttk.Checkbutton(mirror, text="关闭手机屏幕", variable=self.screen_off_var).grid(row=0, column=5, padx=(10, 0))
        ttk.Checkbutton(mirror, text="窗口置顶", variable=self.always_on_top_var).grid(row=0, column=6, padx=(10, 0))
        ttk.Button(mirror, text="启动投屏", command=self.start_scrcpy).grid(row=0, column=7, padx=(16, 0))

        log_box = ttk.LabelFrame(outer, text="执行日志", padding=8)
        log_box.pack(fill="both", expand=True, pady=(10, 0))
        ttk.Button(log_box, text="清空日志", command=self.clear_log).pack(anchor="ne", pady=(0, 5))
        self.log = ScrolledText(log_box, height=14, font=("Consolas", 10), state="disabled")
        self.log.pack(fill="both", expand=True)

    def log_line(self, text):
        self.output_queue.put(text)

    def clear_log(self):
        while not self.output_queue.empty():
            self.output_queue.get_nowait()
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    @staticmethod
    def _load_wireless_history():
        try:
            entries = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            return [item for item in entries if isinstance(item, str) and item.strip()][:20]
        except (OSError, ValueError, TypeError):
            return []

    def remember_wireless_address(self, address):
        address = address.strip()
        if not address:
            return
        self.wireless_history = [item for item in self.wireless_history if item != address]
        self.wireless_history.insert(0, address)
        self.wireless_history = self.wireless_history[:20]
        self.address_combo["values"] = self.wireless_history
        try:
            CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(json.dumps(self.wireless_history, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as error:
            self.log_line(f"保存无线历史失败：{error}")

    def _drain_output(self):
        while not self.output_queue.empty():
            self.log.configure(state="normal")
            self.log.insert("end", self.output_queue.get() + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.after(100, self._drain_output)

    def selected_args(self):
        return ["-s", self.device_var.get()] if self.device_var.get() else []

    def execute(self, command, refresh=False):
        def worker():
            self.log_line("> " + subprocess.list2cmdline([str(item) for item in command]))
            try:
                result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
                output = (result.stdout + result.stderr).strip()
                self.log_line(output or f"完成（退出码 {result.returncode}）")
            except OSError as error:
                self.log_line(f"启动失败：{error}")
            if refresh:
                self.after(0, self.refresh_devices)
        threading.Thread(target=worker, daemon=True).start()

    def run_adb(self, args, refresh=False):
        if not ADB.exists():
            messagebox.showerror("找不到 ADB", f"未找到：\n{ADB}")
            return
        self.execute([str(ADB), *self.selected_args(), *args], refresh)

    def refresh_devices(self):
        def worker():
            if not ADB.exists():
                self.log_line(f"找不到 ADB：{ADB}")
                return
            result = subprocess.run([str(ADB), "devices"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            devices = []
            for line in result.stdout.splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 2:
                    serial, state = parts[0], parts[1]
                    connection_type = "无线" if ":" in serial else "有线"
                    devices.append((serial, state, connection_type))
            # “当前设备”可从全部已连接设备中选择；连接方式不再限制设备数量。
            serials = [serial for serial, _, _ in devices]
            self.after(0, lambda: self._set_devices(serials))
            summary = [f"{serial}（{connection_type}，{state}）" for serial, state, connection_type in devices]
            self.log_line("检测到设备：" + (", ".join(summary) if summary else "无"))
        threading.Thread(target=worker, daemon=True).start()

    def _set_devices(self, devices):
        previous = self.device_var.get()
        self.device_combo["values"] = devices
        self.device_var.set(previous if previous in devices else (devices[0] if devices else ""))

    def connect_wireless(self):
        address = self.address_var.get().strip()
        if not address:
            messagebox.showwarning("需要地址", "请输入设备 IP:端口，例如 192.168.1.10:5555")
            return
        self.remember_wireless_address(address)
        self.execute([str(ADB), "connect", address], refresh=True)

    def disconnect_wireless(self):
        address = self.address_var.get().strip()
        self.execute([str(ADB), "disconnect", address] if address else [str(ADB), "disconnect"], refresh=True)

    def disconnect_wired(self):
        if messagebox.askyesno("断开有线设备", "将停止本机 ADB 服务并断开所有已连接设备。\n\nUSB 数据线不会被物理拔除；下次刷新设备会重新启动 ADB。\n\n确定继续吗？"):
            self.execute([str(ADB), "kill-server"], refresh=True)

    def set_fixed_tcpip_port(self):
        """在正常 USB 设备上启用 ADB TCP/IP，并固定监听 5555 端口。"""
        def worker():
            try:
                listing = subprocess.run([str(ADB), "devices"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
                selected = self.device_var.get()
                wired = selected if selected and ":" not in selected else ""
                if not wired:
                    for line in listing.splitlines()[1:]:
                        parts = line.split()
                        if len(parts) >= 2 and parts[1] == "device" and ":" not in parts[0]:
                            wired = parts[0]
                            break
                if not wired:
                    self.log_line("固定端口失败：请先连接并授权一个状态正常的 USB 设备。")
                    return
                command = [str(ADB), "-s", wired, "tcpip", "5555"]
                self.log_line("> " + subprocess.list2cmdline(command))
                result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
                output = (result.stdout + result.stderr).strip()
                if result.returncode == 0:
                    self.log_line(f"已将 {wired} 的 ADB TCP 端口固定为 5555。")
                self.log_line(output or f"完成（退出码 {result.returncode}）")
            except OSError as error:
                self.log_line(f"固定端口失败：{error}")
        threading.Thread(target=worker, daemon=True).start()

    def clear_all_devices(self):
        if not messagebox.askyesno("清空所有设备", "将断开全部无线 ADB 会话、停止 ADB 服务，并清空当前列表。\n\n已插入的 USB 设备会在下次刷新时重新出现。\n\n确定继续吗？"):
            return
        def worker():
            try:
                self.log_line("> " + subprocess.list2cmdline([str(ADB), "disconnect"]))
                disconnected = subprocess.run([str(ADB), "disconnect"], capture_output=True, text=True, encoding="utf-8", errors="replace")
                self.log_line((disconnected.stdout + disconnected.stderr).strip() or "已断开所有无线设备。")
                self.log_line("> " + subprocess.list2cmdline([str(ADB), "kill-server"]))
                subprocess.run([str(ADB), "kill-server"], capture_output=True, text=True, encoding="utf-8", errors="replace")
                self.after(0, self._clear_device_list)
                self.log_line("已清空设备列表并停止 ADB 服务。")
            except OSError as error:
                self.log_line(f"清空设备失败：{error}")
        threading.Thread(target=worker, daemon=True).start()

    def _clear_device_list(self):
        self.device_combo["values"] = []
        self.device_var.set("")
        self.address_var.set("")

    def auto_wireless_connect(self):
        """从 USB 设备启动 TCP/IP，并在 5555 被占用时自动改用后续端口。"""
        if str(self.auto_wireless_button["state"]) == "disabled":
            self.log_line("自动无线连接正在执行，请等待当前操作完成。")
            return
        self.auto_wireless_button.configure(state="disabled")
        def worker():
            try:
                devices = subprocess.run([str(ADB), "devices"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
                selected = self.device_var.get()
                wired = selected if selected and ":" not in selected else ""
                if not wired:
                    for line in devices.splitlines()[1:]:
                        fields = line.split()
                        if len(fields) >= 2 and fields[1] == "device" and ":" not in fields[0]:
                            wired = fields[0]
                            break
                if not wired:
                    self.log_line("自动无线连接失败：未找到状态正常的 USB 设备。")
                    return

                route = subprocess.run([str(ADB), "-s", wired, "shell", "ip", "route", "get", "1.1.1.1"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
                match = re.search(r"\bsrc\s+(\d{1,3}(?:\.\d{1,3}){3})", route)
                if not match:
                    fallback = subprocess.run([str(ADB), "-s", wired, "shell", "ip", "-o", "-4", "addr", "show", "wlan0"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
                    match = re.search(r"\binet\s+(\d{1,3}(?:\.\d{1,3}){3})/", fallback)
                if not match:
                    self.log_line("自动无线连接失败：无法获取手机 Wi‑Fi IP，请确认手机已连接 Wi‑Fi。")
                    return

                phone_ip = match.group(1)
                self.log_line(f"检测到 USB 设备 {wired}，手机 Wi‑Fi IP：{phone_ip}")
                for port in range(5555, 5566):
                    tcpip = subprocess.run([str(ADB), "-s", wired, "tcpip", str(port)], capture_output=True, text=True, encoding="utf-8", errors="replace")
                    result = (tcpip.stdout + tcpip.stderr).strip()
                    self.log_line(f"尝试端口 {port}：{result or '无返回'}")
                    if tcpip.returncode != 0:
                        continue
                    time.sleep(1)
                    address = f"{phone_ip}:{port}"
                    connect = subprocess.run([str(ADB), "connect", address], capture_output=True, text=True, encoding="utf-8", errors="replace")
                    response = (connect.stdout + connect.stderr).strip()
                    self.log_line(f"连接 {address}：{response or '无返回'}")
                    if connect.returncode == 0 and ("connected" in response.lower() or "already connected" in response.lower()):
                        self.after(0, lambda value=address: (self.address_var.set(value), self.remember_wireless_address(value)))
                        self.log_line(f"自动无线连接成功：{address}")
                        self.after(0, self.refresh_devices)
                        return
                    subprocess.run([str(ADB), "disconnect", address], capture_output=True)
                self.log_line("自动无线连接失败：5555–5565 均无法使用。请检查手机与电脑是否在同一 Wi‑Fi。")
            except OSError as error:
                self.log_line(f"自动无线连接失败：{error}")
            finally:
                self.after(0, lambda: self.auto_wireless_button.configure(state="normal"))
        threading.Thread(target=worker, daemon=True).start()

    def start_scrcpy(self):
        if not SCRCPY.exists():
            messagebox.showerror("找不到 scrcpy", f"未找到：\n{SCRCPY}")
            return
        command = [str(SCRCPY), *self.selected_args(), "--video-bit-rate", self.bitrate_var.get(), "--max-size", self.max_size_var.get(), "--no-audio", "--render-driver=opengl"]
        if self.screen_off_var.get():
            command.append("--turn-screen-off")
        if self.always_on_top_var.get():
            command.append("--always-on-top")
        self.log_line("> " + subprocess.list2cmdline(command))
        try:
            subprocess.Popen(command, cwd=str(SCRCPY.parent))
            self.log_line("scrcpy 已启动。")
        except OSError as error:
            self.log_line(f"scrcpy 启动失败：{error}")

    def screenshot(self):
        desktop = Path(os.environ.get("USERPROFILE", str(ROOT))) / "Desktop"
        target = desktop / "android-screenshot.png"
        # exec-out 的二进制输出不适合文本日志，单独写入文件。
        def worker():
            try:
                self.log_line("> " + subprocess.list2cmdline([str(ADB), *self.selected_args(), "exec-out", "screencap", "-p"]))
                with target.open("wb") as file:
                    subprocess.run([str(ADB), *self.selected_args(), "exec-out", "screencap", "-p"], stdout=file, check=True)
                self.log_line(f"截图已保存：{target}")
            except Exception as error:
                self.log_line(f"截图失败：{error}")
        threading.Thread(target=worker, daemon=True).start()


if __name__ == "__main__":
    AdbScrcpyApp().mainloop()
