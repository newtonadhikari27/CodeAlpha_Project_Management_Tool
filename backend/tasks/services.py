"""Task services: moving cards, permission checks."""
from tasks.models import Task


def apply_move(task, board, position=None):
    """Move ``task`` into ``board`` at ``position`` and sync its status.

    The column's status_key (To Do -> todo, Completed -> completed, ...) is
    copied onto the task so filters and project progress stay in sync.
    Positions of sibling cards are normalized 0..n-1.
    """
    old_board_id = task.board_id
    task.board = board
    if board.status_key:
        task.status = board.status_key
    task.save(update_fields=['board', 'status', 'updated_at'])

    from boards.services import resequence_board

    resequence_board(board, task=task, insert_at=position)

    # remove a gap in the source column (if the task moved between columns)
    if old_board_id and old_board_id != board.id:
        from boards.models import Board

        old_board = Board.objects.filter(pk=old_board_id).first()
        if old_board:
            resequence_board(old_board)
    return task


def can_edit_task(task, user):
    """Owner/admin may edit any task; members only their own/assigned tasks."""
    from api.permissions import get_role

    role = get_role(task.project, user)
    if role in ('owner', 'admin'):
        return True
    return task.created_by_id == user.id or task.assigned_to_id == user.id


def can_delete_task(task, user):
    """Owner/admin may delete any task; members only tasks they created."""
    from api.permissions import get_role

    role = get_role(task.project, user)
    if role in ('owner', 'admin'):
        return True
    return task.created_by_id == user.id


def next_position(board):
    last = board.tasks.order_by('-position').first()
    return (last.position + 1) if last else 0
