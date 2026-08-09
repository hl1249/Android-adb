# ADB & scrcpy 控制台

双击 `启动ADB-scrcpy控制台.bat` 即可打开图形界面。

如需生成可独立分发的 EXE，双击 `build_exe.bat`。生成的 `dist/ADB-scrcpy控制台.exe` 已内置 ADB、scrcpy、scrcpy-server 和所需 DLL；首次运行时会临时释放这些文件，关闭程序后由系统自动清理。

功能包括：检测 USB/无线设备、清空所有设备（断开无线会话并停止 ADB）、通过 `IP:端口` 无线连接、固定 5555 端口（在 USB 设备上执行 ADB TCP/IP）、自动无线连接（从 USB 设备获取 Wi‑Fi IP，并在 5555 被占用时依次尝试 5556–5565）、断开有线设备（停止 ADB 服务）、唤醒/锁定屏幕、截图，以及带码率/分辨率设置的 scrcpy 投屏。投屏固定使用兼容模式：`--no-audio --render-driver=opengl`。

USB 连接手机时，请在手机的开发者选项中打开“USB 调试”，并在首次连接时确认授权。无线调试请先在手机开发者选项里配对或启用无线调试，再在界面输入设备给出的 `IP:端口`。
