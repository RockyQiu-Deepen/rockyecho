from rest_framework import serializers
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        # 可以在鉴权 token 中添加自定义声明
        token['username'] = user.username
        return token

class UserSerializer(serializers.ModelSerializer):
    avatarUrl = serializers.CharField(source='avatar', required=False, allow_blank=True, allow_null=True)
    signature = serializers.CharField(source='description', required=False, allow_blank=True, allow_null=True)
    eventCount = serializers.IntegerField(source='event_count', read_only=True)
    follows = serializers.IntegerField(source='follows_count', read_only=True)
    followeds = serializers.IntegerField(source='fans_count', read_only=True)
    userId = serializers.UUIDField(source='id', read_only=True)

    class Meta:
        model = User
        fields = (
            'id', 'userId', 'username', 'nickname', 'email', 
            'avatar', 'avatarUrl', 'description', 'signature', 
            'level', 'eventCount', 'follows', 'followeds', 'is_staff', 'is_active', 'created_at'
        )

class ProfileUpdateSerializer(serializers.ModelSerializer):
    """专门用于修改个人资料，字段名和前端保持一致"""
    class Meta:
        model = User
        fields = ('nickname', 'avatar', 'description')
        extra_kwargs = {
            'nickname': {'required': False},
            'avatar': {'required': False, 'allow_blank': True, 'allow_null': True},
            'description': {'required': False, 'allow_blank': True, 'allow_null': True},
        }


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ('username', 'password', 'email')

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password']
        )
        return user
