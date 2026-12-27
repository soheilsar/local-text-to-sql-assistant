"""Samples RAM, swap, Ollama's memory, GPU memory and `ollama ps` into a CSV while a run is going."""
import csv
import re
import subprocess
import threading
import time

import psutil

FIELDS = ["t_s", "ram_used_mb", "ram_available_mb", "ram_percent", "swap_used_mb", "ollama_rss_mb",
          "gpu_mem_used_mb", "gpu_mem_total_mb", "gpu_util_percent", "gpu_temp_c",
          "ollama_processor", "ollama_ps_raw"]


def run_text(cmd, timeout=15):
    """Output of a command, or None when the program is missing or hangs."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", 
                              timeout=timeout).stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def gpu_sample():
    out = run_text(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu",
                    "--format=csv,noheader,nounits"])
    parts = [p.strip() for p in out.splitlines()[0].split(",")] if out else []
    return parts if len(parts) == 4 else ["", "", "", ""]


def ollama_rss_mb():
    total = 0
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            if "ollama" in (p.info["name"] or "").lower() and p.info["memory_info"]:
                total += p.info["memory_info"].rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return round(total / 2 ** 20)


def processor_split(ps_text):
    """'100% GPU', '41%/59% CPU/GPU' or '100% CPU' from `ollama ps` output; '' when nothing is loaded."""
    m = re.search(r"\d+%/\d+% CPU/GPU|\d+% GPU|\d+% CPU", ps_text or "")
    return m.group(0) if m else ""


class Sampler(threading.Thread):
    def __init__(self, path, interval=3.0):
        super().__init__(daemon=True)
        self.path, self.interval = path, interval
        self._halt = threading.Event()

    def run(self):
        t0 = time.perf_counter()
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(FIELDS)
            while not self._halt.is_set():
                vm, sw = psutil.virtual_memory(), psutil.swap_memory()
                ps = run_text(["ollama", "ps"]) or ""
                writer.writerow([round(time.perf_counter() - t0, 1), round(vm.used / 2 ** 20),
                                 round(vm.available / 2 ** 20), vm.percent, round(sw.used / 2 ** 20),
                                 ollama_rss_mb(), *gpu_sample(), processor_split(ps), ps.replace("\n", " | ")])
                f.flush()
                self._halt.wait(self.interval)

    def stop(self):
        self._halt.set()
        self.join(timeout=20)


def summarize(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))

    def nums(key):
        return [float(r[key]) for r in rows if r[key] not in ("", None)]

    out = {"samples": len(rows)}
    for key, fn, name in [("ram_available_mb", min, "min_ram_available_mb"), ("ram_percent", max, "max_ram_percent"),
                          ("swap_used_mb", max, "max_swap_used_mb"), ("ollama_rss_mb", max, "max_ollama_rss_mb"),
                          ("gpu_mem_used_mb", max, "max_gpu_mem_used_mb"), ("gpu_mem_total_mb", max, "gpu_mem_total_mb"),
                          ("gpu_util_percent", max, "max_gpu_util_percent"), ("gpu_temp_c", max, "max_gpu_temp_c")]:
        values = nums(key)
        out[name] = fn(values) if values else None
    swap, util = nums("swap_used_mb"), nums("gpu_util_percent")
    out["swap_growth_mb"] = (max(swap) - min(swap)) if swap else None
    out["mean_gpu_util_percent"] = round(sum(util) / len(util), 1) if util else None
    out["ollama_processor_seen"] = sorted({r["ollama_processor"] for r in rows if r["ollama_processor"]})
    return out