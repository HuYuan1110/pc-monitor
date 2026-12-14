[README_v4.8.0_最终版.md](https://github.com/user-attachments/files/36347831/README_v4.8.0_.md)


## 致谢# Sentry 电脑监测 Pro

> **当前版本 v4.8.0** · 局域网实时电脑状态监测 · 数据不出内网

在电脑上运行一个轻量服务，手机通过同一 WiFi 连接，即可实时查看 CPU、GPU、内存、磁盘、网络、电池、温度、功耗、进程、游戏帧率等运行指标。

---

## 功能特性

- **实时推送**：基于 SSE 服务器主动推送，无轮询延迟；刷新间隔可选 0.5s / 1s / 2s / 3s / 5s / 10s
- **全面指标**：CPU（占用/频率/每核心）、GPU（占用/显存/频率）、内存、磁盘（速度/容量）、网络（上下行/连接数/Ping）、电池、温度、功耗、进程
- **游戏帧率**：集成 Intel PresentMon，可采集游戏 FPS / 平均 / 1% Low / 帧时间（需管理员）
- **驾驶舱大屏**：横屏沉浸布局，指标卡 + 快捷操作键，支持左右翻页
- **液态玻璃界面**：卡片背景模糊、边缘高光、环境光反射，冰紫蓝配色
- **阈值告警 / 历史曲线 / 在播音乐 / 天气 / 中英双语**
- **两种连接模式**：家庭模式（HTTP 直连，快）、公共网络安全模式（HTTPS + 连接密码 + 扫码配对），顶部显示连接是否加密
- **数据不出内网**：所有数据仅在本地局域网传输

---

## 目录结构

| 路径 | 说明 |
|---|---|
| `pc-service/agent.py` | 电脑端服务核心（HTTP/SSE + 所有数据采集） |
| `pc-service/secure.py` | 安全模式：自签证书、连接密码、扫码配对、鉴权 |
| `pc-service/lhm_guard.py` | 硬件监控进程生命周期守护（关服务自动退出） |
| `pc-service/dashboard.html` | 网页版界面（浏览器直接访问服务时显示） |
| `pc-service/config.json` | 端口、刷新间隔、告警阈值、帧率开关等配置 |
| `pc-service/requirements.txt` | Python 依赖清单 |
| `pc-service/启动服务_稳定版.bat` | 电脑端启动入口（自动提权，可见窗口，关窗口即停服务） |
| `pc-service/verify_fps.py` | 帧率采集自检脚本 |
| `mobile-app/www/index.html` | 手机 APP 全部界面（单文件 HTML/CSS/JS） |
| `mobile-app/android/` | Capacitor Android 工程 |
| `mobile-app/build_apk.sh` | APK 打包脚本 |
| `PROJECT_MEMORY.md` | **项目完整记忆文档**（架构/构建/踩坑），数据丢失后读它即可继续开发 |

---

## 快速开始

### 方式一：下载成品（推荐，最简单）

到本仓库的 **Releases** 页面下载：
- `Sentry-电脑端安装包_v4.8.0.zip`（已内置 Python 运行环境，无需自己装依赖）
- `Sentry_v4.8.0.apk`（手机 APP）

电脑端解压后双击「启动服务.bat」，保持窗口开启；手机装 APK。

### 方式二：从源码运行

**电脑端：**
1. 安装 Python 3.9+（建议 3.13），勾选 "Add Python to PATH"
2. 安装依赖：
   ```bash
   pip install -r pc-service/requirements.txt
   ```
3. 右键 `pc-service/启动服务_稳定版.bat` → **以管理员身份运行**，UAC 弹窗点「是」
4. 启动后会出现一个黑色服务窗口（**关闭它即停止服务**），窗口内会打印手机访问地址，例如 `http://192.168.1.10:8888`

> 温度、功耗、帧率等数据需要管理员权限与额外工具：
> - 温度/功耗：把 LibreHardwareMonitor 放到 `pc-service/tools/LibreHardwareMonitor/`（可选，缺失时显示 N/A）
> - 帧率：把 PresentMon 放到 `pc-service/tools/PresentMon/`（可选，缺失时帧率不可用）

**手机端：**
- **网页方式**：手机连同一 WiFi，浏览器打开电脑打印的地址（如 `http://192.168.1.10:8888`），用「添加到主屏幕」即可当 APP 用
- **APK 方式**：安装 Releases 里的 `Sentry_v4.8.0.apk`，在设置里填电脑 IP，端口默认 8888

> 首次连接若被防火墙拦截，请放行 TCP 8888 端口。

---

## 配置说明

配置文件：`pc-service/config.json`

| 字段 | 说明 |
|---|---|
| `interval` | 采样/刷新间隔（秒） |
| `alerts_enabled` | 是否开启阈值告警 |
| `fps_enabled` | 是否开启游戏帧率采集 |
| `fps_process_name` | 帧率采集指定的进程名，留空为自动识别 |
| `thresholds` | 各项告警阈值（CPU/GPU 温度、占用率、内存、磁盘剩余、电池等） |

> 家庭模式与安全模式可在手机 APP 设置页切换；安全模式首次连接需在电脑端窗口查看随机密码或扫码配对。

---

## 刷新间隔说明

采用 SSE（Server-Sent Events）服务器主动推送，非轮询：电脑每次采样完立即推给手机，无请求往返延迟。
档位 实时 0.5s / 1s / 2s / 3s / 5s / 10s 精确匹配设定值。
实现上采用分层采集：实时指标走毫秒级快路径，变化缓慢的数据（进程列表等）在独立进程低频采集，避免阻塞推送。

---

## 权限说明

| 功能 | 是否需管理员 |
|---|---|
| CPU / 内存 / 网络 / 磁盘 / GPU 基本指标 | 否 |
| 温度 / 功耗（LibreHardwareMonitor / WMI） | 是 |
| 游戏帧率（PresentMon / ETW） | 是 |
| 防火墙放行 8888 端口 | 是（仅首次） |

---

## 技术栈

- **后端**：Python 标准库 `http.server` + 多线程，psutil / WMI / pywin32 采集，SQLite 存历史，SSE 推送
- **安全模式**：cryptography 自签证书 + 随机连接密码，HTTPS 无明文回退
- **进程守护**：Windows Job Object（ctypes）绑定硬件监控进程，服务退出自动清理
- **手机端**：单文件 HTML/CSS/JS，Capacitor 8 打包 Android
- **在播信息**：WinRT `GlobalSystemMediaTransportControls`
- **硬件监控**：LibreHardwareMonitor（温度/功耗）、Intel PresentMon（帧率）
- **无前端框架、无构建步骤、无外部 CDN**，可完全离线运行

---

## 从源码构建 APK

```bash
cd mobile-app
npm install
npx cap sync android
cd android && ./gradlew.bat assembleDebug
```

产物在 `mobile-app/android/app/build/outputs/apk/debug/app-debug.apk`。
需要 JDK 21 + Android SDK（platforms;android-36 / build-tools 36.0.0）。

升版本：在仓库根目录运行 `python version_bump.py 4.9.0`（自动同步所有版本号与 versionCode）。

---

## 许可

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE)。


- [psutil](https://github.com/giampaolo/psutil) — 跨平台系统信息
- [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) — 硬件传感器
- [Capacitor](https://capacitorjs.com/) — 跨平台 APP 打包
