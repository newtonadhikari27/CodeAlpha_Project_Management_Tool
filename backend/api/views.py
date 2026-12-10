"""Small common base for API views (kept minimal on purpose)."""
from rest_framework.views import APIView


class BaseAPIView(APIView):
    """All TaskFlow API views inherit from this.

    Authentication (JWT) and the default IsAuthenticated permission come from
    REST_FRAMEWORK settings; individual views may relax permissions.
    """
