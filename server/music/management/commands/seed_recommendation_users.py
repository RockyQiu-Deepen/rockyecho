from random import Random

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from music.models import Playlist, PlaylistSong, Song, UserBehavior, UserFavoritePlaylist, UserLikeSong, UserPlaylistBehavior


class Command(BaseCommand):
    help = "Create demo users and interactions to enrich collaborative filtering recommendations."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=50)

    def handle(self, *args, **options):
        count = max(1, int(options["count"]))
        rng = Random(20260428)
        User = get_user_model()
        songs = list(Song.objects.filter(is_active=True).order_by("-play_count", "-created_at")[:200])
        playlists = list(Playlist.objects.filter(is_public=True).order_by("-play_count", "-updated_at")[:80])

        created_users = 0
        behavior_count = 0
        for index in range(1, count + 1):
            username = f"demo_cf_user_{index:02d}"
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "nickname": f"推荐样本用户{index:02d}",
                    "description": "用于协同过滤推荐的数据样本",
                    "is_active": True,
                },
            )
            if created:
                user.set_password("demo123456")
                user.save(update_fields=["password"])
                created_users += 1

            if songs:
                start = (index * 3) % len(songs)
                preferred = [songs[(start + step) % len(songs)] for step in range(min(12, len(songs)))]
                for song in preferred[:8]:
                    UserBehavior.objects.get_or_create(
                        user=user,
                        song=song,
                        behavior_type=UserBehavior.BEHAVIOR_PLAY,
                        defaults={"score": 1, "progress_ms": rng.randint(20_000, 180_000), "duration_ms": max(song.duration * 1000, 1)},
                    )
                    behavior_count += 1
                for song in preferred[2:6]:
                    UserLikeSong.objects.get_or_create(user=user, song=song)
                    UserBehavior.objects.get_or_create(
                        user=user,
                        song=song,
                        behavior_type=UserBehavior.BEHAVIOR_LIKE,
                        defaults={"score": 5},
                    )
                for song in preferred[6:9]:
                    UserBehavior.objects.get_or_create(
                        user=user,
                        song=song,
                        behavior_type=UserBehavior.BEHAVIOR_MV_VIEW,
                        defaults={"score": 2},
                    )

                playlist, _ = Playlist.objects.get_or_create(
                    user=user,
                    name=f"推荐样本歌单{index:02d}",
                    defaults={"description": "用于推荐矩阵的样本歌单", "is_public": True},
                )
                for order, song in enumerate(preferred[:10]):
                    PlaylistSong.objects.get_or_create(playlist=playlist, song=song, defaults={"sort_order": order})

            if playlists:
                start = (index * 2) % len(playlists)
                for playlist in [playlists[(start + step) % len(playlists)] for step in range(min(5, len(playlists)))]:
                    if playlist.user_id == user.id:
                        continue
                    UserFavoritePlaylist.objects.get_or_create(user=user, playlist=playlist)
                    UserPlaylistBehavior.objects.get_or_create(
                        user=user,
                        playlist=playlist,
                        behavior_type=UserPlaylistBehavior.BEHAVIOR_FAVORITE,
                        defaults={"score": 5},
                    )

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {count} demo users ({created_users} newly created), songs={len(songs)}, playlists={len(playlists)}, play_behaviors~={behavior_count}."
        ))
