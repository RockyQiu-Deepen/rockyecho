from django.contrib import admin
from .models import (
    Album,
    Artist,
    Genre,
    NeteaseSession,
    Playlist,
    PlaylistSong,
    Song,
    SongFeature,
    UserBehavior,
    UserFavoritePlaylist,
    UserLikeSong,
    UserPlaylistBehavior,
    UserPreference,
)

admin.site.register(Artist)
admin.site.register(Genre)
admin.site.register(NeteaseSession)
admin.site.register(Album)
admin.site.register(Song)
admin.site.register(Playlist)
admin.site.register(PlaylistSong)
admin.site.register(UserLikeSong)
admin.site.register(UserFavoritePlaylist)
admin.site.register(UserPlaylistBehavior)
admin.site.register(UserPreference)
admin.site.register(UserBehavior)
admin.site.register(SongFeature)
