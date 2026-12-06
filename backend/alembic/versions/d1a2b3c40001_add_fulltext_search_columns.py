"""add jieba-backed fulltext search columns

Revision ID: d1a2b3c40001
Revises: c0ffee000001
Create Date: 2026-08-21 09:30:00.000000

中文全文检索方案：应用侧用 jieba 把文本切成空格分隔的词，写入 search_text；
tsvector 由 Postgres 以 'simple' 配置生成（两参形式是 IMMUTABLE 的，可用于生成列）。
这样不依赖 zhparser / pg_jieba 等需要编译的扩展，换机器只要 pg_restore 就能跑。

search_synced_at 给后台补齐任务用：为空或早于 updated_at 即代表索引过期。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d1a2b3c40001"
down_revision: Union[str, Sequence[str], None] = "c0ffee000001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 表名 -> 索引名前缀
TABLES = {
    "journal_records": "journal",
    "recipes": "recipe",
    "crochet_projects": "crochet",
    "todos": "todo",
}


def upgrade() -> None:
    for table, prefix in TABLES.items():
        op.add_column(
            table,
            sa.Column("search_text", sa.Text(), server_default="", nullable=False),
        )
        op.add_column(
            table,
            sa.Column("search_synced_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.execute(
            f"ALTER TABLE {table} ADD COLUMN search_tsv tsvector "
            f"GENERATED ALWAYS AS (to_tsvector('simple', search_text)) STORED"
        )
        op.execute(f"CREATE INDEX idx_{prefix}_search_tsv ON {table} USING gin (search_tsv)")
        # 补齐任务靠这个索引找过期行，不建的话每次都要全表扫
        op.execute(
            f"CREATE INDEX idx_{prefix}_search_stale ON {table} (search_synced_at) "
            f"WHERE deleted_at IS NULL"
        )


def downgrade() -> None:
    for table, prefix in TABLES.items():
        op.execute(f"DROP INDEX IF EXISTS idx_{prefix}_search_stale")
        op.execute(f"DROP INDEX IF EXISTS idx_{prefix}_search_tsv")
        op.drop_column(table, "search_tsv")
        op.drop_column(table, "search_synced_at")
        op.drop_column(table, "search_text")
