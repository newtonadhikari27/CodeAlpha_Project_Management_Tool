from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL, dispatch_uid='create_user_profile')
def create_user_profile(sender, instance, created, **kwargs):
    """Make sure every user always has a Profile row."""
    if created:
        Profile.objects.get_or_create(user=instance)
