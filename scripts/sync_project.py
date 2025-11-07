#!/usr/bin/env python3
# Sync devices.yaml into a GitHub Project (beta) as Draft Issue items, upserting by device name.

import os
import sys
import json
from pathlib import Path
from typing import Dict, Any, List, Optional

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
DEVICES_YAML = ROOT / "devices.yaml"

GITHUB_API = "https://api.github.com/graphql"


def getenv_required(name: str) -> str:
  v = os.getenv(name, "").strip()
  if not v:
    print(f"[ERROR] 环境变量 {name} 未设置，此步骤无法继续。", file=sys.stderr)
    sys.exit(1)
  return v


def ghql(token: str, query: str, variables: Dict[str, Any]) -> Dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    r = requests.post(GITHUB_API, headers=headers, json={"query": query, "variables": variables})
    if r.status_code != 200:
        print(f"[ERROR] GraphQL HTTP {r.status_code}: {r.text}", file=sys.stderr)
        sys.exit(1)
    data = r.json()
    if "errors" in data:
        print(f"[ERROR] GraphQL errors: {json.dumps(data['errors'], ensure_ascii=False)}", file=sys.stderr)
        sys.exit(1)
    return data["data"]


def load_devices() -> List[Dict[str, Any]]:
    if not DEVICES_YAML.exists():
        print("[WARN] devices.yaml 不存在，跳过 Project 同步（无数据）。", file=sys.stderr)
        return []
    data = yaml.safe_load(DEVICES_YAML.read_text(encoding="utf-8")) or {}
    return data.get("devices", [])


def get_project(token: str, owner: str, number: int) -> Dict[str, Any]:
    q = """
    query($login:String!, $number:Int!) {
      user(login: $login) {
        projectV2(number: $number) {
          id
          fields(first: 100) { nodes { id name dataType } }
          items(first: 200) {
            nodes {
              id
              content {
                __typename
                ... on DraftIssue { id title body }
                ... on Issue { id title }
              }
            }
          }
        }
      }
      organization(login: $login) {
        projectV2(number: $number) {
          id
          fields(first: 100) { nodes { id name dataType } }
          items(first: 200) {
            nodes {
              id
              content {
                __typename
                ... on DraftIssue { id title body }
                ... on Issue { id title }
              }
            }
          }
        }
      }
    }
    """
    d = ghql(token, q, {"login": owner, "number": number})
    proj = (d.get("user") or {}).get("projectV2") or (d.get("organization") or {}).get("projectV2")
    if not proj:
        print("[ERROR] 未找到 Project。请确认 PROJECT_OWNER 与 PROJECT_NUMBER 是否正确，且令牌具备 projects:write 权限。", file=sys.stderr)
        sys.exit(1)
    return proj


def upsert_draft_issue(token: str, project_id: str, items: List[Dict[str, Any]], device: Dict[str, Any]) -> Dict[str, str]:
    title = str(device.get("name", "Unnamed"))
    
    # Check device status
    status = device.get("status")
    
    if status == "offline":
        cpu = "🔴 OFFLINE"
        mem = "-"
        gpu = "-"
        time = str(device.get("time", "-"))
        error_msg = device.get("error", "Device unreachable")
        body = f"**状态**: 🔴 离线\n\n**原因**: {error_msg}\n\n**最后检测**: {time}"
    elif status == "error":
        cpu = "⚠️ ERROR"
        mem = "-"
        gpu = "-"
        time = str(device.get("time", "-"))
        error_msg = device.get("error", "Failed to collect status")
        body = f"**状态**: ⚠️ 采集失败\n\n**原因**: {error_msg}\n\n**最后检测**: {time}"
    else:
        cpu = str(device.get("cpu", "-"))
        mem = str(device.get("memory", "-"))
        gpu = str(device.get("gpu", "-"))
        time = str(device.get("time", "-"))
        body = f"CPU: {cpu}%\n内存: {mem}\nGPU: {gpu}%\n时间: {time}"

    # Find existing item by title
    for it in items:
        content = it.get("content") or {}
        ctype = content.get("__typename")
        item_title = content.get("title")
        if item_title == title:
            # Update draft issue body if possible
            if ctype == "DraftIssue":
                draft_id = content.get("id")
                m = """
                mutation($id:ID!, $title:String!, $body:String!) {
                  updateProjectV2DraftIssue(input:{draftIssueId:$id, title:$title, body:$body}) {
                    projectV2DraftIssue { id }
                  }
                }
                """
                ghql(token, m, {"id": draft_id, "title": title, "body": body})
            return {"item_id": it["id"], "title": title}

    # Create new draft issue item
    m2 = """
    mutation($projectId:ID!, $title:String!, $body:String) {
      addProjectV2DraftIssue(input:{projectId:$projectId, title:$title, body:$body}) {
        projectItem { id }
      }
    }
    """
    res = ghql(token, m2, {"projectId": project_id, "title": title, "body": body})
    pid = res["addProjectV2DraftIssue"]["projectItem"]["id"]
    return {"item_id": pid, "title": title}


def index_fields(project: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
    fields = {}
    for f in (project.get("fields", {}).get("nodes", []) or []):
        key = (f.get("name") or "").strip().lower()
        if key:
            fields[key] = {"id": f.get("id"), "type": f.get("dataType")}
    return fields


def set_field(token: str, project_id: str, item_id: str, field_id: str, ftype: str, value: str):
    # Handle special status values
    if value in ("🔴 OFFLINE", "⚠️ ERROR"):
        payload = {"text": value}
    # Coerce value per field type
    elif ftype == "NUMBER":
        try:
            num = float(str(value).replace('%', '').strip())
            payload = {"number": num}
        except Exception:
            payload = {"text": str(value)}
    elif ftype == "TEXT":
        payload = {"text": str(value)}
    elif ftype == "DATE":
        payload = {"date": str(value)[:10]}
    else:
        # Fallback to text
        payload = {"text": str(value)}

    m = """
    mutation($projectId:ID!, $itemId:ID!, $fieldId:ID!, $value:ProjectV2FieldValue!) {
      updateProjectV2ItemFieldValue(input:{projectId:$projectId, itemId:$itemId, fieldId:$fieldId, value:$value}) {
        projectV2Item { id }
      }
    }
    """
    ghql(token, m, {"projectId": project_id, "itemId": item_id, "fieldId": field_id, "value": payload})


def main():
  owner = os.getenv("PROJECT_OWNER") or os.getenv("GITHUB_REPOSITORY_OWNER")
  if not owner:
    print("[ERROR] 未能确定 PROJECT_OWNER（可设置 env PROJECT_OWNER，或依赖 GITHUB_REPOSITORY_OWNER）。", file=sys.stderr)
    sys.exit(1)
    number_str = getenv_required("PROJECT_NUMBER")
    try:
        number = int(number_str)
    except ValueError:
        print("[ERROR] PROJECT_NUMBER 必须是整数。", file=sys.stderr)
        sys.exit(1)

    token = os.getenv("PROJECT_TOKEN") or os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if not token:
        print("[ERROR] 未提供令牌（PROJECT_TOKEN 或 GITHUB_TOKEN）。", file=sys.stderr)
        sys.exit(1)

    devices = load_devices()
    if not devices:
        print("[WARN] devices.yaml 为空，无需同步。")
        return

    project = get_project(token, owner, number)
    project_id = project["id"]
    items = project.get("items", {}).get("nodes", []) or []
    fields = index_fields(project)

    # Common field name mapping (lower-cased)
    field_map = {
        "cpu": ["cpu", "CPU"],
        "memory": ["memory", "内存"],
        "gpu": ["gpu", "GPU"],
        "time": ["updated", "更新时间", "time", "last update"],
    }

    if not devices:
        print("[INFO] 无设备数据，跳过 Project 同步。")
        return

    for dev in devices:
        ref = upsert_draft_issue(token, project_id, items, dev)
        item_id = ref["item_id"]

        # Refresh items cache minimally by appending new mapping (avoid re-fetch)
        # Not strictly needed for field updates.

        # Update mapped fields if present in project
        for key, aliases in field_map.items():
            val = dev.get("gpu" if key == "gpu" else key)
            if val is None:
                continue
            # Find a project field by any alias
            field_id = None
            ftype = None
            for name_low, meta in fields.items():
                if name_low in [a.lower() for a in aliases]:
                    field_id = meta["id"]
                    ftype = meta["type"]
                    break
            if field_id:
                set_field(token, project_id, item_id, field_id, ftype or "TEXT", str(val))

    print("[INFO] Project 看板同步完成。")


if __name__ == "__main__":
    main()
