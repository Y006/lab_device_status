#!/usr/bin/env python3
import os, json, psutil, subprocess, platform
from datetime import datetime
from pathlib import Path

# 跨平台获取主机名
try:
    hostname = os.uname().nodename
except AttributeError:
    # Windows 没有 os.uname()
    hostname = platform.node()

info = {
    "host": hostname,
    "timestamp": datetime.now().isoformat(timespec='seconds'),
    "cpu_percent": psutil.cpu_percent(),
    "memory_used_MB": psutil.virtual_memory().used / 1024 / 1024,
    "memory_total_MB": psutil.virtual_memory().total / 1024 / 1024,
    "gpu": []
}

try:
    result = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu",
         "--format=csv,noheader,nounits"],
        encoding="utf-8"
    ).strip().splitlines()
    for line in result:
        name, mem_used, mem_total, util = [x.strip() for x in line.split(',')]
        info["gpu"].append({
            "name": name,
            "memory_used_MB": int(mem_used),
            "memory_total_MB": int(mem_total),
            "gpu_util": int(util)
        })
except Exception:
    info["gpu"] = None

Path("status.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
print(f"[INFO] {info['host']} 状态采集完成。")
