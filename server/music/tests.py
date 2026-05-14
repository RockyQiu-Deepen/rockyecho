import shutil
import tempfile
import io
import math
import struct
import wave

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .content_features import (
    content_similarity_scores_for_song,
    extract_song_content_feature,
)
from .models import Artist, Playlist, Song, SongFeature, UserBehavior, UserFavoritePlaylist
from .recommendation import (
    _diversify_songs,
    build_user_song_matrix,
    dynamic_hybrid_alpha,
    predict_svd_item_scores,
    recommendation_diagnostics_for_user,
    recommend_playlists_for_user,
    recommend_songs_for_user,
    similar_songs_for_song,
)

User = get_user_model()
TEST_MEDIA_ROOT = tempfile.mkdtemp()


class CollaborativeFilteringRecommendationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.target_user = User.objects.create_user(username="target", password="pass")
        self.neighbor_user = User.objects.create_user(username="neighbor", password="pass")
        self.other_user = User.objects.create_user(username="other", password="pass")
        self.playlist_owner = User.objects.create_user(username="owner", password="pass")
        self.artist = Artist.objects.create(name="测试歌手")

        self.song_a = self.create_song("共同喜欢的歌")
        self.song_b = self.create_song("邻居喜欢的歌")
        self.song_c = self.create_song("无关热门歌", play_count=10)

        self.add_song_behavior(self.target_user, self.song_a, 5)
        self.add_song_behavior(self.neighbor_user, self.song_a, 5)
        self.add_song_behavior(self.neighbor_user, self.song_b, 5)
        self.add_song_behavior(self.other_user, self.song_c, 5)

    def create_song(self, title, play_count=0):
        song = Song.objects.create(title=title, duration=180, play_count=play_count)
        song.artists.add(self.artist)
        return song

    def add_song_behavior(self, user, song, score):
        return UserBehavior.objects.create(
            user=user,
            song=song,
            behavior_type=UserBehavior.BEHAVIOR_LIKE,
            score=score,
        )

    def test_recommend_songs_uses_similar_users(self):
        songs = recommend_songs_for_user(self.target_user, limit=1)

        self.assertEqual([song.id for song in songs], [self.song_b.id])

    def test_svd_predicts_unheard_candidate_from_rating_matrix(self):
        matrix = build_user_song_matrix()
        scores = predict_svd_item_scores(matrix, self.target_user.id, excluded_item_ids={self.song_a.id})

        self.assertIn(self.song_b.id, scores)

    def test_daily_recommend_song_api_uses_collaborative_filtering(self):
        self.client.force_authenticate(self.target_user)

        response = self.client.get("/api/music/recommend/songs/?limit=1")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["songs"][0]["id"], str(self.song_b.id))

    def test_similar_songs_use_item_collaborative_filtering(self):
        songs = similar_songs_for_song(self.song_a, limit=1)

        self.assertEqual([song.id for song in songs], [self.song_b.id])

    def test_recommend_playlists_uses_similar_users(self):
        shared_playlist = Playlist.objects.create(user=self.playlist_owner, name="共同收藏歌单")
        neighbor_playlist = Playlist.objects.create(user=self.playlist_owner, name="邻居收藏歌单")
        unrelated_playlist = Playlist.objects.create(user=self.playlist_owner, name="无关歌单", play_count=20)
        UserFavoritePlaylist.objects.create(user=self.target_user, playlist=shared_playlist)
        UserFavoritePlaylist.objects.create(user=self.neighbor_user, playlist=shared_playlist)
        UserFavoritePlaylist.objects.create(user=self.neighbor_user, playlist=neighbor_playlist)
        UserFavoritePlaylist.objects.create(user=self.other_user, playlist=unrelated_playlist)

        playlists = recommend_playlists_for_user(self.target_user, limit=1)

        self.assertEqual([playlist.id for playlist in playlists], [neighbor_playlist.id])

    def test_diversify_songs_limits_same_artist_before_deferred_items(self):
        another_artist = Artist.objects.create(name="另一个歌手")
        same_artist_songs = [self.create_song(f"同歌手歌曲{index}") for index in range(3)]
        different_artist_song = Song.objects.create(title="不同歌手歌曲", duration=180)
        different_artist_song.artists.add(another_artist)

        diversified = _diversify_songs([*same_artist_songs, different_artist_song], limit=4, max_per_artist=2)

        self.assertEqual(diversified[:3], [same_artist_songs[0], same_artist_songs[1], different_artist_song])


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class ContentRecommendationTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username="content-user", password="pass")
        self.artist = Artist.objects.create(name="内容歌手")

    def create_song_with_audio(self, title, audio_bytes):
        song = Song.objects.create(title=title, duration=180)
        song.artists.add(self.artist)
        song.file_url.save(f"{title}.wav", ContentFile(audio_bytes), save=True)
        return song

    def make_wave_bytes(self, frequency=440, seconds=0.3, sample_rate=8000):
        buffer = io.BytesIO()
        total_samples = int(sample_rate * seconds)
        with wave.open(buffer, "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(sample_rate)
            frames = []
            for index in range(total_samples):
                value = int(16000 * math.sin(2 * math.pi * frequency * index / sample_rate))
                frames.append(struct.pack("<h", value))
            audio.writeframes(b"".join(frames))
        return buffer.getvalue()

    def test_content_feature_extracts_vector_and_removes_local_mp3(self):
        song = self.create_song_with_audio("待分析歌曲", self.make_wave_bytes(440))
        file_name = song.file_url.name

        vector = extract_song_content_feature(song, delete_source_after_extract=True)
        song.refresh_from_db()
        feature = SongFeature.objects.get(song=song)

        self.assertGreater(len(vector), 100)
        self.assertEqual(feature.feature_status, SongFeature.STATUS_READY)
        self.assertEqual(feature.analysis_data["embeddingDim"], 128)
        self.assertIn(feature.analysis_data["decoder"], {"miniaudio", "wave"})
        self.assertIn("spectralCentroidHz", feature.analysis_data)
        self.assertFalse(song.file_url)
        self.assertFalse(Song._meta.get_field("file_url").storage.exists(file_name))

    def test_admin_music_analysis_api_returns_interpretable_metrics(self):
        admin = User.objects.create_user(username="analysis-admin", password="pass", is_staff=True)
        song = self.create_song_with_audio("管理端分析歌曲", self.make_wave_bytes(440))
        self.client.force_authenticate(admin)

        response = self.client.post(f"/api/music/admin/songs/{song.id}/analyze/", {"force": True}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["row"]["featureStatus"], SongFeature.STATUS_READY)
        self.assertEqual(response.data["row"]["analysis"]["embeddingDim"], 128)

    def test_audio_analysis_distinguishes_low_and_high_frequency_tones(self):
        low_song = self.create_song_with_audio("低频歌曲", self.make_wave_bytes(220))
        high_song = self.create_song_with_audio("高频歌曲", self.make_wave_bytes(1600))
        extract_song_content_feature(low_song)
        extract_song_content_feature(high_song)

        low_centroid = SongFeature.objects.get(song=low_song).analysis_data["spectralCentroidHz"]
        high_centroid = SongFeature.objects.get(song=high_song).analysis_data["spectralCentroidHz"]

        self.assertGreater(high_centroid, low_centroid)

    def test_content_similarity_supports_cold_start_similar_songs(self):
        shared_audio = self.make_wave_bytes(440)
        target = self.create_song_with_audio("内容目标", shared_audio)
        similar = self.create_song_with_audio("内容相似", shared_audio)
        different = self.create_song_with_audio("内容不同", self.make_wave_bytes(1600))
        extract_song_content_feature(target)
        extract_song_content_feature(similar)
        extract_song_content_feature(different)

        scores = content_similarity_scores_for_song(target)

        self.assertGreater(scores[similar.id], scores.get(different.id, 0))

    def test_song_recommendation_falls_back_to_content_for_new_song(self):
        liked_song = self.create_song_with_audio("喜欢过的歌", self.make_wave_bytes(440))
        cold_song = self.create_song_with_audio("全新冷启动歌", self.make_wave_bytes(440))
        extract_song_content_feature(liked_song)
        extract_song_content_feature(cold_song)
        UserBehavior.objects.create(
            user=self.user,
            song=liked_song,
            behavior_type=UserBehavior.BEHAVIOR_LIKE,
            score=5,
        )

        songs = recommend_songs_for_user(self.user, limit=1)

        self.assertEqual([song.id for song in songs], [cold_song.id])

    def test_recommendation_diagnostics_exposes_hybrid_algorithm_state(self):
        liked_song = self.create_song_with_audio("诊断喜欢歌曲", self.make_wave_bytes(440))
        cold_song = self.create_song_with_audio("诊断内容候选", self.make_wave_bytes(440))
        extract_song_content_feature(liked_song)
        extract_song_content_feature(cold_song)
        UserBehavior.objects.create(
            user=self.user,
            song=liked_song,
            behavior_type=UserBehavior.BEHAVIOR_LIKE,
            score=5,
        )

        diagnostics = recommendation_diagnostics_for_user(self.user, limit=1)

        self.assertEqual(diagnostics["contentCandidateCount"], 1)
        self.assertEqual(diagnostics["recommended"][0]["id"], str(cold_song.id))
        self.assertIn("alpha", diagnostics)

    def test_dynamic_hybrid_alpha_grows_with_user_history(self):
        cold_alpha = dynamic_hybrid_alpha(1, cf_scores={"cf": 0.8}, content_scores={"content": 0.9})
        rich_alpha = dynamic_hybrid_alpha(60, cf_scores={"cf": 0.8}, content_scores={"content": 0.9})

        self.assertLess(cold_alpha, rich_alpha)
