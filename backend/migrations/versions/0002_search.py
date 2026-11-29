"""Add versioned embeddings and PostgreSQL full-text search."""
from alembic import op

revision = "0002_search"
down_revision = "0001_workspace"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("ALTER TABLE documents ADD UNIQUE (user_id, id)")
    op.execute("""
        CREATE TABLE research_embeddings (
            owner_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind text NOT NULL CHECK (kind IN ('paper', 'chunk', 'claim', 'figure', 'evidence')),
            source_id text NOT NULL,
            document_id text,
            model text NOT NULL,
            model_revision text NOT NULL,
            dimensions integer NOT NULL CHECK (dimensions BETWEEN 1 AND 2000),
            content_checksum text NOT NULL CHECK (content_checksum ~ '^[0-9a-f]{64}$'),
            metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
            embedding vector NOT NULL CHECK (vector_dims(embedding) = dimensions),
            created_at timestamptz NOT NULL DEFAULT current_timestamp,
            FOREIGN KEY (owner_id, document_id) REFERENCES documents(user_id, id) ON DELETE CASCADE,
            PRIMARY KEY (owner_id, kind, source_id, model, model_revision, dimensions)
        )
    """)
    op.execute("""
        CREATE INDEX idx_embeddings_space ON research_embeddings
        (owner_id, model, model_revision, dimensions, kind)
    """)
    op.execute("""
        CREATE INDEX idx_chunks_fts ON chunks USING gin (to_tsvector('english', content))
    """)
    # The existing serving MiniLM space uses 384 dimensions. Other dimensions use exact search.
    op.execute("""
        CREATE INDEX idx_embeddings_cosine_384 ON research_embeddings USING hnsw
        ((embedding::vector(384)) vector_cosine_ops) WHERE dimensions = 384
    """)


def downgrade():
    raise RuntimeError("Restore an authorized backup to roll back this migration.")
