
import cv2
import numpy as np

from skimage.metrics import structural_similarity

FRAME_SIZE = (256, 256)
FRAME_COUNT = 12

PHASH_WEIGHT = 0.4
HISTOGRAM_WEIGHT = 0.3
SSIM_WEIGHT = 0.3


def prepare_image(image):

    if image is None or image.size == 0:
        raise ValueError("Invalid image")

    return cv2.resize(image, FRAME_SIZE)


def perceptual_hash(image):

    gray = cv2.cvtColor(
        image, cv2.COLOR_BGR2GRAY
    )

    gray = cv2.resize(
        gray, (32, 32)
    ).astype(np.float32)

    dct = cv2.dct(gray)[:8, :8].flatten()

    bits = dct > np.median(dct[1:])
    bits[0] = False

    return bits


def phash_similarity(image1, image2):

    hash1 = perceptual_hash(image1)
    hash2 = perceptual_hash(image2)

    distance = np.count_nonzero(
        hash1[1:] != hash2[1:]
    )

    return float(1 - distance / 63)


def color_histogram(image):

    hsv = cv2.cvtColor(
        image, cv2.COLOR_BGR2HSV
    )

    histogram = cv2.calcHist(
        [hsv],
        [0, 1, 2],
        None,
        [16, 8, 8],
        [0, 180, 0, 256, 0, 256]
    )

    return cv2.normalize(
        histogram,
        None,
        alpha=1,
        norm_type=cv2.NORM_L1
    )


def histogram_similarity(image1, image2):

    hist1 = color_histogram(image1)
    hist2 = color_histogram(image2)

    distance = cv2.compareHist(
        hist1,
        hist2,
        cv2.HISTCMP_BHATTACHARYYA
    )

    return float(np.clip(1 - distance, 0, 1))


def structural_score(image1, image2):

    gray1 = cv2.cvtColor(
        image1, cv2.COLOR_BGR2GRAY
    )

    gray2 = cv2.cvtColor(
        image2, cv2.COLOR_BGR2GRAY
    )

    score = structural_similarity(
        gray1,
        gray2,
        data_range=255
    )

    return float(np.clip(score, 0, 1))


def compare_images(image1, image2):

    image1 = prepare_image(image1)
    image2 = prepare_image(image2)

    p = phash_similarity(image1, image2)
    h = histogram_similarity(image1, image2)
    s = structural_score(image1, image2)

    visual = (
        PHASH_WEIGHT * p
        + HISTOGRAM_WEIGHT * h
        + SSIM_WEIGHT * s
    )

    return {
        "phash": round(p * 100, 2),
        "histogram": round(h * 100, 2),
        "ssim": round(s * 100, 2),
        "visual_score": round(visual * 100, 2)
    }


def extract_frames(video_path, count=FRAME_COUNT):

    cap = cv2.VideoCapture(str(video_path))
    frames = []

    try:

        if not cap.isOpened():
            raise ValueError("Cannot open video")

        total = int(
            cap.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        if total <= 0:
            raise ValueError("Invalid frame count")

        positions = np.linspace(
            0,
            total - 1,
            min(count, total),
            dtype=int
        )

        for position in positions:

            cap.set(
                cv2.CAP_PROP_POS_FRAMES,
                int(position)
            )

            ok, frame = cap.read()

            if ok:
                frames.append(
                    prepare_image(frame)
                )

    finally:
        cap.release()

    if not frames:
        raise ValueError("No frames extracted")

    return frames


def compare_thumbnail(original_frames, thumbnail):

    if not original_frames:
        raise ValueError("Original frames missing")

    scores = []

    for index, frame in enumerate(original_frames):

        result = compare_images(
            frame, thumbnail
        )

        result["frame_index"] = index

        scores.append(result)

    best = max(
        scores,
        key=lambda x: x["visual_score"]
    )

    return best


def compare_videos(original_path, candidate_path):

    original_frames = extract_frames(
        original_path
    )

    candidate_frames = extract_frames(
        candidate_path
    )

    matches = []

    for frame in candidate_frames:

        result = compare_thumbnail(
            original_frames,
            frame
        )

        matches.append(result)

    values = [
        item["visual_score"]
        for item in matches
    ]

    return {
        "original_frames": len(original_frames),
        "candidate_frames": len(candidate_frames),
        "best_score": round(max(values), 2),
        "average_score": round(
            float(np.mean(values)), 2
        ),
        "frame_scores": values
    }


def hybrid_score(text_score, visual_score=None):

    if visual_score is None:
        return round(float(text_score), 2)

    return round(
        0.3 * text_score
        + 0.7 * visual_score,
        2
    )
