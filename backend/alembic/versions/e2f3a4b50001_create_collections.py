"""create collections table and migrate crochet/recipes

Revision ID: e2f3a4b50001
Revises: d1a2b3c40001
Create Date: 2026-09-20 20:15:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e2f3a4b50001"
down_revision: Union[str, Sequence[str], None] = "d1a2b3c40001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "collections",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("kind", sa.String(length=20), server_default="note", nullable=False),
        sa.Column("status", sa.String(length=20), nullable=True),
        sa.Column(
            "tags",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("cover_key", sa.String(length=512), nullable=True),
        sa.Column("cover_url", sa.String(length=1024), nullable=True),
        sa.Column(
            "images",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "source",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("search_text", sa.Text(), server_default="", nullable=False),
        sa.Column("search_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "search_tsv",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('simple', search_text)", persisted=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_collections_user_kind_updated",
        "collections",
        ["user_id", "kind", "updated_at"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "idx_collections_user_status",
        "collections",
        ["user_id", "status", "updated_at"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_collections_search_tsv",
        "collections",
        ["search_tsv"],
        unique=False,
        postgresql_using="gin",
    )

    # 迁移钩织：保留原 id，图片并入 JSONB
    op.execute(
        """
        INSERT INTO collections (
            id, user_id, name, description, kind, status, tags,
            cover_key, cover_url, images, payload, source,
            created_at, updated_at, deleted_at, search_text, search_synced_at
        )
        SELECT
            p.id,
            p.user_id,
            p.name,
            COALESCE(p.description, ''),
            'crochet',
            p.status,
            COALESCE(p.tags, '[]'::jsonb),
            p.cover_image_key,
            NULL,
            COALESCE((
                SELECT jsonb_agg(
                    jsonb_build_object(
                        'index', img.sort_order,
                        'object_key', img.object_key,
                        'url', NULL,
                        'width', img.width,
                        'height', img.height
                    )
                    ORDER BY img.sort_order
                )
                FROM crochet_project_images img
                WHERE img.project_id = p.id
            ), '[]'::jsonb),
            jsonb_strip_nulls(jsonb_build_object(
                'yarn_name', p.yarn_name,
                'color', p.color,
                'note', p.note
            )),
            COALESCE(p.source, '{}'::jsonb),
            p.created_at,
            p.updated_at,
            p.deleted_at,
            COALESCE(p.search_text, ''),
            p.search_synced_at
        FROM crochet_projects p
        ON CONFLICT (id) DO NOTHING
        """
    )

    # 迁移菜谱：保留原 id
    op.execute(
        """
        INSERT INTO collections (
            id, user_id, name, description, kind, status, tags,
            cover_key, cover_url, images, payload, source,
            created_at, updated_at, deleted_at, search_text, search_synced_at
        )
        SELECT
            r.id,
            r.user_id,
            r.name,
            COALESCE(r.description, ''),
            'recipe',
            'saved',
            CASE
                WHEN r.payload ? 'category' AND NULLIF(r.payload->>'category', '') IS NOT NULL
                THEN jsonb_build_array(r.payload->>'category')
                ELSE '[]'::jsonb
            END,
            NULL,
            r.cover_url,
            COALESCE(r.images, '[]'::jsonb),
            COALESCE(r.payload, '{}'::jsonb),
            COALESCE(r.source, '{}'::jsonb),
            r.created_at,
            r.updated_at,
            r.deleted_at,
            COALESCE(r.search_text, ''),
            r.search_synced_at
        FROM recipes r
        ON CONFLICT (id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_index("ix_collections_search_tsv", table_name="collections")
    op.drop_index("idx_collections_user_status", table_name="collections")
    op.drop_index("idx_collections_user_kind_updated", table_name="collections")
    op.drop_table("collections")
