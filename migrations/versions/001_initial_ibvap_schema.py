"""001_initial_ibvap_schema

Revision ID: 001_initial
Revises: 
Create Date: 2026-09-07 18:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Cameras table
    op.create_table(
        'cameras',
        sa.Column('camera_id', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('location', sa.String(length=100), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('source_type', sa.String(length=20), server_default='rtsp', nullable=False),
        sa.Column('status', sa.String(length=20), server_default='online', nullable=False),
        sa.Column('enabled', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('camera_id')
    )
    op.create_index('ix_cameras_camera_id', 'cameras', ['camera_id'], unique=False)

    # 2. Tracks table
    op.create_table(
        'tracks',
        sa.Column('id', sa.CHAR(length=36), nullable=False),
        sa.Column('track_id', sa.String(length=50), nullable=False),
        sa.Column('camera_id', sa.String(length=50), nullable=False),
        sa.Column('object_type', sa.String(length=50), nullable=False),
        sa.Column('first_seen', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('last_seen', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('frame_count', sa.Integer(), server_default='1', nullable=False),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.camera_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('track_id', 'camera_id', 'first_seen', name='uq_track_camera_first_seen')
    )
    op.create_index('ix_tracks_track_id', 'tracks', ['track_id'], unique=False)
    op.create_index('ix_tracks_camera_id', 'tracks', ['camera_id'], unique=False)
    op.create_index('idx_tracks_camera_last_seen', 'tracks', ['camera_id', sa.text('last_seen DESC')])

    # 3. Events table
    op.create_table(
        'events',
        sa.Column('event_id', sa.String(length=50), nullable=False),
        sa.Column('camera_id', sa.String(length=50), nullable=False),
        sa.Column('track_id', sa.String(length=50), nullable=False),
        sa.Column('timestamp', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('event_type', sa.String(length=50), server_default='threat', nullable=False),
        sa.Column('object_type', sa.String(length=50), nullable=False),
        sa.Column('bbox', sa.JSON(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('zone', sa.String(length=50), nullable=False),
        sa.Column('night', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('direction', sa.String(length=30), nullable=False),
        sa.Column('dwell_seconds', sa.Integer(), server_default='0', nullable=False),
        sa.Column('ttf_seconds', sa.Integer(), nullable=True),
        sa.Column('ttf_status', sa.String(length=50), nullable=True),
        sa.Column('threat_score', sa.Integer(), nullable=False),
        sa.Column('severity', sa.String(length=20), nullable=False),
        sa.Column('reasons', sa.JSON(), nullable=False),
        sa.Column('association_confidence', sa.Float(), nullable=True),
        sa.Column('related_event_ids', sa.JSON(), server_default='[]', nullable=False),
        sa.Column('acknowledged', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('acknowledged_by', sa.String(length=100), nullable=True),
        sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('operator_note', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint('threat_score >= 0 AND threat_score <= 100', name='chk_threat_score_range'),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.camera_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('event_id')
    )
    op.create_index('ix_events_event_id', 'events', ['event_id'], unique=False)
    op.create_index('ix_events_camera_id', 'events', ['camera_id'], unique=False)
    op.create_index('ix_events_track_id', 'events', ['track_id'], unique=False)
    op.create_index('ix_events_timestamp', 'events', ['timestamp'], unique=False)
    op.create_index('ix_events_severity', 'events', ['severity'], unique=False)
    op.create_index('idx_events_timestamp_desc', 'events', [sa.text('timestamp DESC')])
    op.create_index('idx_events_severity_timestamp', 'events', ['severity', sa.text('timestamp DESC')])
    op.create_index('idx_events_camera_timestamp', 'events', ['camera_id', sa.text('timestamp DESC')])
    op.create_index('idx_events_threat_score_desc', 'events', [sa.text('threat_score DESC')])

    # 4. Evidence table
    op.create_table(
        'evidence',
        sa.Column('evidence_id', sa.String(length=50), nullable=False),
        sa.Column('event_id', sa.String(length=50), nullable=False),
        sa.Column('camera_id', sa.String(length=50), nullable=False),
        sa.Column('image_path', sa.String(length=255), nullable=True),
        sa.Column('clip_path', sa.String(length=255), nullable=True),
        sa.Column('quality_score', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('quality_breakdown', sa.JSON(), nullable=True),
        sa.Column('is_best_evidence', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('timestamp', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('bytes_size', sa.BigInteger(), nullable=True),
        sa.Column('checksum_sha256', sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.camera_id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['events.event_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('evidence_id')
    )
    op.create_index('ix_evidence_evidence_id', 'evidence', ['evidence_id'], unique=False)
    op.create_index('ix_evidence_event_id', 'evidence', ['event_id'], unique=False)
    op.create_index('ix_evidence_camera_id', 'evidence', ['camera_id'], unique=False)
    op.create_index('idx_evidence_event_timestamp', 'evidence', ['event_id', sa.text('timestamp DESC')])

    # 5. Camera Health table
    op.create_table(
        'camera_health',
        sa.Column('id', sa.CHAR(length=36), nullable=False),
        sa.Column('camera_id', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='online', nullable=False),
        sa.Column('fps', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('latency_ms', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('resolution', sa.String(length=50), server_default='1920x1080', nullable=False),
        sa.Column('brightness', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('blur_score', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('contrast', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('frozen', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('dropped_frames', sa.Integer(), server_default='0', nullable=False),
        sa.Column('quality', sa.String(length=20), server_default='good', nullable=False),
        sa.Column('recorded_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.camera_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_camera_health_camera_id', 'camera_health', ['camera_id'], unique=False)
    op.create_index('ix_camera_health_recorded_at', 'camera_health', ['recorded_at'], unique=False)
    op.create_index('idx_camera_health_recorded_at_desc', 'camera_health', ['camera_id', sa.text('recorded_at DESC')])


def downgrade() -> None:
    op.drop_table('camera_health')
    op.drop_table('evidence')
    op.drop_table('events')
    op.drop_table('tracks')
    op.drop_table('cameras')
