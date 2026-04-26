import uuid
from django.db import models
from django.conf import settings

User = settings.AUTH_USER_MODEL

class TimeStampedModel(models.Model):
    """
    Abstract base class for models that need created_at and updated_at.
    提供创建时间和更新时间的抽象基类。
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        abstract = True


class Artist(TimeStampedModel):
    """歌手表"""
    name = models.CharField(max_length=255, verbose_name="歌手名称")
    avatar = models.CharField(max_length=500, blank=True, null=True, verbose_name="歌手照片")
    description = models.TextField(blank=True, null=True, verbose_name="歌手简介")

    class Meta:
        db_table = "music_artist"
        verbose_name = "歌手"
        verbose_name_plural = "歌手"

    def __str__(self):
        return self.name


class Album(TimeStampedModel):
    """专辑表"""
    title = models.CharField(max_length=255, verbose_name="专辑名称")
    artist = models.ForeignKey(Artist, on_delete=models.CASCADE, related_name="albums", verbose_name="歌手")
    cover_image = models.CharField(max_length=500, blank=True, null=True, verbose_name="专辑封面")
    release_date = models.DateField(blank=True, null=True, verbose_name="发行日期")

    class Meta:
        db_table = "music_album"
        verbose_name = "专辑"
        verbose_name_plural = "专辑"

    def __str__(self):
        return self.title


def get_song_upload_path(instance, filename):
    """根据歌曲的 ID 来生成上传的音频文件路径，便于后续 MP3 分析"""
    ext = filename.split('.')[-1]
    return f"songs/{instance.id}.{ext}"


class Song(TimeStampedModel):
    """歌曲表"""
    title = models.CharField(max_length=255, verbose_name="歌曲名称")
    album = models.ForeignKey(Album, on_delete=models.SET_NULL, null=True, blank=True, related_name="songs", verbose_name="专辑")
    artists = models.ManyToManyField(Artist, related_name="songs", verbose_name="歌手")
    duration = models.PositiveIntegerField(default=0, verbose_name="时长(秒)")
    file_url = models.FileField(upload_to=get_song_upload_path, blank=True, null=True, verbose_name="音频文件")

    class Meta:
        db_table = "music_song"
        verbose_name = "歌曲"
        verbose_name_plural = "歌曲"

    def __str__(self):
        return self.title


class Playlist(TimeStampedModel):
    """歌单表"""
    name = models.CharField(max_length=255, verbose_name="歌单名称")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="playlists", verbose_name="创建者")
    description = models.TextField(blank=True, null=True, verbose_name="歌单简介")
    cover_image = models.CharField(max_length=500, blank=True, null=True, verbose_name="封面图片")
    songs = models.ManyToManyField(Song, through="PlaylistSong", related_name="playlists", verbose_name="歌曲列表")

    class Meta:
        db_table = "music_playlist"
        verbose_name = "歌单"
        verbose_name_plural = "歌单"

    def __str__(self):
        return self.name


class PlaylistSong(models.Model):
    """歌单-歌曲关联表 (带排序功能)"""
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE, related_name="playlist_songs", verbose_name="歌单")
    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name="playlist_songs", verbose_name="歌曲")
    sort_order = models.PositiveIntegerField(default=0, verbose_name="排序位置")

    class Meta:
        db_table = "music_playlist_song"
        verbose_name = "歌单歌曲关联"
        verbose_name_plural = "歌单歌曲关联"
        unique_together = ('playlist', 'song')
        ordering = ['sort_order']

    def __str__(self):
        return f"{self.playlist.name} - {self.song.title}"


class UserLikeSong(models.Model):
    """用户喜欢歌曲关联表"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="liked_songs_relations", verbose_name="用户")
    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name="liked_by_users", verbose_name="歌曲")
    liked_at = models.DateTimeField(auto_now_add=True, verbose_name="收藏时间")

    class Meta:
        db_table = "music_user_like_song"
        verbose_name = "用户喜欢歌曲"
        verbose_name_plural = "用户喜欢歌曲"
        unique_together = ('user', 'song')

    def __str__(self):
        return f"{self.user.username} likes {self.song.title}"
