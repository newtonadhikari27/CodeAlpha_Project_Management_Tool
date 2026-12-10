"""Activity feed helpers."""
from activity.models import Activity


def log_activity(project, user, action, description):
    """Create an Activity row (used by every mutating endpoint)."""
    return Activity.objects.create(
        project=project,
        user=user,
        action=action,
        description=(description or '')[:255],
    )
