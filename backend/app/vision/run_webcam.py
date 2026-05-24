from __future__ import annotations

import argparse
import os

from .video_pipeline import PipelineConfig, VideoFacePipeline


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="DefenseMood AI: webcam demo for unified video face pipeline")
    p.add_argument("--camera", type=int, default=int(os.getenv("WEBCAM_INDEX", "0")), help="Webcam index (default: env WEBCAM_INDEX or 0)")
    p.add_argument("--known", type=str, default=os.getenv("KNOWN_FACES_JSON", ""), help="Path to known_faces.json (default: env KNOWN_FACES_JSON or data/known_faces.json)")
    p.add_argument("--faceid-every", type=int, default=15, help="Run FaceID once per N frames for unknown tracks")
    p.add_argument("--max-miss", type=int, default=15, help="Max consecutive misses before track removal")
    p.add_argument("--iou", type=float, default=0.2, help="IoU threshold for matching detections to tracks")
    p.add_argument("--no-draw", action="store_true", help="Disable drawing (benchmark mode)")
    return p


def main(argv: list[str] | None = None) -> None:
    try:
        import cv2  # type: ignore
    except Exception as e:
        raise SystemExit(f"OpenCV is required for webcam demo: {e}")

    args = _build_parser().parse_args(argv)

    if args.known:
        os.environ["KNOWN_FACES_JSON"] = str(args.known)

    cam_idx = int(args.camera)
    cap = cv2.VideoCapture(cam_idx)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open webcam index={cam_idx}")

    cfg = PipelineConfig(
        faceid_every_n_frames=int(args.faceid_every),
        iou_threshold=float(args.iou),
        max_miss=int(args.max_miss),
        draw=not bool(args.no_draw),
    )
    pipe = VideoFacePipeline(cfg=cfg)

    win = "DefenseMood AI | Video Pipeline"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        out, _tracks = pipe.process_frame_bgr(frame)
        cv2.imshow(win, out)

        key = cv2.waitKey(1) & 0xFF
        if key in (27, ord("q")):
            break
        if key in (ord("r"),):
            pipe.reload_known()

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

