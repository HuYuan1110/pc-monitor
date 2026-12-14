# Sentry 电脑监测 — 项目完整记忆文档

> **这份文档的用途**：假设本机文件被清空，只要有这个 GitHub 仓库，AI（或开发者）读这一份
> 就能完整理解项目、知道所有文件的作用、能继续改版/加功能/重新打包。**这是项目的"源代码之外
> 最重要的文件"，改动项目时请同步更新它。**
>
> 最后更新：2026-12-15 · 当前版本 **v4.8.0**（versionCode 77）
>
> 说明：本仓库只放「源码 + 项目记忆」（约 2MB），可整个上传 GitHub、几秒传完。
> 成品（电脑端安装包 40MB + APP 4MB）太大不放仓库，单独存桌面 `②-传到GitHub发布页/`，
> 发布时传到 GitHub Releases 页面。上传教程在桌面 `【先看我】怎么上传.txt`（不随仓库上传）。
> `PROJECT_MEMORY.md`（本文件）是核心，电脑文件丢失后读它即可恢复全部上下文。

---

## 一、项目是什么

一套**局域网电脑实时监控**工具，由「电脑端服务程序」+「安卓手机 APP」组成：

- 电脑上运行 Python 服务（默认端口 8888），采集 CPU/GPU/内存/磁盘/网络/电池/进程/帧率等硬件数据；
- 手机 APP 连同一 WiFi 访问电脑，实时显示这些数据（SSE 推送）；
- 两种连接模式：家庭模式（http 直连、快）、公共网络安全模式（HTTPS 自签证书 + 连接密码 + 扫码配对）。

**数据不出内网**（不上传任何服务器）。作者原 GitHub 仓库：`https://github.com/HuYuan1110/pc-monitor`（分支 main=普通版，PCMonitor-Pro=专业版，本项目从 Pro 分支 v3.1.7 派生而来）。

---

## 二、仓库目录结构（本 GitHub 仓库）

```
Sentry-PCMonitor/
├── PROJECT_MEMORY.md             # ★ 本文件：完整项目记忆（给AI/开发者恢复用）
├── CHANGELOG.md                  # 版本变更历史
├── LICENSE                       # 开源协议
├── .gitignore                    # 忽略缓存/本机路径
├── version.json                  # 当前版本号 + versionCode
├── version_bump.py               # 升版本脚本：改版本号并同步所有文件
│
├── pc-service/                   # 【电脑端源码】
│   ├── agent.py                  # ★核心：HTTP/SSE 服务 + 所有数据采集
│   ├── secure.py                 # 安全模式：自签证书生成、连接密码、鉴权、扫码配对
│   ├── lhm_guard.py              # LHM 进程生命周期守护（Job Object）
│   ├── dashboard.html            # 网页版界面（浏览器直接访问电脑端时显示）
│   ├── config.json               # 默认配置（端口/间隔/告警阈值等）
│   ├── requirements.txt          # Python 依赖
│   ├── verify_fps.py             # 帧率采集自检脚本
│   ├── start_lhm_hidden.vbs      # 隐藏启动 LibreHardwareMonitor
│   ├── version.json / CHANGELOG.md / README.md / LICENSE
│   └── tools/                    # 外部工具说明（PresentMon/LibreHardwareMonitor 二进制不入库）
│
├── mobile-app/                   # 【手机端源码】Capacitor + Android
│   ├── www/index.html            # ★核心：手机 APP 全部界面（单文件 HTML/CSS/JS）
│   ├── package.json / capacitor.config.json
│   ├── build_apk.sh / gen_icons.py
│   └── android/                  # 完整 Android 工程（已排除 build 缓存和 local.properties）
│       └── app/src/main/java/com/pcmonitor/app/
│           ├── MainActivity.java         # 返回键拦截（OnBackPressedCallback）
│           └── SecureWebViewClient.java  # 局域网自签证书放行（公网仍严格校验）
│
```

> **成品不放本仓库**：大文件塞进仓库会让上传极慢，故分开放：
> 桌面 `②-传到GitHub发布页/` 里有两个文件，发布时上传到 GitHub 仓库的 **Releases** 页面：
> `Sentry-电脑端安装包_v4.8.0.zip`（40MB，含电脑端运行环境+启动脚本，**不含 APP**，解压双击即用）和
> `Sentry_v4.8.0.apk`（APP，单独发布）。本仓库只放源码 + 记忆，约 2MB。

**最关键的两个文件**：`pc-service/agent.py`（后端一切）和 `mobile-app/www/index.html`（前端一切）。绝大多数改版只改这两个。

---

## 三、电脑端 agent.py 架构（改后端必读）

语言 Python 3.13，单文件约 4500 行。核心结构：

- `APP_VERSION = "4.8.0"`：版本号（version_bump.py 会自动改）。
- `CONFIG` / `config.json`：配置字典，含 `fps_enabled`、`fps_interval`、`alert` 阈值、`fps_process_name` 等。
- `Sampler` 类：采集所有硬件数据，产出 `current_snapshot()`。
  - CPU/GPU/内存/磁盘/进程：主要靠 `psutil`。
  - 温度/功耗/风扇：靠 `LibreHardwareMonitor`（通过 WMI 命名空间 `root\LibreHardwareMonitor` 读取），`collect_lhm()`。
  - 帧率：靠 `Intel PresentMon`，`fps_probe()` / `_presentmon_exe()` / `_download_presentmon()`，从 `tools/PresentMon/PresentMon.exe` 读取 CSV。
- `Handler`（`http.server.BaseHTTPRequestHandler`）：
  - `do_GET` / `do_POST` / `do_OPTIONS`，所有 `/api/*` 端点。
  - `_authorized()`：安全模式鉴权，校验请求头 `X-Sentry-Key` 或 query `key`（家庭模式一律放行）。
  - **`do_OPTIONS` 的 `Access-Control-Allow-Headers` 必须包含 `X-Sentry-Key`**（曾因漏这个导致手机连不上，见踩坑）。
  - `_sse()`：SSE 长连接推送实时快照。
- `main()`：解析 `--secure`（安全模式）、`--port` 参数；初始化安全模式；`server.serve_forever()`。
  - 安全模式用 `ssl.SSLContext.wrap_socket` 把 HTTP 变 HTTPS（无明文回退）。
  - 启动时调用 `lhm_guard.guard()` + 看门狗线程绑定 LHM 进程。

**API 端点**（前端依赖，勿随意改名）：`/api/ping`、`/api/status`、`/api/snapshot`、`/api/config`（GET/POST）、`/api/history`、`/api/processes`、`/api/process/<pid>`、`/api/action`、`/api/stream`（SSE）、`/api/fps_target`、`/api/fps_probe`、`/api/fps/search`、`/api/fps/get`、`/api/pair`（返回扫码配对信息）。

---

## 四、安全模式原理（secure.py + 前端 + APP 三处配合）

- `secure.py`：
  - `ensure_material()`：首次运行生成自签证书（SAN 含全部局域网 IP，10 年有效）+ 随机连接密码（格式 `XXXX-XXXX-XXXX-XXXX`）；存在 agent.py 同目录的 `certs/` 和 `.sentry_password`。**复用不重生成**。
  - Windows 下用 `icacls` 限制私钥/密码文件只当前用户可读。
  - `check_auth()`：用 `secrets.compare_digest` 校验 `X-Sentry-Key` 头或 `?key=` query。
  - `pair_payload()`：扫码二维码内容（`sentry://` 或 JSON，含 ip/port/key）。
- 依赖 `cryptography`（已内置在开箱包的 Python 环境 site-packages，无需外部安装；源码环境用 requirements.txt）。
- 前端 `index.html`：`base()` 按 `localStorage.pc_secure` 返回 http/https；`apiFetch()` 自动注入 `X-Sentry-Key` 头；`apiStreamUrl()` 给 EventSource 加 `?key=`；设置页有模式切换 + 密码输入 + 扫码配对。
- APP `SecureWebViewClient.java`：`onReceivedSslError` 对私有 IP（10/172.16-31/192.168/169.254/127/localhost）`handler.proceed()` 放行自签证书，公网域名仍走系统严格校验。

---

## 五、手机端 index.html 架构（改前端必读）

单文件（约 3800 行），包含全部 HTML/CSS/JS。关键结构：

- CSS 变量在 `:root`；浅色主题 `[data-theme="light"]`。
- **液态玻璃组件**（v4.7 引入，注释 `v4.7.0 液态玻璃`）：`:root` 里 `--lg-*` 变量；`.glass-panel` 类 + `#page-perf .card/.ov` 应用。核心公式：`backdrop-filter: blur(14px) saturate(1.7) brightness(1.05)`、半透明底、边缘高光三件套、左上椭圆高光、主色投影。配色 `#7C3AED→#3B82F6`，折射光 `#A78BFA`。**作用域限定首页，其他页暂未铺开**。
- 页面（tab）：性能(perf)/存储(storage)/状态(status)/设置(settings)/驾驶舱(cockpit)。`.page` / `.page.active`。
- 全局数据 `S`（快照对象）、`SERVER_VER`；`connect()` 先 ping 再建 SSE；`connected()` 里 `new EventSource(apiStreamUrl(...))`，`onmessage` 更新 `S` 并 `render()`。
- 驾驶舱横屏 `#page-cockpit`：顶部 `.clock-card` + `.np-card`（音乐卡），双向翻页（圆点切换），注意物理返回键由原生 MainActivity 转发给 `window.__pbGoBack()`。
- 顶部连接状态：`#encBadge`（🔓未加密/🔒已加密）、`#encSub`。

**改前端注意**：改完 `www/index.html` 必须同步到 `pc-service/dashboard.html`（网页版），然后 `npx cap sync android` + 重打 APK 才能在手机生效。`version_bump.py` 会自动同步这两个文件。

---

## 六、版本演进简史（关键节点）

- **v3.1.7 → v3.1.15**：从 GitHub Pro 分支恢复前端、同源自动连接、统一版本脚本、首次构建 APK。
- **v4.0.x**：返回键修复（OnBackPressedCallback）、液态玻璃导航、全页面真实数据审计。
- **v4.1.0**：撤销拉伸、数据分类配色、恢复 PresentMon 帧率采集（修了重复 renderFps 覆盖 bug）。
- **v4.2.x**：动态阈值配色（绿/黄/红）、主动补数据、数值截断修复。
- **v4.4.x**：详情项框格化、驾驶舱仪表盘化。
- **v4.5.0**：数据口径统一、驾驶舱第二页精修、内存/CPU/告警一致。
- **v4.6.0（曾用，勿再用此号）**：双模式加密、HTTPS+密码+扫码、跨域预检修复、LHM 修复、液态玻璃、布局修复——这些改动最终统一发布为 **v4.8.0**。
- **v4.8.0（当前）**：上述全部内容 + 版本号统一。用户明确"4.6 重复了，改成 4.8"。

---

## 七、构建与打包流程（完整重建方法）

环境（本机实测）：
- JDK 21：`C:\Users\22894\.jdks\jdk-21.0.9+10`（Gradle 需 Java 21，17 会失败）
- Android SDK：`%LOCALAPPDATA%\Android\Sdk`（platforms;android-36 / build-tools;36.0.0）
- Node.js + npm（Capacitor 8）
- 开箱包内置绿色 Python 3.13 在 `Sentry-开箱即用/2-电脑端服务/Python环境`

**升版本**：`python version_bump.py 4.9.0`（改所有版本号 + versionCode+1 + 同步 dashboard）。

**构建 APK**：
```
cd pc-monitor-app
npx cap sync android
cd android
./gradlew.bat assembleDebug
# 产物：android/app/build/outputs/apk/debug/app-debug.apk
```

**打开箱包**：把 `Sentry-开箱即用/` 目录用 zip 压缩（排除 __pycache__/*.pyc/*.log）。里面的 `程序/` 放 agent.py/secure.py/lhm_guard.py/dashboard.html/config.json + tools；`Python环境/` 放内置 Python + 已装依赖（cryptography/cffi/pycparser/psutil/pillow/wmi/pywin32）。

---

## 八、踩过的坑（避免重犯）

1. **手机连不上（最典型）**：浏览器跨域请求带自定义头前会发 OPTIONS 预检；`do_OPTIONS` 的 `Allow-Headers` 漏了 `X-Sentry-Key` 就会拦掉带密码的请求。curl 不预检所以测不出来，**必须用真实浏览器模拟（localhost→https，带自定义头）**。
2. **bat 编码**：启动脚本必须 GBK 编码 + CRLF 换行，否则中文乱码/闪退。改 bat 用"UTF-8 临时文件 → 转 GBK+CRLF"的安全方式。
3. **ctypes Job Object**：`CreateJobObjectW`（带 W）；`SetInformationJobObject` 信息类传 **9**（不是旧 API 的 1，传 1 报 err24）；`Affinity` 用 `c_size_t`；必须设 argtypes；用 `WinDLL('kernel32', use_last_error=True)`。
4. **LHM 需管理员权限**：普通权限进程启动它会报 WinError 740，所以由 bat(vbs) 启动、服务(同权限)绑定。
5. **返回键**：AndroidX 下必须 `OnBackPressedCallback` + dispatcher，覆写 `onBackPressed()` 无效。
6. **重复 renderFps**：旧空实现会覆盖新的，改名 `renderFpsLegacy()`。
7. **头部安全策略**：本机工具环境禁止从 bash 调 powershell/cmd、禁止 Add-Type、禁止 COM；改 bat/vbs 不能靠实跑验证，只能静态检查。
8. **回收站删大目录**：2300+ 文件的目录回收站会失败(0x7c)，安全层拒绝回退永久删除；需手动 Shift+Delete。
9. **版本号不要再用 4.6/4.7**：统一从当前 4.8.0 往上加。

---

## 九、开箱包使用说明（用户侧）

APP 从 GitHub Releases 下载 `Sentry_v4.8.0.apk` 安装；电脑解压 `Sentry-电脑端安装包_v4.8.0.zip`：
1. 手机装下载到的 `Sentry_v4.8.0.apk`；
2. 电脑双击 `2-电脑端服务/启动服务.bat`（家庭/热点，http）或 `启动服务(公共网络安全模式).bat`（公共 WiFi，HTTPS+密码）；
3. 手机与电脑同一 WiFi，设置页填电脑 IP；安全模式需填密码或扫码；
4. 需要完整数据（帧率/温度）用管理员运行 `一键修复所有数据(管理员).bat`。
5. 注意：部分公共 WiFi 开"AP 隔离"会禁止手机和电脑互访，此时改用"手机热点 + 家庭模式"。

---

## 十、给未来 AI 的交接提示

- 用户是小白，看不懂英文和技术细节：**所有说明、验收图、回复都用中文 + 明确结论（"跑通了/没跑通"）**，不要让用户做技术判断。
- 用户偏好**分步做大改动，每步截图验收**，说"通过"才进下一步；但"修 bug/整理"类任务他希望直接做完。
- 每次改版后：升版本（version_bump.py）→ 重新构建 APK → 同步到开箱包 → 重打包 → **更新本文件**。
- 验证要"真实"：涉及浏览器跨域/自定义头必须用真实浏览器跑完整链路，curl 单测不够。
