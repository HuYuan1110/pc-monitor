# -*- coding: utf-8 -*-
"""v4.2.4：验证 FPS 是否真正采到帧数值；循环最多 N 秒，输出明确结论。"""
import json, os, sys, time, urllib.request

def get_status():
    with urllib.request.urlopen("http://127.0.0.1:8888/api/status", timeout=5) as r:
        return json.load(r)

wait = int(sys.argv[1]) if len(sys.argv) > 1 else 25
base = None
print("  Waiting for real FPS frames (up to %ds)..." % wait)
start = time.time()
while time.time() - start < wait:
    try:
        d = get_status()
    except Exception:
        time.sleep(1); continue
    f = d.get("fps", {})
    reason = f.get("reason")
    cur = f.get("current")
    base = d
    if f.get("available") and cur is not None:
        print("  [OK] FPS is LIVE: %s FPS  (game=%s, avg=%s, 1%%low=%s)" % (
            round(cur), f.get("game"), f.get("avg"), f.get("low1")))
        break
    if reason == "waiting_game":
        print("  [INFO] Capture is working (PresentMon running) but no game/window is presenting frames.")
        print("         -> Open a game or any hardware-accelerated window (browser video, etc.) to see FPS.")
        break
    if reason in ("no_permission", "presentmon_missing", "error"):
        print("  [FAIL] FPS reason=%s  diag=%s" % (reason, f.get("diag")))
        break
    time.sleep(1)

# 最终全量数据快照
if base is None:
    try: base = get_status()
    except Exception: base = {}
cpu = base.get("cpu", {}); mem = base.get("memory", {})
gpu = base.get("gpu", {}); dg = base.get("diagnostics", {}); f = base.get("fps", {})
print("")
print("  === FULL DATA SNAPSHOT ===")
print("  version       :", base.get("version"))
print("  CPU usage/temp/power:", cpu.get("total"), "/", cpu.get("temp_package"), "/", cpu.get("package_power"))
print("  MEM freq      :", mem.get("freq_mhz"), "MHz")
print("  GPU usage/temp:", gpu.get("util"), "/", gpu.get("temp"))
print("  LHM connected :", dg.get("lhm_connected"))
print("  FPS available :", f.get("available"), " current:", f.get("current"), " reason:", f.get("reason"))
