from django.urls import path
from .views import UserPlaylistsView

urlpatterns = [
    path('playlists/', UserPlaylistsView.as_view(), name='user_playlists'),
]
