#!/usr/bin/env python3
import re
from pathlib import Path
from typing import List, Dict

import yaml

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DEVICES_YAML = ROOT / "devices.yaml"

START = "<!-- DEVICE_STATUS:START -->"
END = "<!-- DEVICE_STATUS:END -->"


def load_devices() -> List[Dict]:
    if not DEVICES_YAML.exists():
        print("[WARN] devices.yaml 不存在，使用空数据生成 README 状态表。")
        return []
    data = yaml.safe_load(DEVICES_YAML.read_text(encoding="utf-8")) or {}
    return data.get("devices", [])


def build_table(devices: List[Dict]) -> str:
    if not devices:
        return (
            "\n".join([
                "| 设备 | CPU(%) | 内存(已/总 MB) | GPU利用率(%) | 更新时间 |",
                "| --- | ---: | --- | ---: | --- |",
                "| 暂无数据 | - | - | - | - |",
            ])
        )

    lines = [
        "| 设备 | CPU(%) | 内存(已/总 MB) | GPU利用率(%) | 更新时间 |",
        "| --- | ---: | --- | ---: | --- |",
    ]
    for d in sorted(devices, key=lambda x: str(x.get("name", ""))):
        name = str(d.get("name", "-"))
        cpu = d.get("cpu", "-")
        mem = d.get("memory", "-")
        gpu = d.get("gpu", "-")
        time = d.get("time", "-")
        
        # Handle special device statuses
        status = d.get("status")
        if status == "offline":
            cpu_display = "🔴 离线"
            mem_display = "-"
            gpu_display = "-"
        elif status == "error":
            cpu_display = "⚠️ 采集失败"
            mem_display = "-"
            gpu_display = "-"
        else:
            # Format numbers if possible
            try:
                cpu_display = f"{float(cpu):.0f}"
            except Exception:
                cpu_display = str(cpu)
            try:
                gpu_display = f"{float(gpu):.0f}" if gpu not in ("N/A", None) else "N/A"
            except Exception:
                gpu_display = str(gpu)
            mem_display = str(mem)
        
        lines.append(f"| {name} | {cpu_display} | {mem_display} | {gpu_display} | {time} |")
    return "\n".join(lines)


def update_readme(table_md: str) -> None:
    content = README.read_text(encoding="utf-8") if README.exists() else ""
    block = f"\n{START}\n\n{table_md}\n\n{END}\n"
    if START in content and END in content:
        # Replace existing block
        pattern = re.compile(re.escape(START) + r"[\s\S]*?" + re.escape(END))
        new_content = pattern.sub(block.strip(), content)
    else:
        # Append section to the end with a small header
        appendix = ("\n\n## 设备状态一览\n" + block)
        new_content = content + appendix
    README.write_text(new_content, encoding="utf-8")
    print("[INFO] README 状态表已更新。")


def main():
    devices = load_devices()
    table = build_table(devices)
    update_readme(table)


if __name__ == "__main__":
    main()
