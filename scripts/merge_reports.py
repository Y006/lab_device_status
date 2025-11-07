#!/usr/bin/env python3
import json, yaml
from pathlib import Path
from datetime import datetime

report_dir = Path("reports")
devices = []

# Check if reports directory exists
if not report_dir.exists():
    print(f"[WARN] Reports directory not found, creating empty devices.yaml")
else:
    for path in report_dir.rglob("status.json"):
        data = json.loads(path.read_text())
        
        # Check device status
        status = data.get("status")
        
        if status == "offline":
            devices.append({
                "name": data["host"],
                "status": "offline",
                "cpu": "🔴 离线",
                "memory": "-",
                "gpu": "-",
                "time": data.get("timestamp", "-"),
                "error": data.get("error", "Unknown error")
            })
        elif status == "error":
            devices.append({
                "name": data["host"],
                "status": "error",
                "cpu": "⚠️ 采集失败",
                "memory": "-",
                "gpu": "-",
                "time": data.get("timestamp", "-"),
                "error": data.get("error", "Failed to collect")
            })
        else:
            devices.append({
                "name": data["host"],
                "status": "online",
                "cpu": data["cpu_percent"],
                "memory": f"{data['memory_used_MB']:.1f}/{data['memory_total_MB']:.1f} MB",
                "gpu": data["gpu"][0]["gpu_util"] if data["gpu"] else "N/A",
                "time": data["timestamp"]
            })

# Always generate devices.yaml, even if empty
output = {"devices": devices, "last_update": datetime.now().isoformat(timespec="seconds")}
Path("devices.yaml").write_text(yaml.safe_dump(output, allow_unicode=True))
print(f"[INFO] Merged {len(devices)} device reports.")
