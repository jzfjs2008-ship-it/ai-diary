"""SQLite 数据层：记录的新增、查询、修改、删除。

核心设计：entry_date 是用户看到的「归属日期」（可补录到过去），
created_at 是实际录入时间，二者分离以便补录。
全文搜索用 SQLite FTS5 + 中文 bigram 索引（字符级），LIKE 兜底。
"""
from __future__ import annotations

import re
import shutil
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from . import config

# 中文字符（CJK 统一表意文字）
_CJK = re.compile(r"([\u4e00-\u9fff])")


def _to_fts(text: str) -> str:
    """把中文文本做字符级 bigram：每个汉字间插空格。

    FTS5 的 unicode61 分词器会把连续汉字当成一个 token，
    插空格后每个汉字是独立 token，可被「短语查询」命中任意子串。
    """
    return _CJK.sub(r" \1 ", text or "")


class Database:
    """封装 SQLite 读写。"""

    def __init__(self, db_path: Path | None = None) -> None:
        config.ensure_dirs()
        self.path = db_path or config.DB_PATH
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS entries (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_date  TEXT NOT NULL,              -- 'YYYY-MM-DD' 归属日期
                created_at  TEXT NOT NULL,              -- 实际创建时间 ISO
                entry_type  TEXT NOT NULL DEFAULT 'voice', -- 'voice' | 'text'
                transcript  TEXT,                       -- 转录/正文
                summary     TEXT,                       -- 可选 AI 摘要
                audio_path  TEXT,                       -- 录音相对路径
                duration_s  REAL,                       -- 录音时长(秒)
                tags        TEXT                        -- 逗号分隔标签
            )
            """
        )
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_date ON entries(entry_date)")
        # FTS5 全文索引（rowid = entries.id）
        self.conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts "
            "USING fts5(transcript, tokenize='unicode61')"
        )
        self.conn.commit()
        self._rebuild_fts()

    def _rebuild_fts(self) -> None:
        """升级/迁移：entries_fts 为空但 entries 有数据时重建索引。"""
        n = self.conn.execute("SELECT COUNT(*) AS c FROM entries_fts").fetchone()["c"]
        total = self.conn.execute("SELECT COUNT(*) AS c FROM entries").fetchone()["c"]
        if n == 0 and total > 0:
            rows = self.conn.execute("SELECT id, transcript FROM entries").fetchall()
            self.conn.executemany(
                "INSERT INTO entries_fts(rowid, transcript) VALUES (?, ?)",
                [(r["id"], _to_fts(r["transcript"] or "")) for r in rows],
            )
            self.conn.commit()

    # ---------- 新增 ----------
    def add_entry(
        self,
        entry_date: str,
        entry_type: str = "voice",
        transcript: str | None = None,
        audio_path: str | None = None,
        duration_s: float | None = None,
        tags: str | None = None,
        summary: str | None = None,
    ) -> int:
        created_at = datetime.now().isoformat(timespec="seconds")
        cur = self.conn.execute(
            """
            INSERT INTO entries (entry_date, created_at, entry_type,
                                 transcript, summary, audio_path, duration_s, tags)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (entry_date, created_at, entry_type, transcript, summary,
             audio_path, duration_s, tags),
        )
        new_id = int(cur.lastrowid)
        self.conn.execute(
            "INSERT INTO entries_fts(rowid, transcript) VALUES (?, ?)",
            (new_id, _to_fts(transcript or "")),
        )
        self.conn.commit()
        return new_id

    # ---------- 查询 ----------
    def get_entry(self, entry_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM entries WHERE id=?", (entry_id,)).fetchone()
        return dict(row) if row else None

    def get_entries(self, entry_date: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM entries WHERE entry_date=? ORDER BY created_at",
            (entry_date,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_all_entries(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM entries ORDER BY entry_date DESC, created_at"
        ).fetchall()
        return [dict(r) for r in rows]

    def dates_in_month(self, year: int, month: int) -> set[str]:
        """返回某月有记录的所有日期字符串集合，如 {'2026-12-03', '2026-12-05'}。"""
        prefix = f"{year:04d}-{month:02d}-%"
        rows = self.conn.execute(
            "SELECT DISTINCT entry_date FROM entries WHERE entry_date LIKE ?",
            (prefix,),
        ).fetchall()
        return {r["entry_date"] for r in rows}

    def month_stats(self, year: int, month: int) -> dict:
        prefix = f"{year:04d}-{month:02d}-%"
        row = self.conn.execute(
            """
            SELECT COUNT(DISTINCT entry_date) AS days,
                   COUNT(*) AS total
            FROM entries WHERE entry_date LIKE ?
            """,
            (prefix,),
        ).fetchone()
        return {"record_days": row["days"], "total_entries": row["total"]}

    def search_entries(self, keyword: str | None = None, tag: str | None = None) -> list[dict]:
        """搜索：优先 FTS5（仅关键词时），LIKE 兜底。"""
        if keyword and not tag:
            ids = self._fts_search(keyword)
            if ids is not None:
                if not ids:
                    return []
                placeholders = ",".join("?" * len(ids))
                rows = self.conn.execute(
                    f"SELECT * FROM entries WHERE id IN ({placeholders}) "
                    "ORDER BY entry_date DESC, created_at",
                    ids,
                ).fetchall()
                return [dict(r) for r in rows]
        sql = "SELECT * FROM entries WHERE 1=1"
        params: list = []
        if keyword:
            sql += " AND transcript LIKE ?"
            params.append(f"%{keyword}%")
        if tag:
            sql += " AND tags LIKE ?"
            params.append(f"%{tag}%")
        sql += " ORDER BY entry_date DESC, created_at"
        rows = self.conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def _fts_search(self, keyword: str) -> list[int] | None:
        """FTS5 查询，返回命中 id 列表；FTS 不可用时返回 None（调用方走 LIKE）。"""
        tokens = " ".join(_to_fts(keyword).split())
        if not tokens:
            return None
        query = '"' + tokens.replace('"', '""') + '"'
        try:
            rows = self.conn.execute(
                "SELECT rowid FROM entries_fts WHERE transcript MATCH ?",
                (query,),
            ).fetchall()
        except sqlite3.OperationalError:
            return None
        return [r["rowid"] for r in rows]

    # ---------- 修改 / 删除 ----------
    def update_entry(
        self,
        entry_id: int,
        transcript: str | None = None,
        summary: str | None = None,
        tags: str | None = None,
        entry_date: str | None = None,
    ) -> None:
        sets, params = [], []
        if transcript is not None:
            sets.append("transcript=?")
            params.append(transcript)
        if summary is not None:
            sets.append("summary=?")
            params.append(summary)
        if tags is not None:
            sets.append("tags=?")
            params.append(tags)
        if entry_date is not None:
            sets.append("entry_date=?")
            params.append(entry_date)
        if not sets:
            return
        params.append(entry_id)
        self.conn.execute(
            f"UPDATE entries SET {', '.join(sets)} WHERE id=?", params
        )
        if transcript is not None:
            self.conn.execute(
                "UPDATE entries_fts SET transcript=? WHERE rowid=?",
                (_to_fts(transcript or ""), entry_id),
            )
        self.conn.commit()

    def delete_entry(self, entry_id: int) -> None:
        self.conn.execute("DELETE FROM entries WHERE id=?", (entry_id,))
        self.conn.execute("DELETE FROM entries_fts WHERE rowid=?", (entry_id,))
        self.conn.commit()

    # ---------- 录音保留清理 ----------
    def cleanup_old_recordings(self, retention_days: int | None = None) -> int:
        """删除超过保留期的录音文件，并置空对应 audio_path。

        保留期按记录创建时间（created_at）计算。返回删除的文件数。
        retention_days=None 表示永久保留，不清理。
        """
        if retention_days is None:
            return 0
        cutoff = (datetime.now() - timedelta(days=retention_days)).isoformat(timespec="seconds")
        rows = self.conn.execute(
            "SELECT id, audio_path FROM entries "
            "WHERE audio_path IS NOT NULL AND created_at < ?",
            (cutoff,),
        ).fetchall()
        removed = 0
        for r in rows:
            p = config.RECORDINGS_DIR / r["audio_path"]
            if p.exists():
                try:
                    p.unlink()
                    removed += 1
                except OSError:
                    pass
            self.conn.execute(
                "UPDATE entries SET audio_path=NULL WHERE id=?", (r["id"],)
            )
        self.conn.commit()
        return removed

    # ---------- 备份 ----------
    def backup_to(self, dest_dir: Path) -> Path:
        """一致性备份：SQLite online backup（含 WAL）+ 复制录音目录。"""
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_db = dest_dir / "notepad.db"
        dest_conn = sqlite3.connect(str(dest_db))
        try:
            self.conn.backup(dest_conn)
        finally:
            dest_conn.close()
        if config.RECORDINGS_DIR.exists():
            shutil.copytree(
                config.RECORDINGS_DIR, dest_dir / "recordings", dirs_exist_ok=True
            )
        return dest_dir

    def close(self) -> None:
        self.conn.close()
