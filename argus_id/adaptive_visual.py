
import cv2
import numpy as np

from visual_search import compare_images


def extract_raw_frames(video_path, count=12):

    cap = cv2.VideoCapture(str(video_path))
    frames = []

    try:
        total = int(
            cap.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        if total <= 0:
            raise ValueError("Invalid video")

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

            success, frame = cap.read()

            if success:
                frames.append(frame)

    finally:
        cap.release()

    if not frames:
        raise ValueError("No frames extracted")

    return frames


def center_crop(image, ratio):

    h, w = image.shape[:2]

    current_ratio = w / h

    if current_ratio > ratio:

        new_w = max(1, int(h * ratio))
        x = (w - new_w) // 2

        return image[:, x:x + new_w]

    new_h = max(1, int(w / ratio))
    y = (h - new_h) // 2

    return image[y:y + new_h, :]


def zoom_crop(image, scale):

    h, w = image.shape[:2]

    new_h = max(1, int(h * scale))
    new_w = max(1, int(w * scale))

    y = (h - new_h) // 2
    x = (w - new_w) // 2

    return image[
        y:y + new_h,
        x:x + new_w
    ]


def generate_variants(image):

    square = center_crop(image, 1.0)

    variants = {
        "full": image,
        "square": square,
        "portrait": center_crop(image, 9 / 16),
        "landscape": center_crop(image, 16 / 9)
    }

    for scale in [0.85, 0.70, 0.55, 0.40]:

        variants[f"square_zoom_{scale}"] = (
            zoom_crop(square, scale)
        )

    return variants


def adaptive_compare(frames, thumbnail):

    thumbnail_variants = generate_variants(
        thumbnail
    )

    best = None
    comparisons = 0

    for index, frame in enumerate(frames):

        frame_variants = generate_variants(
            frame
        )

        for frame_name, frame_image in (
            frame_variants.items()
        ):

            for thumb_name, thumb_image in (
                thumbnail_variants.items()
            ):

                result = compare_images(
                    frame_image,
                    thumb_image
                )

                comparisons += 1

                result = {
                    **result,
                    "frame_index": index,
                    "frame_transform": frame_name,
                    "thumbnail_transform": thumb_name
                }

                if (
                    best is None
                    or result["visual_score"]
                    > best["visual_score"]
                ):
                    best = result

    if best is None:
        raise ValueError("No comparisons performed")

    best["comparisons"] = comparisons

    return best


def adaptive_compare_fast(frames, thumbnail):

    variants = generate_variants(thumbnail)

    best = None
    comparisons = 0

    for index, frame in enumerate(frames):

        for name, image in variants.items():

            result = compare_images(
                frame,
                image
            )

            comparisons += 1

            result = {
                **result,
                "frame_index": index,
                "frame_transform": "full",
                "thumbnail_transform": name
            }

            if (
                best is None
                or result["visual_score"]
                > best["visual_score"]
            ):
                best = result

    if best is None:
        raise ValueError("No comparisons performed")

    best["comparisons"] = comparisons

    return best
