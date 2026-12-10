"""Board (Kanban column) services: defaults, reassignment, resequencing."""
from boards.models import Board

DEFAULT_BOARDS = (
    ('To Do', 'todo'),
    ('In Progress', 'in_progress'),
    ('Review', 'review'),
    ('Completed', 'completed'),
)


def create_default_boards(project):
    """Create the four default Kanban columns for a new project."""
    boards = []
    for position, (name, status_key) in enumerate(DEFAULT_BOARDS):
        boards.append(
            Board.objects.create(
                project=project, name=name, position=position, status_key=status_key
            )
        )
    return boards


def reassign_board_tasks(board):
    """Move tasks of a deleted column into the first remaining column.

    The status follows the target column's status_key (if any)."""
    project = board.project
    first_board = (
        Board.objects.filter(project=project)
        .exclude(pk=board.pk)
        .order_by('position', 'id')
        .first()
    )
    if first_board is None:
        return 0  # last column -> cannot delete (guarded in the view)
    tasks = list(board.tasks.all())
    for position, task in enumerate(tasks):
        task.board = first_board
        if first_board.status_key:
            task.status = first_board.status_key
        task.position = position
        task.save(update_fields=['board', 'status', 'position', 'updated_at'])
    return len(tasks)


def resequence_board(board, task=None, insert_at=None):
    """Normalize positions in a column; optionally (re)insert ``task`` at index."""
    siblings = list(
        board.tasks.exclude(pk=getattr(task, 'pk', None)).order_by('position', 'id')
    )
    if task is not None and insert_at is not None:
        insert_at = max(0, min(insert_at, len(siblings)))
        siblings.insert(insert_at, task)
    elif task is not None:
        siblings.append(task)

    from tasks.models import Task

    for index, item in enumerate(siblings):
        Task.objects.filter(pk=item.pk).update(position=index)
    return len(siblings)
