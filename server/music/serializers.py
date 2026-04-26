from rest_framework import serializers
from .models import Playlist

class PlaylistSerializer(serializers.ModelSerializer):
    coverImgUrl = serializers.CharField(source='cover_image', required=False, allow_blank=True, allow_null=True)
    subscribed = serializers.SerializerMethodField()

    class Meta:
        model = Playlist
        fields = ('id', 'name', 'description', 'coverImgUrl', 'subscribed', 'created_at')

    def get_subscribed(self, obj):
        # 本地系统简单鉴权: 不是自己建的即算订阅
        request = self.context.get('request')
        if request and request.user == obj.user:
            return False
        return True
