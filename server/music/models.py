import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone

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
    SOURCE_SYSTEM = "system"
    SOURCE_NETEASE = "netease"
    SOURCE_CHOICES = (
        (SOURCE_SYSTEM, "本地系统"),
        (SOURCE_NETEASE, "网易云镜像"),
    )

    name = models.CharField(max_length=255, verbose_name="歌手名称")
    avatar = models.CharField(max_length=500, blank=True, null=True, verbose_name="歌手照片")
    description = models.TextField(blank=True, null=True, verbose_name="歌手简介")
    source_type = models.CharField(max_length=32, choices=SOURCE_CHOICES, default=SOURCE_SYSTEM, verbose_name="来源")
    external_id = models.CharField(max_length=64, blank=True, null=True, db_index=True, verbose_name="外部歌手ID")

    class Meta:
        db_table = "music_artist"
        verbose_name = "歌手"
        verbose_name_plural = "歌手"
        unique_together = ("source_type", "external_id")

    def __str__(self):
        return self.name


class Genre(TimeStampedModel):
    """音乐流派/标签，用于用户冷启动偏好与歌曲分类。"""
    name = models.CharField(max_length=64, unique=True, verbose_name="流派名称")
    description = models.TextField(blank=True, null=True, verbose_name="流派说明")

    class Meta:
        db_table = "music_genre"
        verbose_name = "音乐流派"
        verbose_name_plural = "音乐流派"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Album(TimeStampedModel):
    """专辑表"""
    SOURCE_SYSTEM = "system"
    SOURCE_NETEASE = "netease"
    SOURCE_CHOICES = (
        (SOURCE_SYSTEM, "本地系统"),
        (SOURCE_NETEASE, "网易云镜像"),
    )

    title = models.CharField(max_length=255, verbose_name="专辑名称")
    artist = models.ForeignKey(Artist, on_delete=models.CASCADE, related_name="albums", verbose_name="歌手")
    cover_image = models.CharField(max_length=500, blank=True, null=True, verbose_name="专辑封面")
    release_date = models.DateField(blank=True, null=True, verbose_name="发行日期")
    source_type = models.CharField(max_length=32, choices=SOURCE_CHOICES, default=SOURCE_SYSTEM, verbose_name="来源")
    external_id = models.CharField(max_length=64, blank=True, null=True, db_index=True, verbose_name="外部专辑ID")

    class Meta:
        db_table = "music_album"
        verbose_name = "专辑"
        verbose_name_plural = "专辑"
        unique_together = ("source_type", "external_id")

    def __str__(self):
        return self.title


def get_song_upload_path(instance, filename):
    """根据歌曲的 ID 来生成上传的音频文件路径，便于后续 MP3 分析"""
    ext = filename.split('.')[-1]
    return f"songs/{instance.id}.{ext}"


class Song(TimeStampedModel):
    """歌曲表"""
    SOURCE_SYSTEM = "system"
    SOURCE_NETEASE = "netease"
    SOURCE_CHOICES = (
        (SOURCE_SYSTEM, "本地系统"),
        (SOURCE_NETEASE, "网易云镜像"),
    )

    title = models.CharField(max_length=255, verbose_name="歌曲名称")
    album = models.ForeignKey(Album, on_delete=models.SET_NULL, null=True, blank=True, related_name="songs", verbose_name="专辑")
    artists = models.ManyToManyField(Artist, related_name="songs", verbose_name="歌手")
    genres = models.ManyToManyField(Genre, blank=True, related_name="songs", verbose_name="流派")
    duration = models.PositiveIntegerField(default=0, verbose_name="时长(秒)")
    file_url = models.FileField(upload_to=get_song_upload_path, blank=True, null=True, verbose_name="音频文件")
    cover_image = models.CharField(max_length=500, blank=True, null=True, verbose_name="封面图片")
    lyric = models.TextField(blank=True, null=True, verbose_name="歌词")
    language = models.CharField(max_length=64, blank=True, null=True, verbose_name="语种")
    source_type = models.CharField(max_length=32, choices=SOURCE_CHOICES, default=SOURCE_SYSTEM, verbose_name="来源")
    external_id = models.CharField(max_length=64, blank=True, null=True, db_index=True, verbose_name="外部歌曲ID")
    external_url = models.CharField(max_length=500, blank=True, null=True, verbose_name="外部链接")
    play_count = models.PositiveIntegerField(default=0, verbose_name="播放量")
    is_active = models.BooleanField(default=True, verbose_name="是否上架")

    class Meta:
        db_table = "music_song"
        verbose_name = "歌曲"
        verbose_name_plural = "歌曲"
        ordering = ["-created_at"]
        unique_together = ("source_type", "external_id")

    def __str__(self):
        return self.title


class Playlist(TimeStampedModel):
    """歌单表"""
    SOURCE_SYSTEM = "system"
    SOURCE_NETEASE = "netease"
    SOURCE_CHOICES = (
        (SOURCE_SYSTEM, "本地系统"),
        (SOURCE_NETEASE, "网易云数据源"),
    )

    name = models.CharField(max_length=255, verbose_name="歌单名称")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="playlists", verbose_name="创建者")
    description = models.TextField(blank=True, null=True, verbose_name="歌单简介")
    cover_image = models.CharField(max_length=500, blank=True, null=True, verbose_name="封面图片")
    songs = models.ManyToManyField(Song, through="PlaylistSong", related_name="playlists", verbose_name="歌曲列表")
    is_public = models.BooleanField(default=True, verbose_name="是否公开")
    source_type = models.CharField(max_length=32, choices=SOURCE_CHOICES, default=SOURCE_SYSTEM, verbose_name="来源")
    external_id = models.CharField(max_length=64, blank=True, null=True, db_index=True, verbose_name="外部歌单ID")
    external_url = models.CharField(max_length=500, blank=True, null=True, verbose_name="外部链接")
    play_count = models.PositiveIntegerField(default=0, verbose_name="播放量")
    track_count = models.PositiveIntegerField(default=0, verbose_name="歌曲数量")
    creator_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="外部创建者")

    class Meta:
        db_table = "music_playlist"
        verbose_name = "歌单"
        verbose_name_plural = "歌单"
        unique_together = ("source_type", "external_id")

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


class UserFavoritePlaylist(models.Model):
    """用户收藏歌单，支持本地歌单和网易云镜像歌单。"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorite_playlists", verbose_name="用户")
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE, related_name="favorited_by", verbose_name="歌单")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="收藏时间")

    class Meta:
        db_table = "music_user_favorite_playlist"
        verbose_name = "用户收藏歌单"
        verbose_name_plural = "用户收藏歌单"
        unique_together = ("user", "playlist")

    def __str__(self):
        return f"{self.user} favorites {self.playlist}"


class UserPlaylistBehavior(models.Model):
    """用户对歌单的点击、收藏等行为，用于后续歌单推荐。"""
    BEHAVIOR_VIEW = "view"
    BEHAVIOR_FAVORITE = "favorite"
    BEHAVIOR_UNFAVORITE = "unfavorite"
    BEHAVIOR_PLAY = "play"
    BEHAVIOR_CHOICES = (
        (BEHAVIOR_VIEW, "查看"),
        (BEHAVIOR_FAVORITE, "收藏"),
        (BEHAVIOR_UNFAVORITE, "取消收藏"),
        (BEHAVIOR_PLAY, "播放歌单"),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="playlist_behaviors", verbose_name="用户")
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE, related_name="user_behaviors", verbose_name="歌单")
    behavior_type = models.CharField(max_length=32, choices=BEHAVIOR_CHOICES, verbose_name="行为类型")
    score = models.FloatField(default=0, verbose_name="行为评分")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        db_table = "music_user_playlist_behavior"
        verbose_name = "用户歌单行为"
        verbose_name_plural = "用户歌单行为"
        indexes = [
            models.Index(fields=["user", "playlist", "behavior_type"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.user} {self.behavior_type} {self.playlist}"


class UserPreference(models.Model):
    """用户冷启动偏好。"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="music_preferences", verbose_name="用户")
    genre = models.ForeignKey(Genre, on_delete=models.CASCADE, related_name="user_preferences", verbose_name="流派")
    weight = models.PositiveSmallIntegerField(default=1, verbose_name="偏好权重")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        db_table = "music_user_preference"
        verbose_name = "用户音乐偏好"
        verbose_name_plural = "用户音乐偏好"
        unique_together = ("user", "genre")

    def __str__(self):
        return f"{self.user} -> {self.genre}"


class UserBehavior(models.Model):
    """用户行为日志，用于后续生成评分矩阵。"""
    BEHAVIOR_PLAY = "play"
    BEHAVIOR_COMPLETE = "complete"
    BEHAVIOR_SKIP = "skip"
    BEHAVIOR_LIKE = "like"
    BEHAVIOR_UNLIKE = "unlike"
    BEHAVIOR_MV_VIEW = "mv_view"
    BEHAVIOR_CHOICES = (
        (BEHAVIOR_PLAY, "播放"),
        (BEHAVIOR_COMPLETE, "完整播放"),
        (BEHAVIOR_SKIP, "跳过"),
        (BEHAVIOR_LIKE, "收藏"),
        (BEHAVIOR_UNLIKE, "取消收藏"),
        (BEHAVIOR_MV_VIEW, "观看MV"),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="music_behaviors", verbose_name="用户")
    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name="user_behaviors", verbose_name="歌曲")
    behavior_type = models.CharField(max_length=32, choices=BEHAVIOR_CHOICES, verbose_name="行为类型")
    progress_ms = models.PositiveIntegerField(default=0, verbose_name="播放进度毫秒")
    duration_ms = models.PositiveIntegerField(default=0, verbose_name="歌曲总时长毫秒")
    score = models.FloatField(default=0, verbose_name="行为评分")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        db_table = "music_user_behavior"
        verbose_name = "用户音乐行为"
        verbose_name_plural = "用户音乐行为"
        indexes = [
            models.Index(fields=["user", "song", "behavior_type"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.user} {self.behavior_type} {self.song}"


class SongFeature(models.Model):
    """歌曲音频分析结果表。"""
    STATUS_PENDING = "pending"
    STATUS_READY = "ready"
    STATUS_FAILED = "failed"
    STATUS_SKIPPED = "skipped"
    STATUS_CHOICES = (
        (STATUS_PENDING, "待提取"),
        (STATUS_READY, "已完成"),
        (STATUS_FAILED, "提取失败"),
        (STATUS_SKIPPED, "暂不处理"),
    )

    song = models.OneToOneField(Song, on_delete=models.CASCADE, related_name="feature", verbose_name="歌曲")
    mel_spectrogram_path = models.CharField(max_length=500, blank=True, null=True, verbose_name="梅尔频谱路径")
    embedding_vector = models.JSONField(blank=True, null=True, verbose_name="音频特征向量")
    analysis_data = models.JSONField(blank=True, null=True, verbose_name="音乐分析指标")
    feature_status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING, verbose_name="特征状态")
    error_message = models.TextField(blank=True, null=True, verbose_name="错误信息")
    extracted_at = models.DateTimeField(blank=True, null=True, verbose_name="提取时间")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        db_table = "music_song_feature"
        verbose_name = "歌曲音频特征"
        verbose_name_plural = "歌曲音频特征"

    def mark_skipped(self):
        self.feature_status = self.STATUS_SKIPPED
        self.extracted_at = timezone.now()
        self.save(update_fields=["feature_status", "extracted_at", "updated_at"])

    def __str__(self):
        return f"{self.song} feature: {self.feature_status}"


class NeteaseSession(models.Model):
    """管理端维护的网易云数据源登录态。"""
    name = models.CharField(max_length=64, default="default", unique=True, verbose_name="会话名称")
    cookie = models.TextField(blank=True, null=True, verbose_name="网易云 Cookie")
    profile = models.JSONField(blank=True, null=True, verbose_name="账号信息")
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    last_login_at = models.DateTimeField(blank=True, null=True, verbose_name="最近登录时间")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        db_table = "music_netease_session"
        verbose_name = "网易云数据源会话"
        verbose_name_plural = "网易云数据源会话"

    def __str__(self):
        nickname = (self.profile or {}).get("profile", {}).get("nickname") if self.profile else None
        return nickname or self.name
