"""alter_alert_detection_fk_to_restrict

Revision ID: 344f22288ca0
Revises: 6cbb951b5512
Create Date: 2026-11-18 21:58:26.741840

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '344f22288ca0'
down_revision: Union[str, Sequence[str], None] = '6cbb951b5512'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Upgrade schema:
    Change alerts.detection_id foreign key from ON DELETE CASCADE to ON DELETE RESTRICT
    to prevent accidental deletion of historical security alerts.
    """
    op.drop_constraint('alerts_detection_id_fkey', 'alerts', type_='foreignkey')
    op.create_foreign_key(
        'alerts_detection_id_fkey',
        'alerts',
        'detections',
        ['detection_id'],
        ['id'],
        ondelete='RESTRICT'
    )


def downgrade() -> None:
    """
    Downgrade schema:
    Reverts alerts.detection_id foreign key back to ON DELETE CASCADE.
    """
    op.drop_constraint('alerts_detection_id_fkey', 'alerts', type_='foreignkey')
    op.create_foreign_key(
        'alerts_detection_id_fkey',
        'alerts',
        'detections',
        ['detection_id'],
        ['id'],
        ondelete='CASCADE'
    )
