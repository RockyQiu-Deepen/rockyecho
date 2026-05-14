from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.db import transaction
from .models import (
    Album,
    Artist,
    Genre,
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

User = get_user_model()


class GenreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Genre
        fields = ("id", "name", "description")


class ArtistSerializer(serializers.ModelSerializer):
    picUrl = serializers.CharField(source="avatar", read_only=True)
    source = serializers.CharField(source="source_type", read_only=True)
    externalId = serializers.CharField(source="external_id", read_only=True)

    class Meta:
        model = Artist
        fields = ("id", "name", "avatar", "picUrl", "description", "source", "externalId")


class AlbumSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="artist.name", read_only=True)

    class Meta:
        model = Album
        fields = ("id", "title", "artist", "artist_name", "cover_image", "release_date")


class SongSerializer(serializers.ModelSerializer):
    """本地歌曲序列化，同时兼容前端网易云歌曲字段结构。"""
    name = serializers.CharField(source="title", read_only=True)
    dt = serializers.SerializerMethodField()
    ar = serializers.SerializerMethodField()
    al = serializers.SerializerMethodField()
    url = serializers.SerializerMethodField()
    source = serializers.CharField(source="source_type", read_only=True)
    externalId = serializers.CharField(source="external_id", read_only=True)
    liked = serializers.SerializerMethodField()
    genreNames = serializers.SerializerMethodField()
    featureStatus = serializers.SerializerMethodField()

    class Meta:
        model = Song
        fields = (
            "id",
            "title",
            "name",
            "duration",
            "dt",
            "ar",
            "al",
            "url",
            "cover_image",
            "lyric",
            "language",
            "source",
            "externalId",
            "play_count",
            "is_active",
            "liked",
            "genreNames",
            "featureStatus",
            "created_at",
            "updated_at",
        )

    def get_dt(self, obj):
        return obj.duration * 1000

    def get_ar(self, obj):
        return [{"id": str(artist.id), "name": artist.name} for artist in obj.artists.all()]

    def get_al(self, obj):
        if obj.album:
            return {
                "id": str(obj.album.id),
                "name": obj.album.title,
                "picUrl": obj.cover_image or obj.album.cover_image or "",
            }
        return {
            "id": 0,
            "name": "未知专辑",
            "picUrl": obj.cover_image or "",
        }

    def get_url(self, obj):
        request = self.context.get("request")
        if obj.file_url:
            url = obj.file_url.url
            return request.build_absolute_uri(url) if request else url
        if obj.source_type == Song.SOURCE_NETEASE:
            return f"/sys-api/music/songs/{obj.id}/url/"
        return ""

    def get_liked(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return UserLikeSong.objects.filter(user=request.user, song=obj).exists()

    def get_genreNames(self, obj):
        return [genre.name for genre in obj.genres.all()]

    def get_featureStatus(self, obj):
        feature = getattr(obj, "feature", None)
        return feature.feature_status if feature else SongFeature.STATUS_PENDING


class SongCreateUpdateSerializer(serializers.ModelSerializer):
    artist_names = serializers.CharField(write_only=True, required=False, allow_blank=True)
    album_title = serializers.CharField(write_only=True, required=False, allow_blank=True)
    genre_names = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = Song
        fields = (
            "id",
            "title",
            "duration",
            "file_url",
            "cover_image",
            "lyric",
            "language",
            "is_active",
            "artist_names",
            "album_title",
            "genre_names",
        )

    def _split_names(self, value):
        return [item.strip() for item in (value or "").replace("，", ",").split(",") if item.strip()]

    @transaction.atomic
    def create(self, validated_data):
        artist_names = self._split_names(validated_data.pop("artist_names", ""))
        album_title = validated_data.pop("album_title", "")
        genre_names = self._split_names(validated_data.pop("genre_names", ""))

        primary_artist = None
        if artist_names:
            primary_artist, _ = Artist.objects.get_or_create(name=artist_names[0])

        if album_title:
            if primary_artist is None:
                primary_artist, _ = Artist.objects.get_or_create(name="未知歌手")
            album, _ = Album.objects.get_or_create(title=album_title, artist=primary_artist)
            validated_data["album"] = album

        song = Song.objects.create(**validated_data)
        if artist_names:
            artists = [Artist.objects.get_or_create(name=name)[0] for name in artist_names]
            song.artists.set(artists)
        if genre_names:
            genres = [Genre.objects.get_or_create(name=name)[0] for name in genre_names]
            song.genres.set(genres)
        SongFeature.objects.get_or_create(song=song)
        return song

    @transaction.atomic
    def update(self, instance, validated_data):
        artist_names = validated_data.pop("artist_names", None)
        album_title = validated_data.pop("album_title", None)
        genre_names = validated_data.pop("genre_names", None)

        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()

        if artist_names is not None:
            artists = [Artist.objects.get_or_create(name=name)[0] for name in self._split_names(artist_names)]
            instance.artists.set(artists)
        if genre_names is not None:
            genres = [Genre.objects.get_or_create(name=name)[0] for name in self._split_names(genre_names)]
            instance.genres.set(genres)
        if album_title:
            primary_artist = instance.artists.first() or Artist.objects.get_or_create(name="未知歌手")[0]
            album, _ = Album.objects.get_or_create(title=album_title, artist=primary_artist)
            instance.album = album
            instance.save(update_fields=["album"])
        SongFeature.objects.get_or_create(song=instance)
        return instance

class PlaylistSerializer(serializers.ModelSerializer):
    coverImgUrl = serializers.SerializerMethodField()
    subscribed = serializers.SerializerMethodField()
    trackCount = serializers.SerializerMethodField()
    playCount = serializers.SerializerMethodField()
    creator = serializers.SerializerMethodField()
    createTime = serializers.SerializerMethodField()
    trackIds = serializers.SerializerMethodField()
    picUrl = serializers.SerializerMethodField()
    source = serializers.CharField(source="source_type", read_only=True)
    externalId = serializers.CharField(source="external_id", read_only=True)
    favorited = serializers.SerializerMethodField()

    class Meta:
        model = Playlist
        fields = (
            'id',
            'name',
            'description',
            'coverImgUrl',
            'picUrl',
            'subscribed',
            'trackCount',
            'playCount',
            'creator',
            'createTime',
            'trackIds',
            'source',
            'externalId',
            'favorited',
            'created_at',
        )

    def get_subscribed(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated and request.user == obj.user:
            return False
        return self.get_favorited(obj)

    def get_favorited(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        return UserFavoritePlaylist.objects.filter(user=request.user, playlist=obj).exists()

    def get_cover(self, obj):
        if obj.cover_image:
            return obj.cover_image
        if obj.source_type == Playlist.SOURCE_SYSTEM:
            first_relation = obj.playlist_songs.select_related("song", "song__album").order_by("sort_order").first()
            if first_relation:
                song = first_relation.song
                return song.cover_image or (song.album.cover_image if song.album else "") or ""
        return ""

    def get_coverImgUrl(self, obj):
        return self.get_cover(obj)

    def get_picUrl(self, obj):
        return self.get_cover(obj)

    def get_trackCount(self, obj):
        return obj.track_count or obj.songs.count()

    def get_playCount(self, obj):
        return obj.play_count or sum(obj.songs.values_list("play_count", flat=True))

    def get_creator(self, obj):
        return {
            "userId": str(obj.user.id),
            "nickname": obj.creator_name or obj.user.nickname or obj.user.username,
            "backgroundUrl": obj.user.avatar or "",
            "avatarUrl": obj.user.avatar or "",
        }

    def get_createTime(self, obj):
        return int(obj.created_at.timestamp() * 1000)

    def get_trackIds(self, obj):
        return [{"id": str(song_id)} for song_id in obj.songs.values_list("id", flat=True)]


class PlaylistDetailSerializer(PlaylistSerializer):
    tracks = serializers.SerializerMethodField()

    class Meta(PlaylistSerializer.Meta):
        fields = PlaylistSerializer.Meta.fields + ("tracks",)

    def get_tracks(self, obj):
        songs = Song.objects.filter(playlist_songs__playlist=obj).prefetch_related("artists", "genres").select_related("album")
        return SongSerializer(songs, many=True, context=self.context).data


class PlaylistSongCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlaylistSong
        fields = ("playlist", "song", "sort_order")


class UserBehaviorSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserBehavior
        fields = ("id", "song", "behavior_type", "progress_ms", "duration_ms", "score", "created_at")
        read_only_fields = ("id", "score", "created_at")

    def validate_behavior_type(self, value):
        valid = {choice[0] for choice in UserBehavior.BEHAVIOR_CHOICES}
        if value not in valid:
            raise serializers.ValidationError("未知行为类型")
        return value

    def create(self, validated_data):
        behavior_type = validated_data.get("behavior_type")
        score_map = {
            UserBehavior.BEHAVIOR_PLAY: 1,
            UserBehavior.BEHAVIOR_COMPLETE: 3,
            UserBehavior.BEHAVIOR_SKIP: -1,
            UserBehavior.BEHAVIOR_LIKE: 5,
            UserBehavior.BEHAVIOR_UNLIKE: -3,
            UserBehavior.BEHAVIOR_MV_VIEW: 2,
        }
        validated_data["score"] = score_map.get(behavior_type, 0)
        return super().create(validated_data)


class UserPreferenceSerializer(serializers.ModelSerializer):
    genreName = serializers.CharField(source="genre.name", read_only=True)

    class Meta:
        model = UserPreference
        fields = ("id", "genre", "genreName", "weight", "created_at")


class AdminUserSerializer(serializers.ModelSerializer):
    userId = serializers.UUIDField(source="id", read_only=True)
    avatarUrl = serializers.CharField(source="avatar", required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = User
        fields = (
            "id",
            "userId",
            "username",
            "nickname",
            "email",
            "avatarUrl",
            "is_active",
            "is_staff",
            "date_joined",
            "last_login",
        )
        read_only_fields = ("id", "userId", "username", "date_joined", "last_login")


class NeteaseSessionSerializer(serializers.Serializer):
    isActive = serializers.BooleanField()
    nickname = serializers.CharField(allow_blank=True)
    userId = serializers.CharField(allow_blank=True)
    avatarUrl = serializers.CharField(allow_blank=True)
    lastLoginAt = serializers.DateTimeField(allow_null=True)


class FavoritePlaylistSerializer(serializers.Serializer):
    source = serializers.ChoiceField(choices=[Playlist.SOURCE_SYSTEM, Playlist.SOURCE_NETEASE])
    id = serializers.CharField()
    name = serializers.CharField(required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    coverImgUrl = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    playCount = serializers.IntegerField(required=False, default=0)
    trackCount = serializers.IntegerField(required=False, default=0)
    creatorName = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class UserPlaylistBehaviorSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPlaylistBehavior
        fields = ("id", "playlist", "behavior_type", "score", "created_at")
        read_only_fields = ("id", "score", "created_at")

    def create(self, validated_data):
        score_map = {
            UserPlaylistBehavior.BEHAVIOR_VIEW: 1,
            UserPlaylistBehavior.BEHAVIOR_PLAY: 2,
            UserPlaylistBehavior.BEHAVIOR_FAVORITE: 5,
            UserPlaylistBehavior.BEHAVIOR_UNFAVORITE: -3,
        }
        validated_data["score"] = score_map.get(validated_data.get("behavior_type"), 0)
        return super().create(validated_data)
