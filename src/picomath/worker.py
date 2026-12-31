"""Worker subprocess: caps its own memory, reads one request, prints JSON."""
import ctypes
import json
import sys
import traceback


def _cap_memory(limit_bytes=1 << 30):
    """Windows JobObject with JOB_OBJECT_LIMIT_PROCESS_MEMORY for this process."""
    if sys.platform != "win32":
        return
    try:
        class IO(ctypes.Structure):
            _fields_ = [("OperationCount", ctypes.c_ulonglong * 3),
                        ("TransferCount", ctypes.c_ulonglong * 2),
                        ("FaultCount", ctypes.c_ulonglong),
                        ("Other", ctypes.c_size_t * 8)]

        class Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64),
                        ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", ctypes.c_ulong),
                        ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", ctypes.c_ulong),
                        ("Affinity", ctypes.c_size_t),
                        ("PriorityClass", ctypes.c_ulong),
                        ("SchedulingClass", ctypes.c_ulong)]

        class Ext(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", IO),
                        ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32 = ctypes.windll.kernel32
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return
        ext = Ext()
        ext.BasicLimitInformation.LimitFlags = 0x00000100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
        ext.ProcessMemoryLimit = limit_bytes
        k32.SetInformationJobObject(job, 9, ctypes.byref(ext), ctypes.sizeof(ext))
        k32.AssignProcessToJobObject(job, k32.GetCurrentProcess())
    except Exception:
        pass  # best-effort; timeout + size guards in the parent still apply


def main():
    _cap_memory()
    req = json.loads(sys.stdin.read() or "{}")
    text = req.get("text", "")
    try:
        from picomath.calculator import answer
        print(json.dumps({"ok": True, "answer": answer(text)}))
    except Exception as ex:  # user-facing errors stay plain (plan §1.1/§3)
        from picomath.expr import CalcError
        if isinstance(ex, CalcError):
            print(json.dumps({"ok": False, "error": str(ex)}))
        else:
            print(json.dumps({"ok": False, "error": f"{type(ex).__name__}: {ex}",
                              "trace": traceback.format_exc(limit=3)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
