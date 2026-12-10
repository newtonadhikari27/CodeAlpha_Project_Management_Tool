"""
Seed realistic demo data for TaskFlow.

Usage:
    python manage.py seed_demo            # no-op if demo users already exist
    python manage.py seed_demo --force    # wipe demo users/projects and reseed
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from activity.services import log_activity
from boards.services import create_default_boards
from comments.models import Comment
from notifications.services import notify
from projects.models import Project, ProjectMember
from tasks.models import Task

User = get_user_model()

DEMO_PASSWORD = 'Demo@1234'
TODAY = timezone.now().date()


class Command(BaseCommand):
    help = 'Create demo users, projects, boards, tasks, comments and notifications.'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Recreate demo data.')

    # ------------------------------------------------------------------ users
    def _ensure_users(self, force):
        demo_users = [
            ('alex', 'alex@taskflow.dev', 'Alex', 'Rivera',
             'Product-minded engineer who loves shipping fast.'),
            ('sarah', 'sarah@taskflow.dev', 'Sarah', 'Chen',
             'UX designer & frontend developer.'),
            ('mike', 'mike@taskflow.dev', 'Mike', 'Okafor',
             'Backend developer. Coffee powered.'),
            ('priya', 'priya@taskflow.dev', 'Priya', 'Sharma',
             'QA engineer and marketing all-rounder.'),
        ]
        users = {}
        for username, email, first, last, bio in demo_users:
            user = User.objects.filter(username=username).first()
            if user and force:
                user.delete()
                user = None
            if user is None:
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=DEMO_PASSWORD,
                    first_name=first,
                    last_name=last,
                )
            profile = getattr(user, 'profile', None)
            if profile:
                profile.bio = bio
                profile.save(update_fields=['bio'])
            users[username] = user

        admin = User.objects.filter(username='admin').first()
        if admin is None:
            admin = User.objects.create_superuser(
                username='admin',
                email='admin@taskflow.dev',
                password='Admin@1234',
                first_name='Site',
                last_name='Admin',
            )
        users['admin'] = admin
        return users

    # --------------------------------------------------------------- projects
    def _build_projects(self, users):
        alex, sarah, mike, priya = (
            users['alex'], users['sarah'], users['mike'], users['priya']
        )

        projects = []

        p1 = Project.objects.filter(name='Website Redesign').first()
        if p1 is None:
            p1 = Project.objects.create(
                owner=alex,
                name='Website Redesign',
                description=(
                    'Full redesign of the company marketing website: new brand '
                    'identity, responsive layout, faster pages and a cleaner '
                    'checkout funnel. Target: cut bounce rate by 20%.'
                ),
                start_date=TODAY - timedelta(days=21),
                due_date=TODAY + timedelta(days=24),
                status=Project.STATUS_ACTIVE,
            )
            ProjectMember.objects.create(project=p1, user=alex, role=ProjectMember.ROLE_OWNER)
            ProjectMember.objects.create(project=p1, user=sarah, role=ProjectMember.ROLE_ADMIN)
            ProjectMember.objects.create(project=p1, user=mike, role=ProjectMember.ROLE_MEMBER)
            ProjectMember.objects.create(project=p1, user=priya, role=ProjectMember.ROLE_MEMBER)
            create_default_boards(p1)
        projects.append(p1)

        p2 = Project.objects.filter(name='Mobile App MVP').first()
        if p2 is None:
            p2 = Project.objects.create(
                owner=sarah,
                name='Mobile App MVP',
                description=(
                    'First shippable version of the TaskFlow companion app: '
                    'login, task lists, notifications and offline sync.'
                ),
                start_date=TODAY - timedelta(days=10),
                due_date=TODAY + timedelta(days=45),
                status=Project.STATUS_PLANNING,
            )
            ProjectMember.objects.create(project=p2, user=sarah, role=ProjectMember.ROLE_OWNER)
            ProjectMember.objects.create(project=p2, user=mike, role=ProjectMember.ROLE_ADMIN)
            ProjectMember.objects.create(project=p2, user=alex, role=ProjectMember.ROLE_MEMBER)
            create_default_boards(p2)
        projects.append(p2)

        p3 = Project.objects.filter(name='Marketing Campaign Q3').first()
        if p3 is None:
            p3 = Project.objects.create(
                owner=alex,
                name='Marketing Campaign Q3',
                description=(
                    'Cross-channel launch campaign: landing pages, email '
                    'sequences, social assets and a launch-day webinar.',
                ),
                start_date=TODAY - timedelta(days=40),
                due_date=TODAY - timedelta(days=2),
                status=Project.STATUS_COMPLETED,
            )
            ProjectMember.objects.create(project=p3, user=alex, role=ProjectMember.ROLE_OWNER)
            ProjectMember.objects.create(project=p3, user=priya, role=ProjectMember.ROLE_ADMIN)
            create_default_boards(p3)
        projects.append(p3)

        return p1, p2, p3

    # ----------------------------------------------------------------- tasks
    def _board(self, project, status_key):
        return project.boards.filter(status_key=status_key).first() or project.boards.first()

    def _add_task(self, project, status_key, position, title, description='',
                  priority=Task.PRIORITY_MEDIUM, assignee=None, created_by=None,
                  due_offset=None, labels=''):
        board = self._board(project, status_key)
        due = (TODAY + timedelta(days=due_offset)) if due_offset is not None else None
        return Task.objects.create(
            project=project,
            board=board,
            title=title,
            description=description,
            assigned_to=assignee,
            created_by=created_by or project.owner,
            priority=priority,
            status=board.status_key or Task.STATUS_TODO,
            due_date=due,
            labels=labels,
            position=position,
        )

    def handle(self, *args, **options):
        force = options['force']
        users = self._ensure_users(force)
        alex, sarah, mike, priya = (
            users['alex'], users['sarah'], users['mike'], users['priya']
        )

        p1, p2, p3 = self._build_projects(users)

        # ------------------------------------------------ project 1 tasks
        if p1.tasks.count() == 0:
            t1 = self._add_task(
                p1, 'todo', 0, 'Design new homepage hero section',
                'Create three hero concepts with the new brand palette. '
                'Include desktop and mobile mockups.',
                Task.PRIORITY_HIGH, sarah, alex, due_offset=4, labels='design, frontend',
            )
            t2 = self._add_task(
                p1, 'todo', 1, 'Audit current site performance',
                'Run Lighthouse on the top 10 pages and summarize the results.',
                Task.PRIORITY_LOW, mike, alex, due_offset=9, labels='research',
            )
            t3 = self._add_task(
                p1, 'in_progress', 0, 'Implement responsive navigation',
                'Rebuild the header with the accessible menu and sticky CTA.',
                Task.PRIORITY_HIGH, mike, alex, due_offset=2, labels='frontend',
            )
            t4 = self._add_task(
                p1, 'in_progress', 1, 'Checkout funnel copy update',
                'Rewrite the checkout microcopy to reduce drop-offs.',
                Task.PRIORITY_MEDIUM, priya, alex, due_offset=6, labels='content',
            )
            t5 = self._add_task(
                p1, 'review', 0, 'Brand color palette proposal',
                'Finalize primary/secondary colors and share for review.',
                Task.PRIORITY_MEDIUM, sarah, alex, due_offset=1, labels='design',
            )
            t6 = self._add_task(
                p1, 'completed', 0, 'Kick-off meeting & requirements',
                'Collected requirements from stakeholders; see summary doc.',
                Task.PRIORITY_LOW, alex, alex, due_offset=-15, labels='meeting',
            )
            t7 = self._add_task(
                p1, 'completed', 1, 'Set up project repository',
                'Mono-repo with CI pipeline configured.',
                Task.PRIORITY_LOW, mike, alex, due_offset=-10, labels='devops',
            )

            Comment.objects.create(
                task=t3, user=alex,
                content='Looking good @mike! Please make sure the menu works on tablets too.',
            )
            Comment.objects.create(
                task=t3, user=mike,
                content='On it. I will test at 768px and 1024px breakpoints.',
            )
            Comment.objects.create(
                task=t5, user=priya,
                content='The amber accent feels too warm for our brand. @sarah can we try teal?',
            )

            notify(sarah, alex, 'Alex Rivera assigned you a new task: "Design new homepage hero section".',
                   'task_assigned', p1, t1)
            notify(mike, alex, 'Alex Rivera assigned you a new task: "Implement responsive navigation".',
                   'task_assigned', p1, t3)
            notify(sarah, priya, 'Priya Sharma mentioned you on "Brand color palette proposal".',
                   'mention', p1, t5)
            notify(alex, mike, 'Mike Okafor moved task "Set up project repository" to Completed.',
                   'task_status_changed', p1, t7)

            log_activity(p1, alex, 'project_created', 'created the project "Website Redesign"')
            log_activity(p1, alex, 'member_added', 'added sarah to the project as admin')
            log_activity(p1, alex, 'member_added', 'added mike to the project as member')
            log_activity(p1, alex, 'task_created', 'created task "Design new homepage hero section"')
            log_activity(p1, alex, 'task_assigned', 'assigned task "Implement responsive navigation" to mike')
            log_activity(p1, mike, 'task_status_changed', 'moved task "Set up project repository" to Completed')
            log_activity(p1, priya, 'comment_added', 'commented on task "Brand color palette proposal"')

        # ------------------------------------------------ project 2 tasks
        if p2.tasks.count() == 0:
            self._add_task(
                p2, 'todo', 0, 'Define MVP feature scope',
                'Cut the wishlist down to the smallest launchable feature set.',
                Task.PRIORITY_HIGH, sarah, sarah, due_offset=5, labels='planning',
            )
            self._add_task(
                p2, 'todo', 1, 'Choose state management library',
                'Compare Redux Toolkit, Zustand and Jotai; write a decision doc.',
                Task.PRIORITY_MEDIUM, mike, sarah, due_offset=12, labels='research',
            )
            self._add_task(
                p2, 'in_progress', 0, 'Scaffold React Native project',
                'Expo setup, CI builds and folder structure.',
                Task.PRIORITY_URGENT, mike, sarah, due_offset=-1, labels='setup',
            )
            self._add_task(
                p2, 'review', 0, 'Login screen wireframes',
                'Two flows: email/password and magic link.',
                Task.PRIORITY_MEDIUM, sarah, sarah, due_offset=3, labels='design',
            )

        # ------------------------------------------------ project 3 tasks
        if p3.tasks.count() == 0:
            self._add_task(
                p3, 'completed', 0, 'Launch-day webinar',
                'Event delivered; 412 attendees recorded.',
                Task.PRIORITY_HIGH, priya, alex, due_offset=-20, labels='event',
            )
            self._add_task(
                p3, 'completed', 1, 'Email sequence (5 emails)',
                'All five launch emails shipped on schedule.',
                Task.PRIORITY_MEDIUM, priya, alex, due_offset=-25, labels='email',
            )

        # ---------------------------------------------------------------- report
        self.stdout.write(self.style.SUCCESS('Demo data ready!'))
        self.stdout.write('')
        self.stdout.write('  Login accounts (password for all demo users: %s):' % DEMO_PASSWORD)
        self.stdout.write('    alex   (owner of "Website Redesign")')
        self.stdout.write('    sarah  (owner of "Mobile App MVP", admin on Website Redesign)')
        self.stdout.write('    mike   (member)')
        self.stdout.write('    priya  (member / admin on Marketing Campaign)')
        self.stdout.write('    admin  (superuser, password: Admin@1234)')
        self.stdout.write('')
        self.stdout.write(
            f'  Projects: {Project.objects.count()} | Tasks: {Task.objects.count()} | '
            f'Comments: {Comment.objects.count()}'
        )
