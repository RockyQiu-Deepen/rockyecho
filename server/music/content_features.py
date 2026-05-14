import math
import wave
from collections import defaultdict

from django.core.files.storage import default_storage
from django.db.models import Sum
from django.utils import timezone

from .models import Playlist, PlaylistSong, SongFeature, UserBehavior, UserLikeSong

MEL_BANDS = 48
FRAME_SIZE = 256
HOP_LENGTH = 128
FFT_BINS = 96
MAX_SAMPLES = 12288
MAX_AUDIO_BYTES = 768 * 1024
EMBEDDING_DIM = 128
FEATURE_VERSION = "logmel-audio-analysis-v2"

CONV_FILTERS = (
    ((1, 0, -1), (2, 0, -2), (1, 0, -1)),
    ((1, 2, 1), (0, 0, 0), (-1, -2, -1)),
    ((0, 1, 0), (1, -4, 1), (0, 1, 0)),
    ((1, 1, 1), (1, -8, 1), (1, 1, 1)),
    ((1, 0, 0), (0, 1, 0), (0, 0, -1)),
    ((0, 0, 1), (0, 1, 0), (-1, 0, 0)),
    ((1, -2, 1), (1, -2, 1), (1, -2, 1)),
    ((1, 1, 1), (-2, -2, -2), (1, 1, 1)),
)


def cosine_similarity(vector_a, vector_b):
    if not vector_a or not vector_b:
        return 0.0
    length = min(len(vector_a), len(vector_b))
    dot_product = sum(float(vector_a[index]) * float(vector_b[index]) for index in range(length))
    if dot_product <= 0:
        return 0.0
    norm_a = math.sqrt(sum(float(value) * float(value) for value in vector_a[:length]))
    norm_b = math.sqrt(sum(float(value) * float(value) for value in vector_b[:length]))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot_product / (norm_a * norm_b)


def _samples_from_wave_file(file_path):
    try:
        with wave.open(file_path, "rb") as audio:
            channels = max(1, audio.getnchannels())
            sample_width = audio.getsampwidth()
            sample_rate = audio.getframerate() or 22050
            raw_frames = audio.readframes(min(audio.getnframes(), MAX_SAMPLES * channels))
    except (wave.Error, FileNotFoundError, OSError):
        return None, None

    if sample_width not in (1, 2, 4):
        return None, None

    samples = []
    frame_width = sample_width * channels
    for offset in range(0, len(raw_frames) - frame_width + 1, frame_width):
        channel_values = []
        for channel in range(channels):
            start = offset + channel * sample_width
            raw_value = raw_frames[start:start + sample_width]
            if sample_width == 1:
                value = (raw_value[0] - 128) / 128.0
            else:
                max_value = float(2 ** (8 * sample_width - 1))
                value = int.from_bytes(raw_value, "little", signed=True) / max_value
            channel_values.append(value)
        samples.append(sum(channel_values) / len(channel_values))
        if len(samples) >= MAX_SAMPLES:
            break
    return samples, sample_rate


def _samples_from_optional_decoder(file_path):
    try:
        import miniaudio
    except ImportError:
        return None, None

    try:
        decoded = miniaudio.decode_file(file_path)
    except Exception:
        return None, None

    channels = max(1, getattr(decoded, "nchannels", 1))
    sample_rate = getattr(decoded, "sample_rate", 22050) or 22050
    raw_samples = list(getattr(decoded, "samples", [])[:MAX_SAMPLES * channels])
    if not raw_samples:
        return None, None

    max_abs = max(max(abs(float(value)) for value in raw_samples), 1.0)
    samples = []
    for offset in range(0, len(raw_samples), channels):
        channel_values = raw_samples[offset:offset + channels]
        samples.append(sum(float(value) / max_abs for value in channel_values) / len(channel_values))
        if len(samples) >= MAX_SAMPLES:
            break
    return samples, sample_rate


def _samples_from_bytes(audio_bytes):
    if not audio_bytes:
        return [], 22050
    step = max(1, len(audio_bytes) // MAX_SAMPLES)
    return [
        (audio_bytes[index] - 128) / 128.0
        for index in range(0, len(audio_bytes), step)
    ][:MAX_SAMPLES], 22050


def _load_samples(file_path, audio_bytes):
    samples, sample_rate = _samples_from_optional_decoder(file_path)
    if samples:
        return samples, sample_rate, "miniaudio"

    samples, sample_rate = _samples_from_wave_file(file_path)
    if samples:
        return samples, sample_rate, "wave"

    samples, sample_rate = _samples_from_bytes(audio_bytes)
    return samples, sample_rate, "byte-fallback"


def _windowed_frames(samples):
    if not samples:
        return []

    if len(samples) < FRAME_SIZE:
        samples = samples + [0.0] * (FRAME_SIZE - len(samples))

    frame_starts = list(range(0, len(samples) - FRAME_SIZE + 1, HOP_LENGTH))
    if len(frame_starts) > 48:
        step = max(1, len(frame_starts) // 48)
        frame_starts = frame_starts[::step][:48]

    window = [
        0.54 - 0.46 * math.cos(2 * math.pi * index / (FRAME_SIZE - 1))
        for index in range(FRAME_SIZE)
    ]
    return [
        [
            samples[start + index] * window[index]
            for index in range(FRAME_SIZE)
        ]
        for start in frame_starts
    ]


def _hz_to_mel(hz):
    return 2595 * math.log10(1 + hz / 700)


def _mel_band_indexes(sample_rate):
    max_mel = _hz_to_mel(sample_rate / 2)
    mel_edges = [max_mel * index / MEL_BANDS for index in range(MEL_BANDS + 1)]
    bin_mels = [_hz_to_mel(index * sample_rate / FRAME_SIZE) for index in range(FFT_BINS)]
    bands = []
    for band_index in range(MEL_BANDS):
        left = mel_edges[band_index]
        right = mel_edges[band_index + 1]
        indexes = [
            index
            for index, mel in enumerate(bin_mels)
            if left <= mel < right
        ]
        if not indexes:
            target = (left + right) / 2
            indexes = [min(range(FFT_BINS), key=lambda index: abs(bin_mels[index] - target))]
        bands.append(indexes)
    return bands


def _power_spectrum(frame):
    powers = []
    frame_length = len(frame)
    for bin_index in range(FFT_BINS):
        real = 0.0
        imaginary = 0.0
        for sample_index, sample in enumerate(frame):
            angle = 2 * math.pi * bin_index * sample_index / frame_length
            real += sample * math.cos(angle)
            imaginary -= sample * math.sin(angle)
        powers.append((real * real + imaginary * imaginary) / frame_length)
    return powers


def _log_mel_spectrogram(samples, sample_rate):
    frames = _windowed_frames(samples)
    if not frames:
        return []
    mel_bands = _mel_band_indexes(sample_rate)
    spectrogram = []

    for frame in frames:
        powers = _power_spectrum(frame)
        row = []
        for indexes in mel_bands:
            energy = sum(powers[index] for index in indexes) / len(indexes)
            row.append(math.log1p(energy))
        spectrogram.append(row)

    return spectrogram


def _column_stats(matrix):
    if not matrix:
        return [], []
    columns = len(matrix[0])
    means = []
    stds = []
    for column in range(columns):
        values = [row[column] for row in matrix]
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        means.append(mean)
        stds.append(math.sqrt(variance))
    return means, stds


def _delta_means(matrix):
    if len(matrix) < 2:
        return [0.0] * (len(matrix[0]) if matrix else MEL_BANDS)
    columns = len(matrix[0])
    deltas = []
    for column in range(columns):
        changes = [
            abs(matrix[row_index][column] - matrix[row_index - 1][column])
            for row_index in range(1, len(matrix))
        ]
        deltas.append(sum(changes) / len(changes))
    return deltas


def _conv_stats(matrix):
    if len(matrix) < 3 or len(matrix[0]) < 3:
        return [0.0] * (len(CONV_FILTERS) * 3)

    stats = []
    for kernel in CONV_FILTERS:
        activations = []
        for row in range(1, len(matrix) - 1):
            for column in range(1, len(matrix[0]) - 1):
                value = 0.0
                for kernel_row in range(3):
                    for kernel_column in range(3):
                        value += (
                            matrix[row + kernel_row - 1][column + kernel_column - 1]
                            * kernel[kernel_row][kernel_column]
                        )
                activations.append(max(0.0, value))
        if activations:
            mean = sum(activations) / len(activations)
            variance = sum((value - mean) ** 2 for value in activations) / len(activations)
            stats.extend([mean, max(activations), math.sqrt(variance)])
        else:
            stats.extend([0.0, 0.0, 0.0])
    return stats


def _pooled_grid(matrix, row_parts=4, column_parts=4):
    if not matrix:
        return [0.0] * (row_parts * column_parts)

    rows = len(matrix)
    columns = len(matrix[0])
    pooled = []
    for row_part in range(row_parts):
        row_start = row_part * rows // row_parts
        row_end = max(row_start + 1, (row_part + 1) * rows // row_parts)
        for column_part in range(column_parts):
            column_start = column_part * columns // column_parts
            column_end = max(column_start + 1, (column_part + 1) * columns // column_parts)
            values = [
                matrix[row][column]
                for row in range(row_start, min(row_end, rows))
                for column in range(column_start, min(column_end, columns))
            ]
            pooled.append(sum(values) / len(values) if values else 0.0)
    return pooled


def _normalize_embedding(vector):
    if not vector:
        return []
    mean = sum(vector) / len(vector)
    centered = [value - mean for value in vector]
    norm = math.sqrt(sum(value * value for value in centered))
    if norm == 0:
        return [0.0 for _ in centered]
    return [round(value / norm, 6) for value in centered]


def _resize_vector(vector, target_dim=EMBEDDING_DIM):
    if not vector:
        return []
    if len(vector) == target_dim:
        return vector
    if len(vector) < target_dim:
        return vector + [0.0] * (target_dim - len(vector))

    bucket_size = len(vector) / target_dim
    resized = []
    for index in range(target_dim):
        start = int(index * bucket_size)
        end = max(start + 1, int((index + 1) * bucket_size))
        bucket = vector[start:end]
        resized.append(sum(bucket) / len(bucket))
    return resized


def _safe_round(value, digits=4):
    if value is None or math.isnan(float(value)) or math.isinf(float(value)):
        return 0
    return round(float(value), digits)


def _mean(values):
    return sum(values) / len(values) if values else 0.0


def _std(values):
    if not values:
        return 0.0
    mean = _mean(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def _zero_crossing_rate(frame):
    if len(frame) < 2:
        return 0.0
    crossings = 0
    for index in range(1, len(frame)):
        previous = frame[index - 1]
        current = frame[index]
        if (previous >= 0 > current) or (previous < 0 <= current):
            crossings += 1
    return crossings / (len(frame) - 1)


def _estimate_tempo_bpm(rms_values, sample_rate):
    if len(rms_values) < 4:
        return 0
    onset = [max(0.0, rms_values[index] - rms_values[index - 1]) for index in range(1, len(rms_values))]
    if not any(onset):
        return 0

    min_lag = max(1, int(60 * sample_rate / (200 * HOP_LENGTH)))
    max_lag = min(len(onset) - 1, int(60 * sample_rate / (60 * HOP_LENGTH)))
    best_lag = 0
    best_score = 0.0
    for lag in range(min_lag, max_lag + 1):
        score = sum(onset[index] * onset[index - lag] for index in range(lag, len(onset)))
        if score > best_score:
            best_score = score
            best_lag = lag
    if not best_lag:
        return 0
    return int(round(60 * sample_rate / (best_lag * HOP_LENGTH)))


def audio_analysis_from_samples(samples, sample_rate, spectrogram, decoder="unknown"):
    frames = _windowed_frames(samples)
    if not frames:
        return {}

    powers_by_frame = [_power_spectrum(frame) for frame in frames]
    frequencies = [index * sample_rate / FRAME_SIZE for index in range(FFT_BINS)]
    nyquist = max(sample_rate / 2, 1)

    rms_values = [
        math.sqrt(sum(sample * sample for sample in frame) / len(frame))
        for frame in frames
    ]
    zcr_values = [_zero_crossing_rate(frame) for frame in frames]
    centroids = []
    bandwidths = []
    rolloffs = []
    low_energy = 0.0
    mid_energy = 0.0
    high_energy = 0.0

    for powers in powers_by_frame:
        total_power = sum(powers)
        if total_power <= 0:
            centroids.append(0.0)
            bandwidths.append(0.0)
            rolloffs.append(0.0)
            continue

        centroid = sum(frequencies[index] * powers[index] for index in range(len(powers))) / total_power
        centroids.append(centroid)
        bandwidths.append(math.sqrt(
            sum(((frequencies[index] - centroid) ** 2) * powers[index] for index in range(len(powers))) / total_power
        ))

        cumulative = 0.0
        rolloff_frequency = frequencies[-1]
        for index, power in enumerate(powers):
            cumulative += power
            if cumulative >= total_power * 0.85:
                rolloff_frequency = frequencies[index]
                break
        rolloffs.append(rolloff_frequency)

        for index, power in enumerate(powers):
            frequency = frequencies[index]
            if frequency < 250:
                low_energy += power
            elif frequency < 2000:
                mid_energy += power
            else:
                high_energy += power

    total_band_energy = max(low_energy + mid_energy + high_energy, 1e-9)
    mel_means, _ = _column_stats(spectrogram)
    mel_total = max(sum(mel_means), 1e-9)
    mel_distribution = [
        _safe_round(sum(mel_means[start:start + 8]) / mel_total, 4)
        for start in range(0, min(len(mel_means), MEL_BANDS), 8)
    ]

    tempo_bpm = _estimate_tempo_bpm(rms_values, sample_rate)
    energy = _mean(rms_values)
    energy_stability = 1 - min(_std(rms_values) / max(energy, 1e-9), 1)
    brightness = min(_mean(centroids) / nyquist, 1)
    percussive_strength = min(_mean([abs(value) for value in _delta_means(spectrogram)]) * 12, 1)

    return {
        "version": FEATURE_VERSION,
        "decoder": decoder,
        "sampleRate": int(sample_rate),
        "sampleCount": len(samples),
        "frameCount": len(frames),
        "embeddingDim": EMBEDDING_DIM,
        "durationSecondsAnalyzed": _safe_round(len(samples) / sample_rate, 2),
        "rmsEnergy": _safe_round(energy, 5),
        "dynamicRange": _safe_round(max(rms_values) - min(rms_values), 5),
        "zeroCrossingRate": _safe_round(_mean(zcr_values), 5),
        "spectralCentroidHz": _safe_round(_mean(centroids), 2),
        "spectralBandwidthHz": _safe_round(_mean(bandwidths), 2),
        "spectralRolloffHz": _safe_round(_mean(rolloffs), 2),
        "tempoBpm": tempo_bpm,
        "brightness": _safe_round(brightness, 4),
        "rhythmStrength": _safe_round(percussive_strength, 4),
        "energyStability": _safe_round(energy_stability, 4),
        "lowEnergyRatio": _safe_round(low_energy / total_band_energy, 4),
        "midEnergyRatio": _safe_round(mid_energy / total_band_energy, 4),
        "highEnergyRatio": _safe_round(high_energy / total_band_energy, 4),
        "melBandDistribution": mel_distribution,
        "analysisTags": _analysis_tags(energy, brightness, tempo_bpm, percussive_strength),
    }


def _analysis_tags(energy, brightness, tempo_bpm, rhythm_strength):
    tags = []
    if energy >= 0.35:
        tags.append("高能量")
    elif energy <= 0.08:
        tags.append("低能量")
    else:
        tags.append("中等能量")

    if tempo_bpm >= 140:
        tags.append("快节奏")
    elif tempo_bpm and tempo_bpm <= 85:
        tags.append("慢节奏")

    if brightness >= 0.45:
        tags.append("明亮音色")
    elif brightness <= 0.18:
        tags.append("温暖低频")

    if rhythm_strength >= 0.45:
        tags.append("节奏突出")
    return tags[:4]


def embedding_from_audio_bytes(audio_bytes, file_path=""):
    vector, _analysis = embedding_and_analysis_from_audio_bytes(audio_bytes, file_path=file_path)
    return vector


def embedding_and_analysis_from_audio_bytes(audio_bytes, file_path=""):
    samples, sample_rate, decoder = _load_samples(file_path, audio_bytes)
    spectrogram = _log_mel_spectrogram(samples, sample_rate)
    if not spectrogram:
        return [], {}

    means, stds = _column_stats(spectrogram)
    vector = []
    vector.extend(means)
    vector.extend(stds)
    vector.extend(_delta_means(spectrogram))
    vector.extend(_conv_stats(spectrogram))
    vector.extend(_pooled_grid(spectrogram))
    vector = _normalize_embedding(_resize_vector(vector))
    analysis = audio_analysis_from_samples(samples, sample_rate, spectrogram, decoder=decoder)
    return vector, analysis


def _delete_song_file(song):
    if not song.file_url:
        return
    file_name = song.file_url.name
    if file_name and default_storage.exists(file_name):
        default_storage.delete(file_name)
    song.file_url = ""
    song.save(update_fields=["file_url", "updated_at"])


def _mark_feature(feature, status, error_message=""):
    feature.feature_status = status
    feature.error_message = error_message
    feature.extracted_at = timezone.now()
    feature.save(update_fields=["feature_status", "error_message", "extracted_at", "updated_at"])


def extract_song_content_feature(song, delete_source_after_extract=False, force=False):
    feature, _ = SongFeature.objects.get_or_create(song=song)
    if (
        not force
        and feature.feature_status == SongFeature.STATUS_READY
        and isinstance(feature.embedding_vector, list)
        and feature.embedding_vector
    ):
        if delete_source_after_extract:
            _delete_song_file(song)
        return feature.embedding_vector

    if not song.file_url:
        _mark_feature(feature, SongFeature.STATUS_SKIPPED, "暂无可分析的本地音频文件")
        return []

    try:
        file_path = song.file_url.path
    except (NotImplementedError, ValueError):
        file_path = ""

    try:
        with song.file_url.open("rb") as audio_file:
            audio_bytes = audio_file.read(MAX_AUDIO_BYTES)
        vector, analysis = embedding_and_analysis_from_audio_bytes(audio_bytes, file_path=file_path)
    except Exception as exc:
        _mark_feature(feature, SongFeature.STATUS_FAILED, str(exc))
        return []

    if not vector:
        _mark_feature(feature, SongFeature.STATUS_FAILED, "音频特征提取结果为空")
        return []

    feature.embedding_vector = vector
    feature.analysis_data = analysis
    feature.mel_spectrogram_path = FEATURE_VERSION
    feature.feature_status = SongFeature.STATUS_READY
    feature.error_message = ""
    feature.extracted_at = timezone.now()
    feature.save(update_fields=[
        "embedding_vector",
        "analysis_data",
        "mel_spectrogram_path",
        "feature_status",
        "error_message",
        "extracted_at",
        "updated_at",
    ])

    if delete_source_after_extract:
        _delete_song_file(song)

    return vector


def get_song_content_vector(song, allow_extract=False):
    feature = getattr(song, "feature", None)
    if feature is None:
        feature = SongFeature.objects.filter(song=song).first()

    if (
        feature
        and feature.feature_status == SongFeature.STATUS_READY
        and isinstance(feature.embedding_vector, list)
        and feature.embedding_vector
    ):
        return feature.embedding_vector

    if allow_extract and song.file_url:
        return extract_song_content_feature(song, delete_source_after_extract=False)

    return []


def _ready_feature_rows(excluded_song_ids=None):
    excluded_song_ids = set(excluded_song_ids or ())
    return (
        SongFeature.objects.filter(
            feature_status=SongFeature.STATUS_READY,
            embedding_vector__isnull=False,
            song__is_active=True,
        )
        .exclude(song_id__in=excluded_song_ids)
        .select_related("song")
    )


def content_similarity_scores_for_song(song, allow_extract=False):
    target_vector = get_song_content_vector(song, allow_extract=allow_extract)
    if not target_vector:
        return {}

    scores = {}
    for feature in _ready_feature_rows(excluded_song_ids={song.id}):
        score = cosine_similarity(target_vector, feature.embedding_vector or [])
        if score > 0:
            scores[feature.song_id] = score
    return scores


def _add_weight(weights, song_id, score):
    score = float(score or 0)
    if score > 0 and song_id:
        weights[song_id] += score


def _user_song_weights(user):
    weights = defaultdict(float)
    behavior_scores = (
        UserBehavior.objects.filter(user=user)
        .values("song_id")
        .annotate(total_score=Sum("score"))
        .iterator()
    )
    for row in behavior_scores:
        _add_weight(weights, row["song_id"], row["total_score"])

    for song_id in UserLikeSong.objects.filter(user=user).values_list("song_id", flat=True):
        _add_weight(weights, song_id, 5)

    playlist_songs = (
        PlaylistSong.objects.filter(
            playlist__user=user,
            playlist__source_type=Playlist.SOURCE_SYSTEM,
        )
        .values_list("song_id", flat=True)
        .iterator()
    )
    for song_id in playlist_songs:
        _add_weight(weights, song_id, 2)

    return dict(weights)


def content_profile_scores_for_user(user, excluded_song_ids=None):
    if not user or not getattr(user, "is_authenticated", False):
        return {}

    excluded_song_ids = set(excluded_song_ids or ())
    weights = _user_song_weights(user)
    if not weights:
        return {}

    source_features = _ready_feature_rows().filter(song_id__in=weights.keys())
    profile = []
    total_weight = 0.0
    for feature in source_features:
        vector = feature.embedding_vector or []
        if not vector:
            continue
        weight = weights.get(feature.song_id, 0)
        if not profile:
            profile = [0.0] * len(vector)
        for index, value in enumerate(vector[:len(profile)]):
            profile[index] += float(value) * weight
        total_weight += weight

    if not profile or total_weight <= 0:
        return {}

    profile = [value / total_weight for value in profile]
    scores = {}
    for feature in _ready_feature_rows(excluded_song_ids=excluded_song_ids):
        score = cosine_similarity(profile, feature.embedding_vector or [])
        if score > 0:
            scores[feature.song_id] = score
    return scores
