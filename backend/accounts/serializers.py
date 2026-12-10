"""Serializers for registration, login (JWT) and profile management."""
from django.contrib.auth import authenticate, get_user_model, password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from accounts.models import Profile

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password2 = serializers.CharField(write_only=True, required=False, trim_whitespace=False)

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password', 'password2')
        extra_kwargs = {
            'email': {'required': True, 'allow_blank': False},
            'first_name': {'required': False, 'allow_blank': True},
            'last_name': {'required': False, 'allow_blank': True},
        }

    def validate_username(self, value):
        import re

        if not re.fullmatch(r'[\w.@+-]+', value or ''):
            raise serializers.ValidationError(
                'Username may only contain letters, digits and @/./+/-/_ characters.'
            )
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('A user with that username already exists.')
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=(value or '').strip()).exists():
            raise serializers.ValidationError('A user with that email already exists.')
        return value.strip()

    def validate(self, attrs):
        password = attrs.get('password')
        if not password or len(password) < 8:
            raise serializers.ValidationError({'password': 'Password must be at least 8 characters.'})
        password_validation.validate_password(password)
        password2 = attrs.get('password2')
        if password2 is not None and password2 != password:
            raise serializers.ValidationError({'password2': 'Passwords do not match.'})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2', None)
        return User.objects.create_user(**validated_data)


class UserSerializer(serializers.ModelSerializer):
    """Full representation of the logged-in user (with profile extras)."""

    avatar = serializers.SerializerMethodField()
    bio = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'username', 'email', 'first_name', 'last_name',
            'date_joined', 'avatar', 'bio',
        )
        read_only_fields = ('id', 'username', 'date_joined')

    def get_avatar(self, obj):
        profile = getattr(obj, 'profile', None)
        if profile and profile.avatar:
            try:
                return profile.avatar.url
            except (ValueError, AttributeError):
                return None
        return None

    def get_bio(self, obj):
        profile = getattr(obj, 'profile', None)
        return profile.bio if profile else ''


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Update profile fields (email, names, bio, avatar)."""

    email = serializers.EmailField(source='user.email')
    first_name = serializers.CharField(source='user.first_name', required=False, allow_blank=True)
    last_name = serializers.CharField(source='user.last_name', required=False, allow_blank=True)
    avatar = serializers.ImageField(required=False, allow_null=True)

    class Meta:
        model = Profile
        fields = ('email', 'first_name', 'last_name', 'bio', 'avatar')

    def validate_email(self, value):
        user = self.instance.user
        if User.objects.filter(email__iexact=value).exclude(pk=user.pk).exists():
            raise serializers.ValidationError('A user with that email already exists.')
        return value.strip()

    def update(self, instance, validated_data):
        user_data = validated_data.pop('user', {})
        user = instance.user
        if 'email' in user_data:
            user.email = user_data['email']
        if 'first_name' in user_data:
            user.first_name = user_data['first_name']
        if 'last_name' in user_data:
            user.last_name = user_data['last_name']
        user.save(update_fields=['email', 'first_name', 'last_name'])

        for field in ('bio', 'avatar'):
            if field in validated_data:
                setattr(instance, field, validated_data[field])
        instance.save()
        return instance


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_old_password(self, value):
        if not self.instance.check_password(value):
            raise serializers.ValidationError('Your current password is incorrect.')
        return value

    def validate_new_password(self, value):
        password_validation.validate_password(value, self.instance)
        return value

    def save(self, **kwargs):
        self.instance.set_password(self.validated_data['new_password'])
        self.instance.save()
        return self.instance


class LoginSerializer(TokenObtainPairSerializer):
    """JWT login that also accepts an email in the username field."""

    def validate(self, attrs):
        username = attrs.get(User.USERNAME_FIELD, '')
        if username and '@' in username:
            user = User.objects.filter(email__iexact=username).first()
            if user:
                attrs[User.USERNAME_FIELD] = user.username
        data = super().validate(attrs)
        data['user'] = UserSerializer(self.user, context=self.context).data
        return data

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        token['email'] = user.email
        return token
