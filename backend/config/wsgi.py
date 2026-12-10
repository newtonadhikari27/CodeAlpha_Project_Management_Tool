"""
WSGI config for TaskFlow (plain HTTP, no WebSockets).

Use config/asgi.py (daphne/uvicorn) when you need real-time features.
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()
