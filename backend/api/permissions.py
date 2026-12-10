"""
Shared permission helpers for TaskFlow.

Roles (ProjectMember.role):  member < admin < owner
The project creator always has the implicit ``owner`` role.
"""
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission

from projects.models import Project, ProjectMember

ROLE_WEIGHT = {'member': 0, 'admin': 1, 'owner': 2}


def get_membership(project, user):
    if user is None or not getattr(user, 'is_authenticated', False):
        return None
    return ProjectMember.objects.filter(project=project, user=user).first()


def get_role(project, user):
    """Return 'owner' | 'admin' | 'member' | None (non-member)."""
    if user is None or not getattr(user, 'is_authenticated', False):
        return None
    if project.owner_id == user.id:
        return 'owner'
    membership = get_membership(project, user)
    return membership.role if membership else None


def user_in_role(user, project, min_role='member'):
    role = get_role(project, user)
    return role is not None and ROLE_WEIGHT[role] >= ROLE_WEIGHT.get(min_role, 0)


def require_role(user, project, min_role='member'):
    """Raise PermissionDenied unless the user holds at least ``min_role``."""
    if not user_in_role(user, project, min_role):
        raise PermissionDenied(
            detail=f'This action requires the "{min_role}" role on this project.'
        )
    return get_role(project, user)


def get_project_or_403(project_id, user):
    """Fetch a project; 404 if missing, 403 if the user is not a member."""
    try:
        project = Project.objects.get(pk=project_id)
    except Project.DoesNotExist:
        raise NotFound(detail='Project not found.')
    if get_role(project, user) is None:
        raise PermissionDenied(detail='You are not a member of this project.')
    return project


class IsProjectMember(BasePermission):
    """Object-level permission: obj is a Project or has a ``project`` FK."""

    message = 'You are not a member of this project.'

    def has_object_permission(self, request, view, obj):
        project = obj if isinstance(obj, Project) else getattr(obj, 'project', None)
        if project is None:
            return False
        return get_role(project, request.user) is not None
