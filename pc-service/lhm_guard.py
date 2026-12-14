# -*- coding: utf-8 -*-
"""
v4.8.0 LHM 生命周期守护（Windows，纯 ctypes，无第三方依赖）
问题：LibreHardwareMonitor 过去由启动脚本(vbs)拉起，服务窗口关闭后它不退出，
      每重启一次就多留一个进程，无限累积。
难点：LHM.exe 要求管理员权限启动，agent 无法自己启动它，只能绑定已存在的实例。
方案：用 Windows Job Object(KILL_ON_JOB_CLOSE) 把 LHM 进程绑定到本服务：
      - 服务与 LHM 由同一个 bat 以相同权限启动（管理员模式），可成功绑定；
      - 服务进程退出时，系统自动结束作业内的 LHM，无论点 X / Ctrl+C / 崩溃。
      - 用看门狗线程持续捕获 vbs 异步启动、稍后才出现的 LHM。
      非 Windows 平台自动空操作。
"""
import os
import time

IS_WIN = (os.name == "nt")
_job_handle = None
_bound_pids = []

JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001
TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = -1


def _k32():
    import ctypes
    return ctypes.WinDLL("kernel32", use_last_error=True)


def _find_lhm_pids():
    """枚举当前所有 LibreHardwareMonitor.exe 的 PID"""
    pids = []
    if not IS_WIN:
        return pids
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESSENTRY32(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_char * 260),
            ]

        k32 = _k32()
        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == INVALID_HANDLE_VALUE:
            return pids
        try:
            entry = PROCESSENTRY32()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
            ok = k32.Process32First(snap, ctypes.byref(entry))
            while ok:
                name = entry.szExeFile.decode("utf-8", "ignore").lower()
                if name == "librehardwaremonitor.exe":
                    pids.append(entry.th32ProcessID)
                ok = k32.Process32Next(snap, ctypes.byref(entry))
        finally:
            k32.CloseHandle(snap)
    except Exception:
        pass
    return pids


def _terminate(pid):
    try:
        import ctypes
        from ctypes import wintypes
        k32 = _k32()
        op = k32.OpenProcess
        op.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        op.restype = ctypes.c_void_p
        h = op(PROCESS_TERMINATE, False, pid)
        if h:
            k32.TerminateProcess(h, 0)
            k32.CloseHandle(h)
            return True
    except Exception:
        pass
    return False


def _ensure_job():
    """创建带 KILL_ON_JOB_CLOSE 的作业对象，保持全局句柄"""
    global _job_handle
    if not IS_WIN or _job_handle is not None:
        return _job_handle
    try:
        import ctypes
        from ctypes import wintypes

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(x, ctypes.c_ulonglong) for x in
                        ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                         "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                        ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t),
                        ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                        ("IoInfo", IO_COUNTERS),
                        ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32 = _k32()
        cj = k32.CreateJobObjectW
        cj.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        cj.restype = ctypes.c_void_p
        job = cj(None, None)
        if not job:
            return None
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        setf = k32.SetInformationJobObject
        setf.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint]
        setf.restype = wintypes.BOOL
        if not setf(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                    ctypes.byref(info), ctypes.sizeof(info)):
            k32.CloseHandle(job)
            return None
        _job_handle = job
        return job
    except Exception:
        return None


def _assign(pid):
    global _bound_pids
    if not IS_WIN or pid <= 0 or pid in _bound_pids:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        job = _ensure_job()
        if not job:
            return False
        k32 = _k32()
        op = k32.OpenProcess
        op.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        op.restype = ctypes.c_void_p
        h = op(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, pid)
        if not h:
            return False
        ap = k32.AssignProcessToJobObject
        ap.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        ap.restype = wintypes.BOOL
        ok = ap(job, h)
        k32.CloseHandle(h)
        if ok:
            _bound_pids.append(pid)
        return bool(ok)
    except Exception:
        return False


def guard():
    """启动时调用：绑定当前已存在的所有 LHM 到作业。返回绑定到的 PID 列表。"""
    if not IS_WIN:
        return []
    for pid in _find_lhm_pids():
        _assign(pid)
    return list(_bound_pids)


def watch_new(interval=1.0, stop_event=None, timeout=30):
    """看门狗：在 timeout 秒内持续扫描新出现的 LHM 并绑定（vbs 异步启动场景）。"""
    if not IS_WIN:
        return
    deadline = time.time() + timeout
    seen = set(_bound_pids)
    while time.time() < deadline:
        if stop_event is not None and getattr(stop_event, "is_set", lambda: False)():
            break
        for pid in _find_lhm_pids():
            if pid not in seen and _assign(pid):
                seen.add(pid)
        time.sleep(interval)


def status():
    return {"job": bool(_job_handle), "bound": list(_bound_pids), "lhm_pids": _find_lhm_pids()}


if __name__ == "__main__":
    import json, sys
    print("found:", _find_lhm_pids())
    print("guard bound:", guard())
    print("status:", json.dumps(status(), ensure_ascii=False))
