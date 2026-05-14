import json
from math import log2
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import timezone
from django.db.models import F, Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser, JSONParser
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Artist,
    Album,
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
from .serializers import (
    AdminUserSerializer,
    ArtistSerializer,
    FavoritePlaylistSerializer,
    GenreSerializer,
    PlaylistDetailSerializer,
    PlaylistSerializer,
    SongCreateUpdateSerializer,
    SongSerializer,
    UserBehaviorSerializer,
    UserPlaylistBehaviorSerializer,
    UserPreferenceSerializer,
)
from .recommendation import (
    recommendation_diagnostics_for_user,
    recommend_playlists_for_user,
    recommend_songs_for_user,
    similar_songs_for_song,
)
from .content_features import extract_song_content_feature

User = get_user_model()


def song_queryset():
    return Song.objects.filter(is_active=True).select_related("album").prefetch_related("artists", "genres")


def active_netease_session():
    return NeteaseSession.objects.filter(is_active=True).exclude(cookie__isnull=True).exclude(cookie="").first()


def sanitize_netease_cookie(cookie):
    if not cookie:
        return ""
    skip_keys = {"expires", "max-age", "path", "domain", "secure", "httponly", "samesite"}
    cookie_items = []
    seen = set()
    for part in cookie.replace("\n", ";").split(";"):
        item = part.strip()
        if not item or "=" not in item:
            continue
        key, value = item.split("=", 1)
        key = key.strip()
        if not key or key.lower() in skip_keys or key in seen:
            continue
        seen.add(key)
        cookie_items.append(f"{key}={value.strip()}")
    return "; ".join(cookie_items)


def netease_get(path, params=None, use_cookie=True, cookie=None):
    query = f"?{urlencode(params or {})}" if params else ""
    url = f"{settings.NETEASE_API_BASE.rstrip('/')}/{path.lstrip('/')}{query}"
    session = active_netease_session() if use_cookie and cookie is None else None
    cookie_value = sanitize_netease_cookie(cookie if cookie is not None else (session.cookie if session else ""))
    headers = {"User-Agent": "Mozilla/5.0"}
    if cookie_value:
        headers["Cookie"] = cookie_value
    with urlopen(Request(url, headers=headers), timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


NETEASE_QUALITY_LEVELS = ("jymaster", "lossless", "exhigh", "higher", "standard")


def netease_quality_candidates(level):
    candidates = []
    for item in (level, *NETEASE_QUALITY_LEVELS):
        if item and item not in candidates:
            candidates.append(item)
    return candidates


def resolve_netease_song_url(external_id, level="exhigh"):
    last_item = {}
    last_data = {}
    for candidate in netease_quality_candidates(level):
        data = netease_get("song/url/v1", {"id": external_id, "level": candidate})
        item = (data.get("data") or [{}])[0] or {}
        last_item = item
        last_data = data
        if item.get("url"):
            return item, data, candidate
    return last_item, last_data, level


def get_or_mirror_netease_song(external_id):
    song = Song.objects.filter(
        source_type=Song.SOURCE_NETEASE,
        external_id=str(external_id),
        is_active=True,
    ).first()
    if song:
        return song

    detail = netease_get("song/detail", {"ids": external_id})
    raw_song = (detail.get("songs") or [{}])[0]
    if not raw_song.get("id"):
        return None
    return mirror_netease_song(raw_song)


def netease_song_url_response(song, external_id, request):
    level = request.query_params.get("level", "exhigh")
    item, data, matched_level = resolve_netease_song_url(external_id, level)
    url = item.get("url") or ""
    return Response({
        "code": 200,
        "data": [{
            "id": str(song.id) if song else str(external_id),
            "externalId": str(external_id),
            "url": url,
            "level": item.get("level") or matched_level,
            "fee": item.get("fee"),
            "payed": item.get("payed"),
            "br": item.get("br"),
            "type": item.get("type"),
            "size": item.get("size"),
            "freeTrialInfo": item.get("freeTrialInfo"),
            "message": "" if url else data.get("message") or item.get("message") or "当前网易云数据源未返回可播放地址",
            "source": "netease",
        }],
    })


def source_user():
    user, _ = User.objects.get_or_create(
        username="netease_source",
        defaults={
            "nickname": "网易云数据源",
            "is_active": False,
        },
    )
    return user


def mirror_netease_playlist(data):
    playlist, _ = Playlist.objects.update_or_create(
        source_type=Playlist.SOURCE_NETEASE,
        external_id=str(data.get("id")),
        defaults={
            "user": source_user(),
            "name": data.get("name") or "未命名歌单",
            "description": data.get("description") or data.get("copywriter") or "",
            "cover_image": data.get("picUrl") or data.get("coverImgUrl") or "",
            "play_count": data.get("playCount") or 0,
            "track_count": data.get("trackCount") or data.get("track_count") or 0,
            "creator_name": (data.get("creator") or {}).get("nickname") or data.get("creatorName") or "",
            "external_url": f"https://music.163.com/#/playlist?id={data.get('id')}",
        },
    )
    return playlist


def mirror_netease_artist(data):
    artist, _ = Artist.objects.update_or_create(
        source_type=Artist.SOURCE_NETEASE,
        external_id=str(data.get("id")),
        defaults={
            "name": data.get("name") or "未知歌手",
            "avatar": data.get("picUrl") or data.get("img1v1Url") or "",
        },
    )
    return artist


def mirror_netease_album(data, primary_artist=None):
    if not data:
        return None
    artist = primary_artist
    if artist is None:
        artists = data.get("artists") or []
        artist = mirror_netease_artist(artists[0]) if artists else Artist.objects.get_or_create(name="未知歌手")[0]
    album, _ = Album.objects.update_or_create(
        source_type=Album.SOURCE_NETEASE,
        external_id=str(data.get("id")),
        defaults={
            "title": data.get("name") or "未知专辑",
            "artist": artist,
            "cover_image": data.get("picUrl") or "",
        },
    )
    return album


def mirror_netease_song(data):
    song_id = data.get("id")
    artists_data = data.get("ar") or data.get("artists") or []
    artists = [mirror_netease_artist(item) for item in artists_data] or [Artist.objects.get_or_create(name="未知歌手")[0]]
    album = mirror_netease_album(data.get("al") or data.get("album") or {}, artists[0])
    duration_ms = data.get("dt") or data.get("duration") or 0
    song, _ = Song.objects.update_or_create(
        source_type=Song.SOURCE_NETEASE,
        external_id=str(song_id),
        defaults={
            "title": data.get("name") or "未命名歌曲",
            "album": album,
            "duration": int(duration_ms / 1000) if duration_ms else 0,
            "cover_image": (data.get("al") or data.get("album") or {}).get("picUrl") or "",
            "external_url": f"https://music.163.com/#/song?id={song_id}",
            "is_active": True,
        },
    )
    song.artists.set(artists)
    return song


def mv_payload_from_song(song, mv_id=None):
    if not song.external_id and not mv_id:
        return None

    try:
        resolved_mv_id = mv_id
        if not resolved_mv_id:
            song_data = netease_get("song/detail", {"ids": song.external_id})
            raw_song = (song_data.get("songs") or [{}])[0]
            resolved_mv_id = raw_song.get("mv")
        if not resolved_mv_id:
            return None

        detail = netease_get("mv/detail", {"mvid": resolved_mv_id})
        mv = detail.get("data") or {}
        if not mv:
            return None
        return {
            "id": str(resolved_mv_id),
            "songId": str(song.id),
            "songName": song.title,
            "name": mv.get("name") or song.title,
            "cover": mv.get("cover") or song.cover_image or "",
            "playCount": mv.get("playCount") or 0,
            "publishTime": mv.get("publishTime") or "",
            "artists": mv.get("artists") or [{"id": str(artist.id), "name": artist.name, "img1v1Url": artist.avatar or ""} for artist in song.artists.all()],
            "source": "system",
        }
    except Exception:
        return None


def mv_payload_from_api_item(item):
    mv_id = item.get("id") or item.get("vid")
    if not mv_id:
        return None
    artists = item.get("artists") or item.get("ar") or []
    if not artists and item.get("artistName"):
        artists = [{"id": item.get("artistId") or 0, "name": item.get("artistName"), "img1v1Url": ""}]
    local_song = Song.objects.filter(
        source_type=Song.SOURCE_NETEASE,
        title__iexact=item.get("name") or "",
    ).first()
    return {
        "id": str(mv_id),
        "songId": str(local_song.id) if local_song else "",
        "songName": local_song.title if local_song else (item.get("name") or ""),
        "name": item.get("name") or "未命名MV",
        "cover": item.get("cover") or item.get("coverUrl") or item.get("imgurl") or "",
        "playCount": item.get("playCount") or item.get("playTime") or 0,
        "publishTime": item.get("publishTime") or item.get("duration") or "",
        "artists": artists,
        "source": "netease",
    }


def mv_payloads_from_api_search(keyword, limit, offset=0):
    try:
        data = netease_get("cloudsearch", {
            "keywords": keyword or "华语",
            "type": 1004,
            "limit": limit,
            "offset": offset,
        })
        raw_mvs = (data.get("result") or {}).get("mvs") or []
        return [payload for payload in (mv_payload_from_api_item(item) for item in raw_mvs) if payload]
    except Exception:
        return []


MV_CATEGORY_NAMES = ["华语", "流行", "摇滚", "民谣", "电子", "轻音乐", "说唱", "影视原声", "ACG"]


def categorized_mv_candidate_songs(cat, limit):
    queryset = song_queryset().filter(source_type=Song.SOURCE_NETEASE)
    if cat and cat != "全部":
        local = list(
            queryset.filter(
                Q(genres__name__icontains=cat)
                | Q(language__icontains=cat)
                | Q(playlists__name__icontains=cat)
                | Q(playlists__description__icontains=cat)
            )
            .distinct()
            .order_by("-play_count", "-updated_at")[:limit]
        )
        if len(local) >= limit:
            return local

        try:
            playlist_data = netease_get("top/playlist", {"cat": cat, "limit": 4, "offset": 0})
            for playlist_item in playlist_data.get("playlists", []):
                playlist = mirror_netease_playlist(playlist_item)
                track_data = netease_get("playlist/track/all", {"id": playlist.external_id, "limit": 30, "offset": 0})
                for order, item in enumerate(track_data.get("songs", [])):
                    song = mirror_netease_song(item)
                    PlaylistSong.objects.get_or_create(playlist=playlist, song=song, defaults={"sort_order": order})
                    local.append(song)
                    if len(local) >= limit:
                        return local
        except Exception:
            pass
        return local
    return list(queryset.order_by("-play_count", "-updated_at")[:limit])


class UserPlaylistsView(generics.ListCreateAPIView):
    serializer_class = PlaylistSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        user_id = self.request.query_params.get('uid')

        target_user = user
        if user_id:
            try:
                target_user = User.objects.get(id=user_id)
            except (User.DoesNotExist, ValueError):
                return Playlist.objects.none()

        if not Playlist.objects.filter(user=target_user, name="我喜欢的音乐").exists() and \
           not Playlist.objects.filter(user=target_user, name="喜欢的音乐").exists():
            Playlist.objects.create(
                user=target_user,
                name="我喜欢的音乐",
                description=f"{target_user.nickname or target_user.username}喜欢的音乐"
            )

        return Playlist.objects.filter(user=target_user).order_by("-created_at")

    def list(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_queryset(), many=True)
        return Response({
            "code": 200,
            "playlist": serializer.data
        })

    def create(self, request, *args, **kwargs):
        name = (request.data.get("name") or "").strip()
        if not name:
            return Response({"code": 400, "message": "歌单名不能为空"}, status=status.HTTP_400_BAD_REQUEST)
        playlist = Playlist.objects.create(
            user=request.user,
            name=name,
            description=request.data.get("description") or "",
            cover_image=request.data.get("coverImgUrl") or request.data.get("picUrl") or request.data.get("cover_image") or "",
        )
        serializer = self.get_serializer(playlist)
        return Response({"code": 200, "playlist": serializer.data}, status=status.HTTP_201_CREATED)


class PlaylistDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = PlaylistDetailSerializer
    permission_classes = [AllowAny]
    queryset = Playlist.objects.select_related("user").prefetch_related("songs", "songs__artists", "songs__genres")

    def retrieve(self, request, *args, **kwargs):
        playlist = self.get_object()
        serializer = self.get_serializer(playlist)
        return Response({"code": 200, "playlist": serializer.data})

    def update(self, request, *args, **kwargs):
        playlist = self.get_object()
        if not request.user.is_authenticated or playlist.user_id != request.user.id:
            return Response({"code": 403, "message": "只能编辑自己的歌单"}, status=status.HTTP_403_FORBIDDEN)
        if playlist.source_type != Playlist.SOURCE_SYSTEM:
            return Response({"code": 400, "message": "网易云数据源歌单不可编辑"}, status=status.HTTP_400_BAD_REQUEST)

        name = request.data.get("name")
        if name is not None:
            name = name.strip()
            if not name:
                return Response({"code": 400, "message": "歌单名不能为空"}, status=status.HTTP_400_BAD_REQUEST)
            playlist.name = name
        if "description" in request.data:
            playlist.description = request.data.get("description") or ""
        cover = request.data.get("coverImgUrl", request.data.get("cover_image", None))
        if cover is not None:
            playlist.cover_image = cover or ""
        playlist.save()
        serializer = self.get_serializer(playlist)
        return Response({"code": 200, "playlist": serializer.data})


class PlaylistCoverUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        file = request.FILES.get("file")
        if not file:
            return Response({"code": 400, "message": "未选择图片"}, status=status.HTTP_400_BAD_REQUEST)
        file_name = default_storage.save(f"playlist_covers/{request.user.id}_{timezone.now().timestamp()}_{file.name}", file)
        file_url = request.build_absolute_uri(default_storage.url(file_name))
        return Response({"code": 200, "url": file_url})


class FavoritePlaylistListView(generics.ListAPIView):
    serializer_class = PlaylistSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Playlist.objects.filter(favorited_by__user=self.request.user).select_related("user").order_by("-favorited_by__created_at")

    def list(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_queryset(), many=True)
        return Response({"code": 200, "playlist": serializer.data})


class ToggleFavoritePlaylistView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = FavoritePlaylistSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["source"] == Playlist.SOURCE_NETEASE:
            playlist = mirror_netease_playlist({
                "id": data["id"],
                "name": data.get("name"),
                "description": data.get("description"),
                "coverImgUrl": data.get("coverImgUrl"),
                "playCount": data.get("playCount"),
                "trackCount": data.get("trackCount"),
                "creatorName": data.get("creatorName"),
            })
        else:
            playlist = get_object_or_404(Playlist, pk=data["id"])

        favorite, created = UserFavoritePlaylist.objects.get_or_create(user=request.user, playlist=playlist)
        if created:
            UserPlaylistBehavior.objects.create(
                user=request.user,
                playlist=playlist,
                behavior_type=UserPlaylistBehavior.BEHAVIOR_FAVORITE,
                score=5,
            )
            return Response({"code": 200, "favorited": True, "playlist": PlaylistSerializer(playlist, context={"request": request}).data})

        favorite.delete()
        UserPlaylistBehavior.objects.create(
            user=request.user,
            playlist=playlist,
            behavior_type=UserPlaylistBehavior.BEHAVIOR_UNFAVORITE,
            score=-3,
        )
        return Response({"code": 200, "favorited": False, "playlist": PlaylistSerializer(playlist, context={"request": request}).data})


class UserPlaylistBehaviorCreateView(generics.CreateAPIView):
    serializer_class = UserPlaylistBehaviorSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        response.data = {"code": 200, "behavior": response.data}
        return response


class PlaylistAddSongView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        playlist = get_object_or_404(Playlist, pk=pk, user=request.user)
        song = get_object_or_404(Song, pk=request.data.get("song"))
        sort_order = PlaylistSong.objects.filter(playlist=playlist).count()
        PlaylistSong.objects.get_or_create(playlist=playlist, song=song, defaults={"sort_order": sort_order})
        return Response({"code": 200, "message": "已添加到歌单"})

    def delete(self, request, pk):
        playlist = get_object_or_404(Playlist, pk=pk, user=request.user)
        song = get_object_or_404(Song, pk=request.data.get("song"))
        PlaylistSong.objects.filter(playlist=playlist, song=song).delete()
        return Response({"code": 200, "message": "已从歌单移除"})


class SongListView(generics.ListAPIView):
    serializer_class = SongSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = song_queryset()
        keyword = self.request.query_params.get("keywords") or self.request.query_params.get("q")
        if keyword:
            queryset = queryset.filter(
                Q(title__icontains=keyword)
                | Q(artists__name__icontains=keyword)
                | Q(album__title__icontains=keyword)
                | Q(genres__name__icontains=keyword)
            ).distinct()
        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        limit = int(request.query_params.get("limit", 30))
        offset = int(request.query_params.get("offset", 0))
        total = queryset.count()
        songs = queryset[offset:offset + limit]
        serializer = self.get_serializer(songs, many=True)
        return Response({
            "code": 200,
            "result": {
                "songCount": total,
                "songs": serializer.data,
            },
            "songs": serializer.data,
        })


class HotSongsView(generics.ListAPIView):
    serializer_class = SongSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return song_queryset().order_by("-play_count", "-created_at")[:10]

    def list(self, request, *args, **kwargs):
        return Response({"code": 200, "songs": self.get_serializer(self.get_queryset(), many=True).data})


class SongUrlView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        song = get_object_or_404(Song, pk=pk, is_active=True)
        if song.source_type == Song.SOURCE_NETEASE and song.external_id:
            return netease_song_url_response(song, song.external_id, request)
        serializer = SongSerializer(song, context={"request": request})
        return Response({
            "code": 200,
            "data": [{
                "id": str(song.id),
                "url": serializer.data.get("url", ""),
            }]
        })


class SongLyricView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        song = get_object_or_404(Song, pk=pk, is_active=True)
        if song.source_type == Song.SOURCE_NETEASE and song.external_id:
            data = netease_get("lyric", {"id": song.external_id})
            lyric = (data.get("lrc") or {}).get("lyric") or "[00:00.000] 暂无歌词"
            if lyric and lyric != song.lyric:
                song.lyric = lyric
                song.save(update_fields=["lyric", "updated_at"])
            return Response({"code": 200, "lrc": {"lyric": lyric}})
        return Response({"code": 200, "lrc": {"lyric": song.lyric or "[00:00.000] 暂无歌词"}})


class ExternalNeteaseSongUrlView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, external_id):
        song = get_or_mirror_netease_song(external_id)
        return netease_song_url_response(song, external_id, request)


class ExternalNeteaseSongLyricView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, external_id):
        data = netease_get("lyric", {"id": external_id})
        lyric = (data.get("lrc") or {}).get("lyric") or "[00:00.000] 暂无歌词"
        song = Song.objects.filter(
            source_type=Song.SOURCE_NETEASE,
            external_id=str(external_id),
            is_active=True,
        ).first()
        if song and lyric and lyric != song.lyric:
            song.lyric = lyric
            song.save(update_fields=["lyric", "updated_at"])
        return Response({"code": 200, "lrc": {"lyric": lyric}})


class ToggleLikeSongView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        song = get_object_or_404(Song, pk=pk, is_active=True)
        relation, created = UserLikeSong.objects.get_or_create(user=request.user, song=song)
        if created:
            favorite_playlist, _ = Playlist.objects.get_or_create(
                user=request.user,
                name="我喜欢的音乐",
                defaults={"description": f"{request.user.nickname or request.user.username}喜欢的音乐"},
            )
            PlaylistSong.objects.get_or_create(
                playlist=favorite_playlist,
                song=song,
                defaults={"sort_order": PlaylistSong.objects.filter(playlist=favorite_playlist).count()},
            )
            UserBehavior.objects.create(user=request.user, song=song, behavior_type=UserBehavior.BEHAVIOR_LIKE, score=5)
            return Response({"code": 200, "liked": True})
        relation.delete()
        favorite_playlists = Playlist.objects.filter(
            user=request.user,
            name__in=["我喜欢的音乐", "喜欢的音乐"],
        )
        PlaylistSong.objects.filter(playlist__in=favorite_playlists, song=song).delete()
        UserBehavior.objects.create(user=request.user, song=song, behavior_type=UserBehavior.BEHAVIOR_UNLIKE, score=-3)
        return Response({"code": 200, "liked": False})


class UserBehaviorCreateView(generics.CreateAPIView):
    serializer_class = UserBehaviorSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        behavior = serializer.save(user=self.request.user)
        if behavior.behavior_type == UserBehavior.BEHAVIOR_PLAY:
            Song.objects.filter(pk=behavior.song_id).update(play_count=F("play_count") + 1)
            extract_song_content_feature(behavior.song, delete_source_after_extract=True)

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        response.data = {"code": 200, "behavior": response.data}
        return response


class UserPreferencesView(generics.ListCreateAPIView):
    serializer_class = UserPreferenceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return UserPreference.objects.filter(user=self.request.user).select_related("genre")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def post(self, request, *args, **kwargs):
        genre_ids = request.data.get("genres")
        if isinstance(genre_ids, list):
            UserPreference.objects.filter(user=request.user).delete()
            for genre_id in genre_ids:
                UserPreference.objects.get_or_create(user=request.user, genre_id=genre_id)
            serializer = self.get_serializer(self.get_queryset(), many=True)
            return Response({"code": 200, "preferences": serializer.data})
        return super().post(request, *args, **kwargs)


class GenreListView(generics.ListAPIView):
    serializer_class = GenreSerializer
    permission_classes = [AllowAny]
    queryset = Genre.objects.all()

    def list(self, request, *args, **kwargs):
        return Response({"code": 200, "genres": self.get_serializer(self.get_queryset(), many=True).data})


class ArtistListView(generics.ListAPIView):
    serializer_class = ArtistSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Artist.objects.all().order_by("name")
        keyword = self.request.query_params.get("keywords")
        if keyword:
            queryset = queryset.filter(name__icontains=keyword)
        return queryset

    def list(self, request, *args, **kwargs):
        return Response({"code": 200, "artists": self.get_serializer(self.get_queryset(), many=True).data})


class ExternalSongSourceView(APIView):
    """发现页歌曲数据源：从网易云拉取新歌/推荐歌并镜像成系统歌曲。"""
    permission_classes = [AllowAny]

    def get(self, request):
        limit = int(request.query_params.get("limit", 30))
        try:
            data = netease_get("personalized/newsong", {"limit": limit})
            raw_songs = [item.get("song") or item for item in data.get("result", [])]
            songs = [mirror_netease_song(item) for item in raw_songs if item.get("id")]
            serializer = SongSerializer(songs, many=True, context={"request": request})
            return Response({"code": 200, "songs": serializer.data})
        except Exception as exc:
            fallback = song_queryset().filter(source_type=Song.SOURCE_NETEASE).order_by("-updated_at")[:limit]
            serializer = SongSerializer(fallback, many=True, context={"request": request})
            return Response({"code": 200, "songs": serializer.data, "warning": str(exc)})


class ExternalHotSongsView(APIView):
    """发现页热歌榜：从网易云榜单拉取歌曲并镜像成系统歌曲。"""
    permission_classes = [AllowAny]

    def get(self, request):
        limit = int(request.query_params.get("limit", 50))
        playlist_id = request.query_params.get("playlistId", "3778678")
        try:
            data = netease_get("playlist/track/all", {"id": playlist_id, "limit": limit, "offset": 0})
            songs = [mirror_netease_song(item) for item in data.get("songs", []) if item.get("id")]
            serializer = SongSerializer(songs, many=True, context={"request": request})
            return Response({"code": 200, "songs": serializer.data})
        except Exception as exc:
            fallback = song_queryset().filter(source_type=Song.SOURCE_NETEASE).order_by("-play_count", "-updated_at")[:limit]
            serializer = SongSerializer(fallback, many=True, context={"request": request})
            return Response({"code": 200, "songs": serializer.data, "warning": str(exc)})


class ExternalToplistSourceView(APIView):
    """网易云榜单列表：以歌单卡片形式展示，点击后按歌单详情镜像歌曲。"""
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            data = netease_get("toplist/detail")
            raw_toplists = data.get("list", [])
            playlists = [mirror_netease_playlist(item) for item in raw_toplists if item.get("id")]
            serializer = PlaylistSerializer(playlists, many=True, context={"request": request})
            return Response({"code": 200, "toplists": serializer.data})
        except Exception as exc:
            fallback = Playlist.objects.filter(source_type=Playlist.SOURCE_NETEASE).order_by("-play_count", "-updated_at")[:30]
            serializer = PlaylistSerializer(fallback, many=True, context={"request": request})
            return Response({"code": 200, "toplists": serializer.data, "warning": str(exc)})


class ExternalArtistSourceView(APIView):
    """发现页歌手数据源：从网易云歌手列表拉取并镜像成本地歌手。"""
    permission_classes = [AllowAny]

    def get(self, request):
        limit = int(request.query_params.get("limit", 30))
        offset = int(request.query_params.get("offset", 0))
        area = request.query_params.get("area", "-1")
        singer_type = request.query_params.get("type", "-1")
        initial = request.query_params.get("initial", "-1")
        keywords = (request.query_params.get("keywords") or "").strip()
        try:
            if keywords:
                data = netease_get("cloudsearch", {
                    "keywords": keywords,
                    "type": 100,
                    "limit": limit,
                    "offset": offset,
                })
                result = data.get("result") or {}
                raw_artists = result.get("artists") or []
                has_more = result.get("artistCount", 0) > offset + len(raw_artists)
            else:
                data = netease_get("artist/list", {
                    "area": area,
                    "type": singer_type,
                    "initial": initial,
                    "limit": limit,
                    "offset": offset,
                })
                raw_artists = data.get("artists", [])
                has_more = data.get("more", False)
            artists = [mirror_netease_artist(item) for item in raw_artists if item.get("id")]
            serializer = ArtistSerializer(artists, many=True)
            return Response({"code": 200, "artists": serializer.data, "more": has_more})
        except Exception as exc:
            fallback = Artist.objects.filter(source_type=Artist.SOURCE_NETEASE)
            if keywords:
                fallback = fallback.filter(name__icontains=keywords)
            fallback = fallback.order_by("-updated_at")[:limit]
            serializer = ArtistSerializer(fallback, many=True)
            return Response({"code": 200, "artists": serializer.data, "more": False, "warning": str(exc)})


class ExternalArtistDetailView(APIView):
    """网易云歌手详情镜像：热门歌曲返回系统 Song，方便本地红心和播放行为闭环。"""
    permission_classes = [AllowAny]

    def get(self, request, external_id):
        try:
            detail = netease_get("artist/detail", {"id": external_id})
            artist_data = ((detail.get("data") or {}).get("artist") or {})
            artist = mirror_netease_artist({
                "id": artist_data.get("id") or external_id,
                "name": artist_data.get("name"),
                "picUrl": artist_data.get("cover") or artist_data.get("avatar") or artist_data.get("picUrl"),
            })
            artist.description = artist_data.get("briefDesc") or artist.description
            artist.save(update_fields=["description", "updated_at"])

            hot_data = netease_get("artist/top/song", {"id": external_id})
            songs = [mirror_netease_song(item) for item in hot_data.get("songs", []) if item.get("id")]

            album_data = netease_get("artist/album", {"id": external_id, "limit": 30})
            albums = album_data.get("hotAlbums", [])

            mv_data = netease_get("artist/mv", {
                "id": external_id,
                "offset": request.query_params.get("mvOffset", 0),
                "limit": request.query_params.get("mvLimit", 24),
            })
            mvs = mv_data.get("mvs", [])
            for item in mvs:
                item["cover"] = item.get("imgurl") or item.get("cover")

            artist_payload = {
                "id": str(artist.id),
                "externalId": str(external_id),
                "cover": artist.avatar or "",
                "name": artist.name,
                "musicSize": artist_data.get("musicSize") or len(songs),
                "albumSize": artist_data.get("albumSize") or len(albums),
                "mvSize": artist_data.get("mvSize") or len(mvs),
                "briefDesc": artist.description or "",
            }
            return Response({
                "code": 200,
                "artist": artist_payload,
                "songs": SongSerializer(songs, many=True, context={"request": request}).data,
                "hotAlbums": albums,
                "mvs": mvs,
                "hasMoreMv": mv_data.get("hasMore", False),
            })
        except Exception as exc:
            artist = get_object_or_404(Artist, source_type=Artist.SOURCE_NETEASE, external_id=str(external_id))
            return Response({
                "code": 200,
                "artist": {
                    "id": str(artist.id),
                    "externalId": str(external_id),
                    "cover": artist.avatar or "",
                    "name": artist.name,
                    "musicSize": 0,
                    "albumSize": 0,
                    "mvSize": 0,
                    "briefDesc": artist.description or "",
                },
                "songs": [],
                "hotAlbums": [],
                "mvs": [],
                "hasMoreMv": False,
                "warning": str(exc),
            })


class ExternalPlaylistSourceView(APIView):
    """从网易云 API 拉取歌单数据并镜像元数据，本系统用户收藏/推荐仍写本地库。"""
    permission_classes = [AllowAny]

    def get(self, request):
        limit = int(request.query_params.get("limit", 30))
        cat = request.query_params.get("cat")
        offset = int(request.query_params.get("offset", 0))
        try:
            if cat:
                data = netease_get("top/playlist", {"cat": cat, "limit": limit, "offset": offset})
                raw_playlists = data.get("playlists", [])
                has_more = data.get("more", len(raw_playlists) == limit)
            else:
                data = netease_get("personalized", {"limit": limit})
                raw_playlists = data.get("result", [])
                has_more = False
            playlists = [mirror_netease_playlist(item) for item in raw_playlists]
            serializer = PlaylistSerializer(playlists, many=True, context={"request": request})
            return Response({"code": 200, "playlists": serializer.data, "more": has_more})
        except Exception as exc:
            fallback = Playlist.objects.filter(source_type=Playlist.SOURCE_NETEASE).select_related("user").order_by("-updated_at")[:limit]
            serializer = PlaylistSerializer(fallback, many=True, context={"request": request})
            return Response({"code": 200, "playlists": serializer.data, "more": False, "warning": str(exc)})


class ExternalPlaylistDetailView(APIView):
    """网易云歌单详情镜像：返回系统 Playlist 结构，歌曲也镜像成系统 Song。"""
    permission_classes = [AllowAny]

    def get(self, request, external_id):
        playlist_data = {}
        warning = None
        try:
            detail = netease_get("playlist/detail", {"id": external_id})
            playlist_data = detail.get("playlist") or {}
            playlist = mirror_netease_playlist(playlist_data or {"id": external_id})
            track_data = netease_get("playlist/track/all", {
                "id": external_id,
                "limit": request.query_params.get("limit", 200),
                "offset": 0,
            })
            tracks = []
            for index, item in enumerate(track_data.get("songs", [])):
                song = mirror_netease_song(item)
                tracks.append(song)
                PlaylistSong.objects.get_or_create(
                    playlist=playlist,
                    song=song,
                    defaults={"sort_order": index},
                )
            playlist.track_count = playlist.track_count or len(tracks)
            playlist.save(update_fields=["track_count", "updated_at"])
        except Exception as exc:
            warning = str(exc)
            playlist = get_object_or_404(Playlist, source_type=Playlist.SOURCE_NETEASE, external_id=str(external_id))
        serializer = PlaylistDetailSerializer(playlist, context={"request": request})
        payload = {"code": 200, "playlist": serializer.data}
        if warning:
            payload["warning"] = warning
        return Response(payload)


class DailyRecommendSongsView(generics.ListAPIView):
    """每日推荐歌曲：优先使用本地协同过滤，冷启动时再走热门/网易云兜底。"""
    serializer_class = SongSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        limit = self.request.query_params.get("limit", 30)
        return recommend_songs_for_user(self.request.user, limit=limit)

    def list(self, request, *args, **kwargs):
        recommended_songs = self.get_queryset()
        if recommended_songs:
            songs = self.get_serializer(recommended_songs, many=True).data
            return Response({"code": 200, "data": {"dailySongs": songs}, "songs": songs})

        try:
            data = netease_get("recommend/songs")
            raw_songs = (data.get("data") or {}).get("dailySongs") or []
            if raw_songs:
                mirrored = [mirror_netease_song(item) for item in raw_songs if item.get("id")]
                songs = SongSerializer(mirrored, many=True, context={"request": request}).data
                return Response({"code": 200, "data": {"dailySongs": songs}, "songs": songs})
        except Exception:
            pass
        songs = self.get_serializer(self.get_queryset(), many=True).data
        return Response({"code": 200, "data": {"dailySongs": songs}, "songs": songs})


class DailyRecommendPlaylistsView(APIView):
    """每日推荐歌单：优先使用网易云登录态，失败时根据收藏/热门兜底。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            data = netease_get("recommend/resource")
            raw_playlists = data.get("recommend", [])
            if raw_playlists:
                playlists = [mirror_netease_playlist(item) for item in raw_playlists]
                serializer = PlaylistSerializer(playlists, many=True, context={"request": request})
                return Response({"code": 200, "playlists": serializer.data})
        except Exception:
            pass
        playlists = Playlist.objects.filter(source_type=Playlist.SOURCE_NETEASE).order_by("-play_count", "-updated_at")[:30]
        serializer = PlaylistSerializer(playlists, many=True, context={"request": request})
        return Response({"code": 200, "playlists": serializer.data})


class PersonalizedPlaylistRecommendView(APIView):
    """最近听歌驱动的歌单推荐：基于用户-歌单矩阵做协同过滤。"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        limit = request.query_params.get("limit", 30)
        playlists = recommend_playlists_for_user(request.user, limit=limit)
        serializer = PlaylistSerializer(playlists, many=True, context={"request": request})
        return Response({"code": 200, "playlists": serializer.data})


class RecommendedMvListView(APIView):
    """视频模块：按当前用户的歌曲推荐序列展示歌曲对应 MV。"""
    permission_classes = [AllowAny]

    def get(self, request):
        limit = int(request.query_params.get("limit", 24))
        offset = int(request.query_params.get("offset", 0))
        category = request.query_params.get("cat", "全部")
        scan_limit = min(max(limit * 4, 40), 120)
        target_count = offset + limit

        videos = []
        seen_mv_ids = set()
        if category and category != "全部":
            for payload in mv_payloads_from_api_search(category, target_count + 12, 0):
                if payload["id"] in seen_mv_ids:
                    continue
                seen_mv_ids.add(payload["id"])
                videos.append(payload)

        if category and category != "全部":
            candidate_songs = categorized_mv_candidate_songs(category, scan_limit)
        elif request.user.is_authenticated:
            candidate_songs = recommend_songs_for_user(request.user, limit=scan_limit)
        else:
            candidate_songs = list(song_queryset().filter(source_type=Song.SOURCE_NETEASE).order_by("-play_count", "-updated_at")[:scan_limit])

        if len(videos) < target_count:
            for song in candidate_songs:
                payload = mv_payload_from_song(song)
                if not payload or payload["id"] in seen_mv_ids:
                    continue
                seen_mv_ids.add(payload["id"])
                videos.append(payload)
                if len(videos) >= target_count:
                    break

        if len(videos) < target_count:
            for payload in mv_payloads_from_api_search(category, target_count + 12, 0):
                if payload["id"] in seen_mv_ids:
                    continue
                seen_mv_ids.add(payload["id"])
                videos.append(payload)
                if len(videos) >= target_count:
                    break

        sliced = videos[offset:offset + limit]
        return Response({
            "code": 200,
            "videos": sliced,
            "hasMore": len(videos) > offset + limit or len(sliced) == limit,
            "category": category,
        })


class MvDetailView(APIView):
    """MV详情：进入详情即记录一次观看行为，作为歌曲推荐加分项。"""
    permission_classes = [AllowAny]

    def get(self, request, mvid):
        song = None
        song_id = request.query_params.get("songId")
        if song_id:
            song = Song.objects.filter(pk=song_id, is_active=True).first()

        try:
            detail = netease_get("mv/detail", {"mvid": mvid})
            mv = detail.get("data") or {}
            urls = []
            for resolution in (1080, 720, 480):
                url_data = netease_get("mv/url", {"id": mvid, "r": resolution})
                urls.append({
                    "definition": f"{resolution}P",
                    "url": (url_data.get("data") or {}).get("url") or "",
                })
            related_data = netease_get("simi/mv", {"mvid": mvid})
            related = related_data.get("mvs") or []
        except Exception as exc:
            return Response({"code": 500, "message": f"MV数据获取失败：{exc}"}, status=status.HTTP_502_BAD_GATEWAY)

        if request.user.is_authenticated and song:
            UserBehavior.objects.create(
                user=request.user,
                song=song,
                behavior_type=UserBehavior.BEHAVIOR_MV_VIEW,
                score=2,
            )

        return Response({
            "code": 200,
            "video": mv,
            "sources": urls,
            "related": related,
            "songId": str(song.id) if song else "",
        })


class SimilarSongsView(generics.ListAPIView):
    """相似歌曲：基于歌曲-用户向量做物品协同过滤。"""
    serializer_class = SongSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        song = get_object_or_404(Song, pk=self.kwargs["pk"], is_active=True)
        limit = self.request.query_params.get("limit", 5)
        return similar_songs_for_song(song, limit=limit)

    def list(self, request, *args, **kwargs):
        return Response({"code": 200, "songs": self.get_serializer(self.get_queryset(), many=True).data})


class AdminSongListCreateView(generics.ListCreateAPIView):
    queryset = Song.objects.all().select_related("album").prefetch_related("artists", "genres")
    permission_classes = [IsAdminUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return SongCreateUpdateSerializer
        return SongSerializer

    def list(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_queryset(), many=True)
        return Response({"code": 200, "songs": serializer.data})

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        song = serializer.save()
        data = SongSerializer(song, context={"request": request}).data
        return Response({"code": 200, "song": data}, status=status.HTTP_201_CREATED)


class AdminSongDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Song.objects.all().select_related("album").prefetch_related("artists", "genres")
    permission_classes = [IsAdminUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return SongCreateUpdateSerializer
        return SongSerializer

    def retrieve(self, request, *args, **kwargs):
        return Response({"code": 200, "song": SongSerializer(self.get_object(), context={"request": request}).data})

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        song = serializer.save()
        return Response({"code": 200, "song": SongSerializer(song, context={"request": request}).data})

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return Response({"code": 200, "message": "删除成功"})


def _feature_label(status_value):
    return {
        SongFeature.STATUS_PENDING: "待提取",
        SongFeature.STATUS_READY: "已完成",
        SongFeature.STATUS_FAILED: "提取失败",
        SongFeature.STATUS_SKIPPED: "暂不处理",
    }.get(status_value or SongFeature.STATUS_PENDING, "待提取")


def _song_analysis_payload(song, request=None):
    feature = getattr(song, "feature", None)
    status_value = feature.feature_status if feature else SongFeature.STATUS_PENDING
    analysis = feature.analysis_data if feature and isinstance(feature.analysis_data, dict) else {}
    serializer = SongSerializer(song, context={"request": request})
    return {
        "song": serializer.data,
        "featureStatus": status_value,
        "featureStatusText": _feature_label(status_value),
        "canAnalyze": bool(song.file_url),
        "embeddingDim": len(feature.embedding_vector or []) if feature else 0,
        "analysis": analysis,
        "errorMessage": feature.error_message if feature else "",
        "extractedAt": feature.extracted_at if feature else None,
    }


class AdminMusicAnalysisView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        limit = int(request.query_params.get("limit", 80))
        total_songs = Song.objects.count()
        ready = SongFeature.objects.filter(feature_status=SongFeature.STATUS_READY).count()
        failed = SongFeature.objects.filter(feature_status=SongFeature.STATUS_FAILED).count()
        skipped = SongFeature.objects.filter(feature_status=SongFeature.STATUS_SKIPPED).count()
        analyzable = Song.objects.exclude(file_url="").exclude(file_url__isnull=True).count()
        analyzed_with_metrics = SongFeature.objects.filter(
            feature_status=SongFeature.STATUS_READY,
            analysis_data__isnull=False,
        ).count()
        pending = max(total_songs - ready - failed - skipped, 0)

        songs = (
            Song.objects.all()
            .select_related("album", "feature")
            .prefetch_related("artists", "genres")
            .order_by("-updated_at")[:limit]
        )
        rows = [_song_analysis_payload(song, request) for song in songs]
        return Response({
            "code": 200,
            "summary": {
                "totalSongs": total_songs,
                "analyzableSongs": analyzable,
                "ready": ready,
                "pending": pending,
                "failed": failed,
                "skipped": skipped,
                "analyzedWithMetrics": analyzed_with_metrics,
            },
            "rows": rows,
        })

    def post(self, request):
        limit = int(request.data.get("limit") or request.query_params.get("limit", 10))
        force = str(request.data.get("force", "false")).lower() == "true"
        delete_source = str(request.data.get("deleteSource", "false")).lower() == "true"
        queryset = Song.objects.exclude(file_url="").exclude(file_url__isnull=True).select_related("feature")
        if not force:
            queryset = queryset.filter(Q(feature__isnull=True) | ~Q(feature__feature_status=SongFeature.STATUS_READY))
        songs = list(queryset.order_by("-updated_at")[:limit])
        rows = []
        for song in songs:
            extract_song_content_feature(song, delete_source_after_extract=delete_source, force=force)
            song.refresh_from_db()
            rows.append(_song_analysis_payload(song, request))
        return Response({"code": 200, "processed": len(rows), "rows": rows})


class AdminSongAnalyzeView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        song = get_object_or_404(Song, pk=pk)
        force = str(request.data.get("force", "true")).lower() == "true"
        delete_source = str(request.data.get("deleteSource", "false")).lower() == "true"
        extract_song_content_feature(song, delete_source_after_extract=delete_source, force=force)
        song.refresh_from_db()
        return Response({"code": 200, "row": _song_analysis_payload(song, request)})


class AdminUserListView(generics.ListAPIView):
    queryset = User.objects.all().order_by("-date_joined")
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminUser]

    def list(self, request, *args, **kwargs):
        return Response({"code": 200, "users": self.get_serializer(self.get_queryset(), many=True).data})


class AdminUserDetailView(generics.UpdateAPIView):
    queryset = User.objects.all()
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminUser]

    def patch(self, request, *args, **kwargs):
        user = self.get_object()
        for field in ("is_active", "is_staff", "nickname", "email"):
            if field in request.data:
                setattr(user, field, request.data[field])
        user.save()
        return Response({"code": 200, "user": self.get_serializer(user).data})


def _user_positive_profile(user):
    positive_ids = set(
        UserBehavior.objects.filter(user=user, score__gt=0).values_list("song_id", flat=True)
    )
    positive_ids.update(UserLikeSong.objects.filter(user=user).values_list("song_id", flat=True))
    positive_ids.update(
        PlaylistSong.objects.filter(
            playlist__user=user,
            playlist__source_type=Playlist.SOURCE_SYSTEM,
        ).values_list("song_id", flat=True)
    )
    songs = Song.objects.filter(id__in=positive_ids).prefetch_related("artists", "genres")
    artist_ids = set()
    genre_ids = set()
    for song in songs:
        artist_ids.update(song.artists.values_list("id", flat=True))
        genre_ids.update(song.genres.values_list("id", flat=True))
    return positive_ids, artist_ids, genre_ids


def _recommendation_metrics_for_user(user, k=10):
    recommendations = recommend_songs_for_user(user, limit=k)
    positive_ids, artist_ids, genre_ids = _user_positive_profile(user)
    interaction_count = UserBehavior.objects.filter(user=user).count()
    if not recommendations:
        return {
            "userId": str(user.id),
            "username": user.username,
            "nickname": user.nickname or user.username,
            "interactionCount": interaction_count,
            "precisionAtK": 0,
            "recallAtK": 0,
            "ndcgAtK": 0,
            "coverageAtK": 0,
            "diversityAtK": 0,
            "noveltyAtK": 0,
            "confidence": min(1, interaction_count / 30),
            "recommended": [],
        }

    relevance = []
    rec_artist_ids = set()
    rec_genre_ids = set()
    popularity_scores = []
    max_play_count = max(Song.objects.order_by("-play_count").values_list("play_count", flat=True).first() or 1, 1)
    for song in recommendations:
        song_artist_ids = set(song.artists.values_list("id", flat=True))
        song_genre_ids = set(song.genres.values_list("id", flat=True))
        rec_artist_ids.update(song_artist_ids)
        rec_genre_ids.update(song_genre_ids)
        is_relevant = bool(song_artist_ids & artist_ids or song_genre_ids & genre_ids)
        relevance.append(1 if is_relevant else 0)
        popularity_scores.append(1 - min(song.play_count / max_play_count, 1))

    k_value = len(recommendations)
    precision = sum(relevance) / k_value
    recall = sum(relevance) / max(min(len(positive_ids), k_value), 1)
    dcg = sum(rel / log2(index + 2) for index, rel in enumerate(relevance))
    ideal = sum(1 / log2(index + 2) for index in range(min(sum(relevance), k_value)))
    ndcg = dcg / ideal if ideal else 0
    total_genres = Genre.objects.count()
    if total_genres and rec_genre_ids:
        coverage = min(len(rec_genre_ids) / total_genres, 1)
    else:
        total_artists = max(Artist.objects.count(), 1)
        coverage = min(len(rec_artist_ids) / total_artists, 1)
    diversity = min((len(rec_artist_ids) + len(rec_genre_ids)) / (k_value * 2), 1)
    novelty = sum(popularity_scores) / k_value if popularity_scores else 0
    confidence = min(1, interaction_count / 30)

    return {
        "userId": str(user.id),
        "username": user.username,
        "nickname": user.nickname or user.username,
        "interactionCount": interaction_count,
        "precisionAtK": round(precision, 4),
        "recallAtK": round(min(recall, 1), 4),
        "ndcgAtK": round(ndcg, 4),
        "coverageAtK": round(coverage, 4),
        "diversityAtK": round(diversity, 4),
        "noveltyAtK": round(novelty, 4),
        "confidence": round(confidence, 4),
        "recommended": [
            {
                "id": str(song.id),
                "name": song.title,
                "artists": [artist.name for artist in song.artists.all()],
            }
            for song in recommendations[:5]
        ],
    }


class AdminRecommendationEvaluationView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        limit = int(request.query_params.get("limit", 50))
        users = User.objects.filter(is_active=True).order_by("-date_joined")[:limit]
        rows = []
        for user in users:
            row = _recommendation_metrics_for_user(user)
            diagnostics = recommendation_diagnostics_for_user(user, limit=5)
            row.update({
                "alpha": diagnostics["alpha"],
                "contentWeight": diagnostics["contentWeight"],
                "cfCandidateCount": diagnostics["cfCandidateCount"],
                "svdCandidateCount": diagnostics["svdCandidateCount"],
                "contentCandidateCount": diagnostics["contentCandidateCount"],
                "hybridCandidateCount": diagnostics["hybridCandidateCount"],
                "recommendationTrace": diagnostics["recommended"],
            })
            rows.append(row)
        if rows:
            summary = {
                "precisionAtK": round(sum(row["precisionAtK"] for row in rows) / len(rows), 4),
                "recallAtK": round(sum(row["recallAtK"] for row in rows) / len(rows), 4),
                "ndcgAtK": round(sum(row["ndcgAtK"] for row in rows) / len(rows), 4),
                "coverageAtK": round(sum(row["coverageAtK"] for row in rows) / len(rows), 4),
                "diversityAtK": round(sum(row["diversityAtK"] for row in rows) / len(rows), 4),
                "noveltyAtK": round(sum(row["noveltyAtK"] for row in rows) / len(rows), 4),
                "confidence": round(sum(row["confidence"] for row in rows) / len(rows), 4),
            }
        else:
            summary = {}
        return Response({"code": 200, "summary": summary, "users": rows})


class AdminDashboardView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response({
            "code": 200,
            "stats": {
                "users": User.objects.count(),
                "songs": Song.objects.count(),
                "activeSongs": Song.objects.filter(is_active=True).count(),
                "playlists": Playlist.objects.count(),
                "behaviors": UserBehavior.objects.count(),
                "plays": UserBehavior.objects.filter(behavior_type=UserBehavior.BEHAVIOR_PLAY).count(),
                "likes": UserLikeSong.objects.count(),
                "playlistLikes": UserFavoritePlaylist.objects.count(),
                "playCount": Song.objects.aggregate(total=Sum("play_count")).get("total") or 0,
            }
        })


class AdminNeteaseStatusView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        session = active_netease_session()
        profile = session.profile if session else {}
        account = (profile or {}).get("account") or {}
        user_profile = (profile or {}).get("profile") or {}
        return Response({
            "code": 200,
            "session": {
                "isActive": bool(session and session.cookie),
                "nickname": user_profile.get("nickname") or "",
                "userId": str(account.get("id") or user_profile.get("userId") or ""),
                "avatarUrl": user_profile.get("avatarUrl") or "",
                "lastLoginAt": session.last_login_at if session else None,
            }
        })


class AdminNeteaseQrKeyView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        data = netease_get("login/qr/key", {"timestamp": int(timezone.now().timestamp() * 1000)}, use_cookie=False)
        return Response(data)


class AdminNeteaseQrCreateView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        key = request.query_params.get("key")
        data = netease_get("login/qr/create", {
            "key": key,
            "qrimg": "true",
            "timestamp": int(timezone.now().timestamp() * 1000),
        }, use_cookie=False)
        return Response(data)


class AdminNeteaseQrCheckView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        key = request.query_params.get("key")
        data = netease_get("login/qr/check", {
            "key": key,
            "timestamp": int(timezone.now().timestamp() * 1000),
        }, use_cookie=False)
        if data.get("code") == 803 and data.get("cookie"):
            cookie = data["cookie"]
            profile = {}
            try:
                profile = netease_get("user/account", cookie=cookie, use_cookie=False)
            except Exception:
                profile = {}
            NeteaseSession.objects.update_or_create(
                name="default",
                defaults={
                    "cookie": cookie,
                    "profile": profile,
                    "is_active": True,
                    "last_login_at": timezone.now(),
                },
            )
        return Response(data)


class AdminNeteaseLogoutView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request):
        NeteaseSession.objects.filter(name="default").update(cookie="", is_active=False)
        return Response({"code": 200, "message": "网易云数据源已退出"})
