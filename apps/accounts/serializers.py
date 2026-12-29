from django.contrib.auth import get_user_model
from rest_framework import serializers


class UserSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='first_name')
    avatar = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = ['id', 'name', 'email', 'avatar']

    def get_avatar(self, user) -> str | None:
        return next((identity.avatar_url for identity in user.identities.all() if identity.avatar_url), None)


class LoginCodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=128)


class RefreshTokenSerializer(serializers.Serializer):
    refresh_token = serializers.CharField()


class AccessTokenResponseSerializer(serializers.Serializer):
    access_token = serializers.CharField()
    token_type = serializers.CharField(help_text='Always `Bearer`')
    expires_in = serializers.IntegerField(help_text='Lifetime of the access token in seconds')


class LoginResponseSerializer(AccessTokenResponseSerializer):
    refresh_token = serializers.CharField()
    user = UserSerializer()
