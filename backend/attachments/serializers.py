from rest_framework import serializers

from api.serializers import UserLiteSerializer
from attachments.models import Attachment


class AttachmentSerializer(serializers.ModelSerializer):
    uploaded_by = serializers.SerializerMethodField()
    file = serializers.SerializerMethodField()
    file_size = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = (
            'id', 'task', 'file', 'file_name', 'file_size',
            'uploaded_by', 'uploaded_at',
        )

    def get_uploaded_by(self, obj):
        return UserLiteSerializer(obj.uploaded_by).data

    def get_file(self, obj):
        try:
            return obj.file.url
        except (ValueError, AttributeError):
            return None

    def get_file_size(self, obj):
        try:
            return obj.file.size
        except (ValueError, AttributeError, OSError):
            return None
