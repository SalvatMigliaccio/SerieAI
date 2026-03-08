"""
Migration: Aggiungi tabelle per giocatori, infortuni, squalifiche e risultati dettagliati

Revision ID: 003
Revises: 002
Create Date: 2026-03-08 15:30:00
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'  # Modifica con l'ID della tua ultima migration
branch_labels = None
depends_on = None


def upgrade():
    # Tabella Players
    op.create_table(
        'players',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('external_id', sa.String(length=50), nullable=True),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('team_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.String(length=20), nullable=True),
        sa.Column('number', sa.Integer(), nullable=True),
        sa.Column('age', sa.Integer(), nullable=True),
        sa.Column('nationality', sa.String(length=50), nullable=True),
        sa.Column('appearances', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('goals', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('assists', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('yellow_cards', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('red_cards', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('minutes_played', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('average_rating', sa.Float(), nullable=True),
        sa.Column('form_rating', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['team_id'], ['teams.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_players_external_id'), 'players', ['external_id'], unique=True)

    # Tabella Injuries
    op.create_table(
        'injuries',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('player_id', sa.Integer(), nullable=False),
        sa.Column('injury_type', sa.String(length=100), nullable=True),
        sa.Column('severity', sa.String(length=20), nullable=True),
        sa.Column('start_date', sa.DateTime(), nullable=False),
        sa.Column('expected_return', sa.DateTime(), nullable=True),
        sa.Column('actual_return', sa.DateTime(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=True, server_default='active'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['player_id'], ['players.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_injuries_player_id'), 'injuries', ['player_id'], unique=False)
    op.create_index(op.f('ix_injuries_status'), 'injuries', ['status'], unique=False)

    # Tabella Suspensions
    op.create_table(
        'suspensions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('player_id', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(length=200), nullable=True),
        sa.Column('matches_banned', sa.Integer(), nullable=False),
        sa.Column('matches_served', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('start_matchday', sa.Integer(), nullable=False),
        sa.Column('end_matchday', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=True, server_default='active'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['player_id'], ['players.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_suspensions_player_id'), 'suspensions', ['player_id'], unique=False)
    op.create_index(op.f('ix_suspensions_status'), 'suspensions', ['status'], unique=False)

    # Tabella Match Results
    op.create_table(
        'match_results',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('match_id', sa.Integer(), nullable=False),
        sa.Column('home_possession', sa.Integer(), nullable=True),
        sa.Column('away_possession', sa.Integer(), nullable=True),
        sa.Column('home_shots', sa.Integer(), nullable=True),
        sa.Column('away_shots', sa.Integer(), nullable=True),
        sa.Column('home_shots_on_target', sa.Integer(), nullable=True),
        sa.Column('away_shots_on_target', sa.Integer(), nullable=True),
        sa.Column('home_corners', sa.Integer(), nullable=True),
        sa.Column('away_corners', sa.Integer(), nullable=True),
        sa.Column('home_fouls', sa.Integer(), nullable=True),
        sa.Column('away_fouls', sa.Integer(), nullable=True),
        sa.Column('home_yellow_cards', sa.Integer(), nullable=True),
        sa.Column('away_yellow_cards', sa.Integer(), nullable=True),
        sa.Column('home_red_cards', sa.Integer(), nullable=True),
        sa.Column('away_red_cards', sa.Integer(), nullable=True),
        sa.Column('home_xg', sa.Float(), nullable=True),
        sa.Column('away_xg', sa.Float(), nullable=True),
        sa.Column('source', sa.String(length=50), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['match_id'], ['matches.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_match_results_match_id'), 'match_results', ['match_id'], unique=True)

    # Tabella External Data Sources
    op.create_table(
        'external_data_sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('source_name', sa.String(length=50), nullable=False),
        sa.Column('last_sync', sa.DateTime(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=True, server_default='active'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('requests_made', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('rate_limit_reset', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_external_data_sources_source_name'), 'external_data_sources', ['source_name'], unique=True)


def downgrade():
    op.drop_index(op.f('ix_external_data_sources_source_name'), table_name='external_data_sources')
    op.drop_table('external_data_sources')
    
    op.drop_index(op.f('ix_match_results_match_id'), table_name='match_results')
    op.drop_table('match_results')
    
    op.drop_index(op.f('ix_suspensions_status'), table_name='suspensions')
    op.drop_index(op.f('ix_suspensions_player_id'), table_name='suspensions')
    op.drop_table('suspensions')
    
    op.drop_index(op.f('ix_injuries_status'), table_name='injuries')
    op.drop_index(op.f('ix_injuries_player_id'), table_name='injuries')
    op.drop_table('injuries')
    
    op.drop_index(op.f('ix_players_external_id'), table_name='players')
    op.drop_table('players')
