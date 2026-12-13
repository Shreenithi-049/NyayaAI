"""Add extraction metadata and processing jobs

Revision ID: 20250115_01
Revises: 20260824_01_create_multilingual_index
Create Date: 2025-01-15

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20250115_01'
down_revision = '20260824_01'
branch_labels = None
depends_on = None


def upgrade():
    # Add extraction metadata columns to legal_documents
    op.add_column('legal_documents', sa.Column('extraction_method', sa.String(), nullable=True))
    op.add_column('legal_documents', sa.Column('detected_language', sa.String(), nullable=True))
    op.add_column('legal_documents', sa.Column('language_confidence', sa.Float(), nullable=True))
    op.add_column('legal_documents', sa.Column('extraction_status', sa.String(), nullable=True))
    op.add_column('legal_documents', sa.Column('extraction_metadata', sa.Text(), nullable=True))
    
    # Create processing_jobs table
    op.create_table(
        'processing_jobs',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('job_type', sa.Enum('PDF_EXTRACTION', 'DOCUMENT_PROCESSING', 'MULTILINGUAL_INDEXING', 'EMBEDDING_GENERATION', name='jobtype'), nullable=False),
        sa.Column('status', sa.Enum('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED', 'CANCELLED', name='jobstatus'), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=True),
        sa.Column('file_path', sa.String(), nullable=True),
        sa.Column('file_hash', sa.String(length=64), nullable=True),
        sa.Column('attempts', sa.Integer(), nullable=True, default=0),
        sa.Column('max_attempts', sa.Integer(), nullable=True, default=3),
        sa.Column('current_stage', sa.String(), nullable=True),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('result_summary', sa.Text(), nullable=True),
        sa.Column('processing_time_seconds', sa.Float(), nullable=True),
        sa.Column('detected_language', sa.String(), nullable=True),
        sa.Column('extraction_method', sa.String(), nullable=True),
        sa.Column('confidence_score', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes for processing_jobs
    op.create_index('ix_processing_jobs_id', 'processing_jobs', ['id'])
    op.create_index('ix_processing_jobs_job_type', 'processing_jobs', ['job_type'])
    op.create_index('ix_processing_jobs_status', 'processing_jobs', ['status'])
    op.create_index('ix_processing_jobs_document_id', 'processing_jobs', ['document_id'])
    op.create_index('ix_processing_jobs_file_hash', 'processing_jobs', ['file_hash'])


def downgrade():
    # Drop processing_jobs table
    op.drop_index('ix_processing_jobs_file_hash', table_name='processing_jobs')
    op.drop_index('ix_processing_jobs_document_id', table_name='processing_jobs')
    op.drop_index('ix_processing_jobs_status', table_name='processing_jobs')
    op.drop_index('ix_processing_jobs_job_type', table_name='processing_jobs')
    op.drop_index('ix_processing_jobs_id', table_name='processing_jobs')
    op.drop_table('processing_jobs')

    # Drop enum types on dialects that support DROP TYPE
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute('DROP TYPE IF EXISTS jobstatus')
        op.execute('DROP TYPE IF EXISTS jobtype')
    
    # Remove extraction metadata columns from legal_documents
    op.drop_column('legal_documents', 'extraction_metadata')
    op.drop_column('legal_documents', 'extraction_status')
    op.drop_column('legal_documents', 'language_confidence')
    op.drop_column('legal_documents', 'detected_language')
    op.drop_column('legal_documents', 'extraction_method')
