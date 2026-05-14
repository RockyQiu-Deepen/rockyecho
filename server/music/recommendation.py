from collections import defaultdict
from hashlib import sha256
from math import sqrt

from django.db.models import Sum

from .content_features import (
    content_profile_scores_for_user,
    content_similarity_scores_for_song,
)
from .models import (
    Playlist,
    PlaylistSong,
    Song,
    UserBehavior,
    UserFavoritePlaylist,
    UserLikeSong,
    UserPlaylistBehavior,
    UserPreference,
)

SONG_LIKE_SCORE = 5.0
SONG_PLAYLIST_SCORE = 2.0
PLAYLIST_FAVORITE_SCORE = 5.0
DEFAULT_NEIGHBOR_LIMIT = 40
SVD_FACTORS = 8
SVD_EPOCHS = 60
SVD_LEARNING_RATE = 0.01
SVD_REGULARIZATION = 0.05
SVD_WEIGHT = 0.55
CF_WEIGHT = 0.45
MIN_HYBRID_ALPHA = 0.2
MAX_HYBRID_ALPHA = 0.85
MAX_RECOMMENDATIONS_PER_ARTIST = 2


def active_song_queryset():
    return Song.objects.filter(is_active=True).select_related("album").prefetch_related("artists", "genres")


def public_playlist_queryset():
    return Playlist.objects.filter(is_public=True).select_related("user").prefetch_related("songs")


def _safe_limit(limit, default=30, maximum=100):
    try:
        value = int(limit)
    except (TypeError, ValueError):
        value = default
    return max(1, min(value, maximum))


def _add_score(matrix, user_id, item_id, score):
    if user_id is None or item_id is None:
        return
    score = float(score or 0)
    if score == 0:
        return
    matrix[user_id][item_id] += score


def _positive_matrix(matrix):
    positive = {}
    for user_id, item_scores in matrix.items():
        positive_scores = {
            item_id: score
            for item_id, score in item_scores.items()
            if score > 0
        }
        if positive_scores:
            positive[user_id] = positive_scores
    return positive


def build_user_song_matrix():
    matrix = defaultdict(lambda: defaultdict(float))

    behavior_scores = (
        UserBehavior.objects.values("user_id", "song_id")
        .annotate(total_score=Sum("score"))
        .iterator()
    )
    for row in behavior_scores:
        _add_score(matrix, row["user_id"], row["song_id"], row["total_score"])

    liked_songs = UserLikeSong.objects.values_list("user_id", "song_id").iterator()
    for user_id, song_id in liked_songs:
        _add_score(matrix, user_id, song_id, SONG_LIKE_SCORE)

    playlist_songs = (
        PlaylistSong.objects.filter(
            playlist__source_type=Playlist.SOURCE_SYSTEM,
            playlist__user__is_active=True,
        )
        .values_list("playlist__user_id", "song_id")
        .iterator()
    )
    for user_id, song_id in playlist_songs:
        _add_score(matrix, user_id, song_id, SONG_PLAYLIST_SCORE)

    return _positive_matrix(matrix)


def build_user_playlist_matrix():
    matrix = defaultdict(lambda: defaultdict(float))

    behavior_scores = (
        UserPlaylistBehavior.objects.values("user_id", "playlist_id")
        .annotate(total_score=Sum("score"))
        .iterator()
    )
    for row in behavior_scores:
        _add_score(matrix, row["user_id"], row["playlist_id"], row["total_score"])

    favorite_playlists = UserFavoritePlaylist.objects.values_list("user_id", "playlist_id").iterator()
    for user_id, playlist_id in favorite_playlists:
        _add_score(matrix, user_id, playlist_id, PLAYLIST_FAVORITE_SCORE)

    return _positive_matrix(matrix)


def _cosine_similarity(vector_a, vector_b):
    if not vector_a or not vector_b:
        return 0.0

    if len(vector_a) > len(vector_b):
        vector_a, vector_b = vector_b, vector_a

    dot_product = sum(score * vector_b.get(item_id, 0.0) for item_id, score in vector_a.items())
    if dot_product <= 0:
        return 0.0

    norm_a = sqrt(sum(score * score for score in vector_a.values()))
    norm_b = sqrt(sum(score * score for score in vector_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot_product / (norm_a * norm_b)


def _predict_user_item_scores(matrix, target_user_id, excluded_item_ids=None, neighbor_limit=DEFAULT_NEIGHBOR_LIMIT):
    target_vector = matrix.get(target_user_id)
    if not target_vector:
        return {}

    excluded_item_ids = set(excluded_item_ids or ())
    neighbors = []
    for user_id, item_scores in matrix.items():
        if user_id == target_user_id:
            continue
        similarity = _cosine_similarity(target_vector, item_scores)
        if similarity > 0:
            neighbors.append((user_id, similarity, item_scores))

    neighbors.sort(key=lambda item: item[1], reverse=True)
    neighbors = neighbors[:neighbor_limit]
    if not neighbors:
        return {}

    weighted_scores = defaultdict(float)
    similarity_totals = defaultdict(float)
    for _, similarity, item_scores in neighbors:
        for item_id, score in item_scores.items():
            if item_id in excluded_item_ids or score <= 0:
                continue
            weighted_scores[item_id] += similarity * score
            similarity_totals[item_id] += similarity

    return {
        item_id: weighted_score / similarity_totals[item_id]
        for item_id, weighted_score in weighted_scores.items()
        if similarity_totals[item_id] > 0
    }


def _normalized_rating(score):
    return max(0.1, min(float(score or 0), 5.0))


def _stable_factor(entity_id, factor_index, namespace):
    digest = sha256(f"{namespace}:{entity_id}:{factor_index}".encode("utf-8")).digest()
    value = int.from_bytes(digest[:4], "big") / 4294967295
    return (value - 0.5) * 0.1


def _dot(vector_a, vector_b):
    return sum(left * right for left, right in zip(vector_a, vector_b))


def _vector_cosine_similarity(vector_a, vector_b):
    if not vector_a or not vector_b:
        return 0.0
    dot_product = _dot(vector_a, vector_b)
    if dot_product <= 0:
        return 0.0
    norm_a = sqrt(sum(value * value for value in vector_a))
    norm_b = sqrt(sum(value * value for value in vector_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot_product / (norm_a * norm_b)


def _factorize_matrix(matrix, factors=SVD_FACTORS, epochs=SVD_EPOCHS):
    observations = [
        (user_id, item_id, _normalized_rating(score))
        for user_id, item_scores in matrix.items()
        for item_id, score in item_scores.items()
        if score > 0
    ]
    if not observations:
        return None

    observations.sort(key=lambda item: (str(item[0]), str(item[1])))
    user_ids = sorted({item[0] for item in observations}, key=str)
    item_ids = sorted({item[1] for item in observations}, key=str)
    global_mean = sum(rating for _, _, rating in observations) / len(observations)

    user_biases = defaultdict(float)
    item_biases = defaultdict(float)
    user_factors = {
        user_id: [_stable_factor(user_id, index, "user") for index in range(factors)]
        for user_id in user_ids
    }
    item_factors = {
        item_id: [_stable_factor(item_id, index, "item") for index in range(factors)]
        for item_id in item_ids
    }

    for _ in range(epochs):
        for user_id, item_id, rating in observations:
            user_vector = user_factors[user_id]
            item_vector = item_factors[item_id]
            prediction = global_mean + user_biases[user_id] + item_biases[item_id] + _dot(user_vector, item_vector)
            error = rating - prediction

            user_biases[user_id] += SVD_LEARNING_RATE * (error - SVD_REGULARIZATION * user_biases[user_id])
            item_biases[item_id] += SVD_LEARNING_RATE * (error - SVD_REGULARIZATION * item_biases[item_id])

            for index in range(factors):
                user_value = user_vector[index]
                item_value = item_vector[index]
                user_vector[index] += SVD_LEARNING_RATE * (error * item_value - SVD_REGULARIZATION * user_value)
                item_vector[index] += SVD_LEARNING_RATE * (error * user_value - SVD_REGULARIZATION * item_value)

    return {
        "global_mean": global_mean,
        "user_biases": user_biases,
        "item_biases": item_biases,
        "user_factors": user_factors,
        "item_factors": item_factors,
    }


def predict_svd_item_scores(matrix, target_user_id, excluded_item_ids=None):
    target_vector = matrix.get(target_user_id)
    if not target_vector:
        return {}

    model = _factorize_matrix(matrix)
    if not model or target_user_id not in model["user_factors"]:
        return {}

    excluded_item_ids = set(excluded_item_ids or ())
    user_vector = model["user_factors"][target_user_id]
    user_bias = model["user_biases"][target_user_id]
    predicted_scores = {}

    for item_id, item_vector in model["item_factors"].items():
        if item_id in excluded_item_ids:
            continue
        predicted_scores[item_id] = (
            model["global_mean"]
            + user_bias
            + model["item_biases"][item_id]
            + _dot(user_vector, item_vector)
        )

    return predicted_scores


def _blend_score_maps(primary_scores, svd_scores):
    if not primary_scores:
        return svd_scores
    if not svd_scores:
        return primary_scores

    blended_scores = {}
    item_ids = set(primary_scores) | set(svd_scores)
    for item_id in item_ids:
        if item_id in primary_scores and item_id in svd_scores:
            blended_scores[item_id] = primary_scores[item_id] * CF_WEIGHT + svd_scores[item_id] * SVD_WEIGHT
        elif item_id in primary_scores:
            blended_scores[item_id] = primary_scores[item_id] * CF_WEIGHT
        else:
            blended_scores[item_id] = svd_scores[item_id] * SVD_WEIGHT
    return blended_scores


def _normalize_score_map(scores):
    if not scores:
        return {}
    values = list(scores.values())
    min_score = min(values)
    max_score = max(values)
    if max_score == min_score:
        return {item_id: 1.0 for item_id in scores}
    return {
        item_id: (score - min_score) / (max_score - min_score)
        for item_id, score in scores.items()
    }


def dynamic_hybrid_alpha(history_count, cf_scores=None, content_scores=None):
    if not cf_scores:
        return 0.0
    if not content_scores:
        return 1.0

    history_count = max(0, int(history_count or 0))
    history_factor = history_count / (history_count + 12)
    coverage_factor = min(len(cf_scores), 30) / 30
    alpha = MIN_HYBRID_ALPHA + 0.55 * history_factor + 0.1 * coverage_factor
    return max(MIN_HYBRID_ALPHA, min(alpha, MAX_HYBRID_ALPHA))


def _hybrid_score_maps(cf_scores, content_scores, alpha):
    normalized_cf_scores = _normalize_score_map(cf_scores)
    normalized_content_scores = _normalize_score_map(content_scores)
    item_ids = set(normalized_cf_scores) | set(normalized_content_scores)
    return {
        item_id: (
            alpha * normalized_cf_scores.get(item_id, 0.0)
            + (1 - alpha) * normalized_content_scores.get(item_id, 0.0)
        )
        for item_id in item_ids
    }


def _svd_item_similarity_scores(matrix, target_item_id):
    model = _factorize_matrix(matrix)
    if not model or target_item_id not in model["item_factors"]:
        return {}

    target_vector = model["item_factors"][target_item_id]
    scores = {}
    for item_id, item_vector in model["item_factors"].items():
        if item_id == target_item_id:
            continue
        similarity = _vector_cosine_similarity(target_vector, item_vector)
        if similarity > 0:
            scores[item_id] = similarity
    return scores


def _target_song_interaction_ids(user):
    if not user or not getattr(user, "is_authenticated", False):
        return set()
    user_id = user.pk
    interacted = set(UserBehavior.objects.filter(user_id=user_id).values_list("song_id", flat=True))
    interacted.update(UserLikeSong.objects.filter(user_id=user_id).values_list("song_id", flat=True))
    interacted.update(
        PlaylistSong.objects.filter(
            playlist__user_id=user_id,
            playlist__source_type=Playlist.SOURCE_SYSTEM,
        ).values_list("song_id", flat=True)
    )
    return interacted


def _target_playlist_interaction_ids(user):
    if not user or not getattr(user, "is_authenticated", False):
        return set()
    user_id = user.pk
    interacted = set(UserPlaylistBehavior.objects.filter(user_id=user_id).values_list("playlist_id", flat=True))
    interacted.update(UserFavoritePlaylist.objects.filter(user_id=user_id).values_list("playlist_id", flat=True))
    interacted.update(Playlist.objects.filter(user_id=user_id).values_list("id", flat=True))
    return interacted


def _sort_by_scores(objects, score_map):
    return sorted(objects, key=lambda item: score_map.get(item.id, 0), reverse=True)


def _song_artist_ids(song):
    prefetched_artists = getattr(song, "_prefetched_objects_cache", {}).get("artists")
    if prefetched_artists is not None:
        return [artist.id for artist in prefetched_artists]
    return list(song.artists.values_list("id", flat=True))


def _diversify_songs(songs, limit, max_per_artist=MAX_RECOMMENDATIONS_PER_ARTIST):
    if limit <= 0:
        return []

    selected = []
    deferred = []
    artist_counts = defaultdict(int)
    seen_ids = set()

    for song in songs:
        if song.id in seen_ids:
            continue
        artist_ids = _song_artist_ids(song)
        if not artist_ids or all(artist_counts[artist_id] < max_per_artist for artist_id in artist_ids):
            selected.append(song)
            seen_ids.add(song.id)
            for artist_id in artist_ids:
                artist_counts[artist_id] += 1
        else:
            deferred.append(song)
        if len(selected) >= limit:
            return selected

    for song in deferred:
        if song.id in seen_ids:
            continue
        selected.append(song)
        seen_ids.add(song.id)
        if len(selected) >= limit:
            break
    return selected


def _append_unique(current, candidates, limit):
    seen_ids = {item.id for item in current}
    for candidate in candidates:
        if candidate.id in seen_ids:
            continue
        current.append(candidate)
        seen_ids.add(candidate.id)
        if len(current) >= limit:
            break
    return current


def fallback_songs_for_user(user, limit=30, exclude_ids=None):
    limit = _safe_limit(limit)
    exclude_ids = set(exclude_ids or ())
    results = []
    seen_ids = set(exclude_ids)
    queryset = active_song_queryset()

    if user and getattr(user, "is_authenticated", False):
        preference_genres = UserPreference.objects.filter(user=user).values_list("genre_id", flat=True)
        if preference_genres:
            preferred_songs = (
                queryset.filter(genres__id__in=preference_genres)
                .exclude(id__in=seen_ids)
                .distinct()
                .order_by("-play_count", "-created_at")[:limit]
            )
            results = _append_unique(results, list(preferred_songs), limit)
            seen_ids.update(song.id for song in results)

    if len(results) < limit:
        hot_songs = queryset.exclude(id__in=seen_ids).order_by("-play_count", "-created_at")[:limit - len(results)]
        results = _append_unique(results, list(hot_songs), limit)

    return results


def recommend_songs_for_user(user, limit=30):
    limit = _safe_limit(limit)
    excluded_song_ids = _target_song_interaction_ids(user)
    matrix = build_user_song_matrix()
    cf_scores = _predict_user_item_scores(matrix, user.pk, excluded_song_ids)
    svd_scores = predict_svd_item_scores(matrix, user.pk, excluded_song_ids)
    collaborative_scores = _blend_score_maps(cf_scores, svd_scores)
    content_scores = content_profile_scores_for_user(user, excluded_song_ids=excluded_song_ids)
    alpha = dynamic_hybrid_alpha(len(excluded_song_ids), collaborative_scores, content_scores)
    predicted_scores = _hybrid_score_maps(collaborative_scores, content_scores, alpha)

    songs = []
    if predicted_scores:
        recommended = active_song_queryset().filter(id__in=predicted_scores.keys()).distinct()
        songs = _diversify_songs(_sort_by_scores(list(recommended), predicted_scores), limit)

    if len(songs) < limit:
        fallback = fallback_songs_for_user(user, limit - len(songs), exclude_ids=excluded_song_ids | {song.id for song in songs})
        songs = _append_unique(songs, fallback, limit)

    return songs


def fallback_similar_songs(song, limit=5, exclude_ids=None):
    limit = _safe_limit(limit, default=5, maximum=30)
    exclude_ids = set(exclude_ids or ())
    exclude_ids.add(song.id)
    results = []
    queryset = active_song_queryset().exclude(id__in=exclude_ids)
    genre_ids = list(song.genres.values_list("id", flat=True))

    if genre_ids:
        same_genre = (
            queryset.filter(genres__id__in=genre_ids)
            .distinct()
            .order_by("-play_count", "-created_at")[:limit]
        )
        results = _append_unique(results, list(same_genre), limit)
        exclude_ids.update(candidate.id for candidate in results)

    if len(results) < limit:
        hot_songs = active_song_queryset().exclude(id__in=exclude_ids).order_by("-play_count", "-created_at")[:limit - len(results)]
        results = _append_unique(results, list(hot_songs), limit)

    return results


def similar_songs_for_song(song, limit=5):
    limit = _safe_limit(limit, default=5, maximum=30)
    matrix = build_user_song_matrix()
    item_vectors = defaultdict(dict)
    for user_id, song_scores in matrix.items():
        for song_id, score in song_scores.items():
            item_vectors[song_id][user_id] = score

    target_vector = item_vectors.get(song.id)
    predicted_scores = {}
    if target_vector:
        for song_id, vector in item_vectors.items():
            if song_id == song.id:
                continue
            similarity = _cosine_similarity(target_vector, vector)
            if similarity > 0:
                predicted_scores[song_id] = similarity

    collaborative_scores = _blend_score_maps(predicted_scores, _svd_item_similarity_scores(matrix, song.id))
    content_scores = content_similarity_scores_for_song(song, allow_extract=True)
    item_history_count = len(item_vectors.get(song.id, {}))
    alpha = dynamic_hybrid_alpha(item_history_count, collaborative_scores, content_scores)
    predicted_scores = _hybrid_score_maps(collaborative_scores, content_scores, alpha)

    songs = []
    if predicted_scores:
        recommended = active_song_queryset().filter(id__in=predicted_scores.keys()).distinct()
        songs = _diversify_songs(_sort_by_scores(list(recommended), predicted_scores), limit)

    if len(songs) < limit:
        fallback = fallback_similar_songs(song, limit - len(songs), exclude_ids={candidate.id for candidate in songs})
        songs = _append_unique(songs, fallback, limit)

    return songs


def _playlist_scores_from_user_songs(user, excluded_playlist_ids):
    matrix = build_user_song_matrix()
    song_scores = matrix.get(user.pk, {})
    if not song_scores:
        return {}

    playlist_scores = defaultdict(float)
    relations = (
        PlaylistSong.objects.filter(playlist__is_public=True, song_id__in=song_scores.keys())
        .exclude(playlist_id__in=excluded_playlist_ids)
        .values_list("playlist_id", "song_id")
        .iterator()
    )
    for playlist_id, song_id in relations:
        playlist_scores[playlist_id] += song_scores.get(song_id, 0)
    return dict(playlist_scores)


def fallback_playlists_for_user(user, limit=30, exclude_ids=None):
    limit = _safe_limit(limit)
    exclude_ids = set(exclude_ids or ())
    results = []
    queryset = public_playlist_queryset().exclude(id__in=exclude_ids)

    if user and getattr(user, "is_authenticated", False):
        queryset = queryset.exclude(user_id=user.pk)
        song_based_scores = _playlist_scores_from_user_songs(user, exclude_ids)
        if song_based_scores:
            playlists = queryset.filter(id__in=song_based_scores.keys()).distinct()
            results = _append_unique(results, _sort_by_scores(list(playlists), song_based_scores), limit)
            exclude_ids.update(playlist.id for playlist in results)

        if len(results) < limit:
            preference_genres = UserPreference.objects.filter(user=user).values_list("genre_id", flat=True)
            if preference_genres:
                preferred_playlists = (
                    public_playlist_queryset()
                    .exclude(id__in=exclude_ids)
                    .exclude(user_id=user.pk)
                    .filter(playlist_songs__song__genres__id__in=preference_genres)
                    .distinct()
                    .order_by("-play_count", "-updated_at")[:limit - len(results)]
                )
                results = _append_unique(results, list(preferred_playlists), limit)
                exclude_ids.update(playlist.id for playlist in results)

    if len(results) < limit:
        hot_playlists = (
            queryset.exclude(id__in=exclude_ids)
            .order_by("-play_count", "-updated_at")[:limit - len(results)]
        )
        results = _append_unique(results, list(hot_playlists), limit)

    return results


def recommend_playlists_for_user(user, limit=30):
    limit = _safe_limit(limit)
    excluded_playlist_ids = _target_playlist_interaction_ids(user)
    matrix = build_user_playlist_matrix()
    cf_scores = _predict_user_item_scores(matrix, user.pk, excluded_playlist_ids)
    svd_scores = predict_svd_item_scores(matrix, user.pk, excluded_playlist_ids)
    predicted_scores = _blend_score_maps(cf_scores, svd_scores)

    playlists = []
    if predicted_scores:
        recommended = public_playlist_queryset().filter(id__in=predicted_scores.keys()).exclude(user_id=user.pk).distinct()
        playlists = _sort_by_scores(list(recommended), predicted_scores)[:limit]

    if len(playlists) < limit:
        fallback = fallback_playlists_for_user(
            user,
            limit - len(playlists),
            exclude_ids=excluded_playlist_ids | {playlist.id for playlist in playlists},
        )
        playlists = _append_unique(playlists, fallback, limit)

    return playlists


def recommendation_diagnostics_for_user(user, limit=10):
    """Return an explainable snapshot of the hybrid recommendation pipeline for admin evaluation."""
    limit = _safe_limit(limit, default=10, maximum=30)
    excluded_song_ids = _target_song_interaction_ids(user)
    matrix = build_user_song_matrix()
    cf_scores = _predict_user_item_scores(matrix, user.pk, excluded_song_ids)
    svd_scores = predict_svd_item_scores(matrix, user.pk, excluded_song_ids)
    collaborative_scores = _blend_score_maps(cf_scores, svd_scores)
    content_scores = content_profile_scores_for_user(user, excluded_song_ids=excluded_song_ids)
    alpha = dynamic_hybrid_alpha(len(excluded_song_ids), collaborative_scores, content_scores)
    hybrid_scores = _hybrid_score_maps(collaborative_scores, content_scores, alpha)

    recommended = []
    if hybrid_scores:
        candidates = active_song_queryset().filter(id__in=hybrid_scores.keys()).distinct()
        recommended = _diversify_songs(_sort_by_scores(list(candidates), hybrid_scores), limit)

    if len(recommended) < limit:
        fallback = fallback_songs_for_user(
            user,
            limit - len(recommended),
            exclude_ids=excluded_song_ids | {song.id for song in recommended},
        )
        recommended = _append_unique(recommended, fallback, limit)

    normalized_cf_scores = _normalize_score_map(collaborative_scores)
    normalized_content_scores = _normalize_score_map(content_scores)
    rows = []
    for song in recommended:
        cf_score = normalized_cf_scores.get(song.id, 0.0)
        content_score = normalized_content_scores.get(song.id, 0.0)
        hybrid_score = hybrid_scores.get(song.id, 0.0)
        if song.id not in hybrid_scores:
            hybrid_score = cf_score or content_score
        rows.append({
            "id": str(song.id),
            "name": song.title,
            "artists": [artist.name for artist in song.artists.all()],
            "hybridScore": round(hybrid_score, 4),
            "collaborativeScore": round(cf_score, 4),
            "contentScore": round(content_score, 4),
            "source": (
                "hybrid"
                if cf_score > 0 and content_score > 0
                else "collaborative"
                if cf_score > 0
                else "content"
                if content_score > 0
                else "fallback"
            ),
        })

    return {
        "userId": str(user.id),
        "username": user.username,
        "nickname": user.nickname or user.username,
        "historyCount": len(excluded_song_ids),
        "alpha": round(alpha, 4),
        "contentWeight": round(1 - alpha, 4),
        "cfCandidateCount": len(collaborative_scores),
        "svdCandidateCount": len(svd_scores),
        "contentCandidateCount": len(content_scores),
        "hybridCandidateCount": len(hybrid_scores),
        "recommended": rows,
    }
