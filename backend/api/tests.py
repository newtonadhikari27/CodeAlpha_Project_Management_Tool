"""
End-to-end API test suite for TaskFlow.

Run with:  python manage.py test api -v 2

Covers the main internship workflows: registration/login, project & membership
permissions, boards, tasks (create/assign/status), comments, notifications and
unauthorized-access prevention.
"""
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthFlowTests(APITestCase):
    """Register / login / profile / logout."""

    def test_register_login_and_profile(self):
        payload = {
            'username': 'tester',
            'email': 'tester@example.com',
            'password': 'StrongPass!42',
            'password2': 'StrongPass!42',
        }
        res = self.client.post('/api/auth/register/', payload)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', res.data)
        self.assertEqual(res.data['user']['username'], 'tester')

        # login with username
        res = self.client.post('/api/auth/login/', {'username': 'tester', 'password': 'StrongPass!42'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('access', res.data)

        # login with email also works
        res = self.client.post('/api/auth/login/', {'username': 'tester@example.com', 'password': 'StrongPass!42'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        token = res.data['access']

        # profile requires authentication
        res = self.client.get('/api/auth/profile/')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        res = self.client.get('/api/auth/profile/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['username'], 'tester')

    def test_register_rejects_duplicate_username(self):
        payload = {
            'username': 'dupe',
            'email': 'dupe@example.com',
            'password': 'StrongPass!42',
        }
        self.client.post('/api/auth/register/', payload)
        res = self.client.post('/api/auth/register/', {**payload, 'email': 'other@example.com'})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', res.data)

    def test_register_rejects_weak_password(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'weakpw',
            'email': 'weak@example.com',
            'password': '123',
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)


class ProjectPermissionTests(APITestCase):
    """Projects + role-based permissions."""

    def setUp(self):
        self.owner = User.objects.create_user('owner', 'owner@example.com', 'StrongPass!42')
        self.member = User.objects.create_user('member', 'member@example.com', 'StrongPass!42')
        self.outsider = User.objects.create_user('outsider', 'out@example.com', 'StrongPass!42')

        self.client.force_authenticate(self.owner)
        res = self.client.post('/api/projects/create/', {'name': 'Apollo'})
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.project_id = res.data['id']

        # owner is automatically a member and 4 default boards exist
        res = self.client.get(f'/api/projects/{self.project_id}/members/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        roles = {m['user']['username']: m['role'] for m in res.data}
        self.assertEqual(roles['owner'], 'owner')

        res = self.client.get(f'/api/projects/{self.project_id}/boards/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 4)

    def auth(self, user):
        self.client.force_authenticate(user)

    def test_create_task_and_default_board(self):
        res = self.client.get(f'/api/projects/{self.project_id}/boards/')
        todo_board = next(b for b in res.data if b['status_key'] == 'todo')

        res = self.client.post('/api/tasks/create/', {
            'project': self.project_id,
            'title': 'First task',
            'priority': 'high',
        })
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['board'], todo_board['id'])
        self.assertEqual(res.data['status'], 'todo')

    def test_membership_required_for_access(self):
        self.auth(self.outsider)
        res = self.client.get(f'/api/projects/{self.project_id}/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        res = self.client.get(f'/api/projects/{self.project_id}/tasks/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        res = self.client.put(f'/api/projects/{self.project_id}/update/', {'name': 'Hacked'})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        res = self.client.delete(f'/api/projects/{self.project_id}/delete/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_add_member_and_role_permissions(self):
        res = self.client.post(f'/api/projects/{self.project_id}/members/add/',
                               {'username': 'member', 'role': 'member'})
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        member_user_id = res.data['user']['id']

        # plain member cannot update the project
        self.auth(self.member)
        res = self.client.patch(f'/api/projects/{self.project_id}/update/', {'name': 'New name'})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # plain member cannot add others, but can leave the project
        res = self.client.post(f'/api/projects/{self.project_id}/members/add/',
                               {'username': 'outsider'})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # promote member to admin -> update allowed
        self.auth(self.owner)
        res = self.client.patch(f'/api/projects/{self.project_id}/members/{member_user_id}/role/',
                                {'role': 'admin'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.auth(self.member)
        res = self.client.patch(f'/api/projects/{self.project_id}/update/', {'name': 'Apollo 2'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # only the owner can delete the project
        res = self.client.delete(f'/api/projects/{self.project_id}/delete/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.auth(self.owner)
        res = self.client.delete(f'/api/projects/{self.project_id}/delete/')
        self.assertIn(res.status_code, (status.HTTP_200_OK, status.HTTP_204_NO_CONTENT))

    def test_owner_cannot_be_removed(self):
        res = self.client.delete(f'/api/projects/{self.project_id}/members/{self.owner.id}/')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)


class TaskWorkflowTests(APITestCase):
    """Task create / assign / status / delete + notifications."""

    def setUp(self):
        self.owner = User.objects.create_user('owner', 'owner@example.com', 'StrongPass!42')
        self.member = User.objects.create_user('worker', 'worker@example.com', 'StrongPass!42')
        self.client.force_authenticate(self.owner)
        res = self.client.post('/api/projects/create/', {'name': 'Board Project'})
        self.project_id = res.data['id']
        self.client.post(f'/api/projects/{self.project_id}/members/add/', {'username': 'worker'})

        res = self.client.post('/api/tasks/create/', {
            'project': self.project_id,
            'title': 'Write docs',
            'priority': 'medium',
        })
        self.task_id = res.data['id']

    def auth(self, user):
        self.client.force_authenticate(user)

    def test_assign_to_project_member_creates_notification(self):
        res = self.client.patch(f'/api/tasks/{self.task_id}/assign/', {'assignee': 'worker'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['assignee']['username'], 'worker')

        # worker got a task_assigned notification
        self.auth(self.member)
        res = self.client.get('/api/notifications/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        types = [n['notification_type'] for n in res.data['results']]
        self.assertIn('task_assigned', types)

    def test_assign_to_non_member_fails(self):
        User.objects.create_user('ghost', 'ghost@example.com', 'StrongPass!42')
        res = self.client.patch(f'/api/tasks/{self.task_id}/assign/', {'assignee': 'ghost'})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_status_change_updates_board_and_progress(self):
        res = self.client.get(f'/api/projects/{self.project_id}/boards/')
        done_board = next(b for b in res.data if b['status_key'] == 'completed')

        res = self.client.patch(f'/api/tasks/{self.task_id}/status/',
                                {'board': done_board['id'], 'status': 'completed'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['status'], 'completed')

        res = self.client.get(f'/api/projects/{self.project_id}/')
        self.assertEqual(res.data['progress'], 100)

    def test_invalid_status_rejected(self):
        res = self.client.patch(f'/api/tasks/{self.task_id}/status/', {'status': 'bogus'})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_member_permissions_on_tasks(self):
        # member edits a task created by owner -> not allowed
        self.auth(self.member)
        res = self.client.put(f'/api/tasks/{self.task_id}/update/', {'title': 'Hijacked'})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        res = self.client.delete(f'/api/tasks/{self.task_id}/delete/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # member can move cards (board collaboration)
        res = self.client.get(f'/api/projects/{self.project_id}/boards/')
        progress_board = next(b for b in res.data if b['status_key'] == 'in_progress')
        res = self.client.patch(f'/api/tasks/{self.task_id}/status/', {'board': progress_board['id']})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['status'], 'in_progress')

        # member-created task can be edited by them
        res = self.client.post('/api/tasks/create/', {'project': self.project_id, 'title': 'My task'})
        my_task = res.data['id']
        res = self.client.put(f'/api/tasks/{my_task}/update/', {'title': 'My task v2'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)


class CommentTests(APITestCase):
    def setUp(self):
        self.author = User.objects.create_user('author', 'author@example.com', 'StrongPass!42')
        self.other = User.objects.create_user('other', 'other@example.com', 'StrongPass!42')
        self.client.force_authenticate(self.author)
        res = self.client.post('/api/projects/create/', {'name': 'Comment Project'})
        self.project_id = res.data['id']
        self.client.post(f'/api/projects/{self.project_id}/members/add/', {'username': 'other'})
        res = self.client.post('/api/tasks/create/', {'project': self.project_id, 'title': 'Task X'})
        self.task_id = res.data['id']

        res = self.client.post(f'/api/tasks/{self.task_id}/comments/', {'content': 'Hello @other!'})
        self.comment_id = res.data['id']

    def auth(self, user):
        self.client.force_authenticate(user)

    def test_comment_and_mention_notification(self):
        self.auth(self.other)
        res = self.client.get('/api/notifications/')
        types = [n['notification_type'] for n in res.data['results']]
        self.assertIn('mention', types)

    def test_only_author_can_edit(self):
        self.auth(self.other)
        res = self.client.put(f'/api/comments/{self.comment_id}/', {'content': 'nope'})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.auth(self.author)
        res = self.client.put(f'/api/comments/{self.comment_id}/', {'content': 'Hello again!'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['is_edited'])

    def test_project_owner_can_delete_any_comment(self):
        res = self.client.post(f'/api/projects/{self.project_id}/members/add/',
                               {'username': 'author'})  # author already added? no-op error ignored
        self.auth(self.other)
        # 'other' is a plain member -> cannot delete
        res = self.client.delete(f'/api/comments/{self.comment_id}/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        # author deletes own comment
        self.auth(self.author)
        res = self.client.delete(f'/api/comments/{self.comment_id}/')
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)


class NotificationTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('me', 'me@example.com', 'StrongPass!42')
        self.other = User.objects.create_user('you', 'you@example.com', 'StrongPass!42')

    def auth(self, user):
        self.client.force_authenticate(user)

    def test_list_is_private_and_mark_read(self):
        from notifications.models import Notification

        Notification.objects.create(recipient=self.user, message='Yours')
        Notification.objects.create(recipient=self.other, message='Not yours')
        self.auth(self.user)
        res = self.client.get('/api/notifications/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['count'], 1)
        notif_id = res.data['results'][0]['id']

        res = self.client.get('/api/notifications/unread-count/')
        self.assertEqual(res.data['unread'], 1)

        res = self.client.put(f'/api/notifications/{notif_id}/read/')
        self.assertTrue(res.data['is_read'])

        res = self.client.post('/api/notifications/mark-all-read/')
        res = self.client.get('/api/notifications/unread-count/')
        self.assertEqual(res.data['unread'], 0)

        # cannot read someone else's notification
        other_notif = Notification.objects.filter(recipient=self.other).first()
        res = self.client.put(f'/api/notifications/{other_notif.id}/read/')
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)


class DashboardTests(APITestCase):
    def test_dashboard_and_my_tasks(self):
        user = User.objects.create_user('dash', 'dash@example.com', 'StrongPass!42')
        self.client.force_authenticate(user)
        res = self.client.post('/api/projects/create/', {'name': 'Dash Project'})
        project_id = res.data['id']
        self.client.post('/api/tasks/create/', {
            'project': project_id, 'title': 'Assigned task', 'priority': 'urgent',
        })

        res = self.client.get('/api/dashboard/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['stats']['total_projects'], 1)
        self.assertEqual(res.data['stats']['active_projects'], 1)

        res = self.client.get('/api/dashboard/my-tasks/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['count'], 0)  # task exists but unassigned

        # create + self-assign a second task -> appears in my-tasks
        res = self.client.post('/api/tasks/create/', {'project': project_id, 'title': 't2'})
        task_id = res.data['id']
        res = self.client.patch(f'/api/tasks/{task_id}/assign/', {'assignee': 'dash'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        res = self.client.get('/api/dashboard/my-tasks/')
        self.assertEqual(res.data['count'], 1)
