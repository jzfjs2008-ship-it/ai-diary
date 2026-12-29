"""命令行接口：查看某天、补录文字、导出 JSON、月度统计。

用法（在项目根目录）:
    python -m src.cli date 2026-12-23
    python -m src.cli add 2026-12-23 --text "今天补一条" --tags 工作
    python -m src.cli export-json --out data/exports/all.json
    python -m src.cli stats
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
from pathlib import Path

from . import config
from .db import Database


def _cmd_date(db: Database, args: argparse.Namespace) -> None:
    entries = db.get_entries(args.date)
    if not entries:
        print(f"{args.date}：无记录")
        return
    for e in entries:
        kind = "语音" if e["entry_type"] == "voice" else "文字"
        tag = f"（{e['tags']}）" if e["tags"] else ""
        print(f"[{kind}{tag}] {(e['transcript'] or '').strip()}")


def _cmd_add(db: Database, args: argparse.Namespace) -> None:
    eid = db.add_entry(args.date, "text", transcript=args.text, tags=args.tags or None)
    print(f"已补录 id={eid} date={args.date}")


def _cmd_export_json(db: Database, args: argparse.Namespace) -> None:
    entries = db.get_all_entries()
    out = Path(args.out or str(config.DATA_DIR / "exports" / "voice-notepad_all.json"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps({"entries": entries}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"已导出 {len(entries)} 条 → {out}")


def _cmd_stats(db: Database, args: argparse.Namespace) -> None:
    today = datetime.date.today()
    stats = db.month_stats(today.year, today.month)
    print(f"{today.year}-{today.month:02d} 月：记录 {stats['record_days']} 天 / 共 {stats['total_entries']} 条")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voice-notepad", description="语音记事本 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_date = sub.add_parser("date", help="查看某天记录")
    p_date.add_argument("date", help="YYYY-MM-DD")
    p_date.set_defaults(func=_cmd_date)

    p_add = sub.add_parser("add", help="补录一条文字记录")
    p_add.add_argument("date", help="YYYY-MM-DD")
    p_add.add_argument("--text", required=True)
    p_add.add_argument("--tags", default="")
    p_add.set_defaults(func=_cmd_add)

    p_export = sub.add_parser("export-json", help="导出全部记录为 JSON")
    p_export.add_argument("--out", default=None)
    p_export.set_defaults(func=_cmd_export_json)

    p_stats = sub.add_parser("stats", help="当月统计")
    p_stats.set_defaults(func=_cmd_stats)

    args = parser.parse_args(argv)
    db_path = Path(os.environ["ANARLOG_DB_PATH"]) if os.environ.get("ANARLOG_DB_PATH") else None
    db = Database(db_path=db_path)
    try:
        args.func(db, args)
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
