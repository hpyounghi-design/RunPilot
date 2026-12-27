"""Analyze a local recording. Does not load the Windows mouse controller."""
import argparse
from collections import Counter
import json
import time

import cv2 as cv
import numpy as np

from pilot import Brain


def replay(filename, limit=None):
    cap = cv.VideoCapture(filename)
    try:
        fps = cap.get(cv.CAP_PROP_FPS)
        if not cap.isOpened() or not 0 < fps < 1000:
            raise ValueError("Cannot read video or frame rate")
        brain = Brain()
        times = []
        counts = Counter()
        detections = Counter()
        i = 0
        while limit is None or i < limit:
            ok, image = cap.read()
            if not ok:
                break
            height, width = image.shape[:2]
            size = round(height * 740 / 1080)
            if size > width:
                raise ValueError("Expected an uncropped landscape game recording")
            x = (width - size) // 2
            frame = cv.resize(image[:, x:x + size], (740, 1080))
            start = time.perf_counter()
            result = brain.step(frame, i / fps)
            times.append((time.perf_counter() - start) * 1000)
            counts[result.mode] += 1
            if result.p:
                detections.update({o.kind for o in result.obs})
            i += 1
        if not times:
            raise ValueError("No frames decoded")
        return dict(frames=i, modes=counts, detected_frames=detections,
                    median_ms=round(float(np.median(times)), 2))
    finally:
        cap.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video")
    parser.add_argument("--limit", type=int, help="Maximum number of frames to read")
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.video, args.limit), indent=2))
    except ValueError as exc:
        parser.error(str(exc))
