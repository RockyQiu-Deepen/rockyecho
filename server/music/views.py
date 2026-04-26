from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Playlist
from .serializers import PlaylistSerializer

class UserPlaylistsView(generics.ListCreateAPIView):
    serializer_class = PlaylistSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        user_id = self.request.query_params.get('uid')
        
        target_user = user
        if user_id:
            from django.contrib.auth import get_user_model
            UserModel = get_user_model()
            try:
                target_user = UserModel.objects.get(id=user_id)
            except (UserModel.DoesNotExist, ValueError):
                return Playlist.objects.none()

        # Ensure "喜欢的音乐" exists for the target user
        if not Playlist.objects.filter(user=target_user, name="我喜欢的音乐").exists() and \
           not Playlist.objects.filter(user=target_user, name="喜欢的音乐").exists():
            Playlist.objects.create(
                user=target_user,
                name="我喜欢的音乐",
                description=f"{target_user.nickname or target_user.username}喜欢的音乐"
            )

        return Playlist.objects.filter(user=target_user)

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            "code": 200,
            "playlist": serializer.data
        })

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
