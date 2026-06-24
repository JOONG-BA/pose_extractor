"""
=============================================================================
extract_pose.py - MediaPipe PoseLandmarker based exercise video
                  joint coordinate extraction script
=============================================================================

This script reads MP4 videos from a specified folder and extracts
33 body joint 3D coordinates per frame using MediaPipe PoseLandmarker
(Tasks API, v0.10.35+).

Key features:
  - Extracts (x, y, z, visibility) for 33 joints
  - One Euro Filter for coordinate stabilization (anti-jittering)
  - Saves results in clean JSON format

Usage:
  python extract_pose.py --input_dir ./videos --output_dir ./output/json
  python extract_pose.py --input_dir ./videos --output_dir ./output/json --no-filter
"""

import os
import sys
import json
import glob
import math
import time
import argparse
import collections
import scipy.signal
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import mediapipe as mp

# =============================================================================
# MediaPipe Pose 33 Joint ID <-> Body Part Name Mapping
# =============================================================================
# MediaPipe PoseLandmarker outputs 33 landmarks representing key body points.
# Each landmark has normalized (x, y) in [0,1] range relative to image dimensions,
# z representing depth, and visibility score.

LANDMARK_NAMES: Dict[int, str] = {
    0:  "nose",               # Nose
    1:  "left_eye_inner",     # Left eye inner corner
    2:  "left_eye",           # Left eye
    3:  "left_eye_outer",     # Left eye outer corner
    4:  "right_eye_inner",    # Right eye inner corner
    5:  "right_eye",          # Right eye
    6:  "right_eye_outer",    # Right eye outer corner
    7:  "left_ear",           # Left ear
    8:  "right_ear",          # Right ear
    9:  "mouth_left",         # Mouth left
    10: "mouth_right",        # Mouth right
    11: "left_shoulder",      # Left shoulder
    12: "right_shoulder",     # Right shoulder
    13: "left_elbow",         # Left elbow
    14: "right_elbow",        # Right elbow
    15: "left_wrist",         # Left wrist
    16: "right_wrist",        # Right wrist
    17: "left_pinky",         # Left pinky finger
    18: "right_pinky",        # Right pinky finger
    19: "left_index",         # Left index finger
    20: "right_index",        # Right index finger
    21: "left_thumb",         # Left thumb
    22: "right_thumb",        # Right thumb
    23: "left_hip",           # Left hip
    24: "right_hip",          # Right hip
    25: "left_knee",          # Left knee
    26: "right_knee",         # Right knee
    27: "left_ankle",         # Left ankle
    28: "right_ankle",        # Right ankle
    29: "left_heel",          # Left heel
    30: "right_heel",         # Right heel
    31: "left_foot_index",    # Left foot index (toe)
    32: "right_foot_index",   # Right foot index (toe)
}


# =============================================================================
# One Euro Filter Implementation - Anti-jittering for coordinate smoothing
# =============================================================================
# Reference: "1 Euro Filter: A Simple Speed-based Low-pass Filter for Noisy Input"
#            (Gery Casiez et al., CHI 2012)
#
# Core principle:
#   - Strong smoothing (low cutoff) when stationary to remove noise
#   - Weak smoothing (high cutoff) during fast movement to minimize lag
#   - beta parameter controls speed sensitivity

class LowPassFilter:
    """First-order low-pass filter (Exponential Smoothing)"""

    def __init__(self, alpha: float = 1.0):
        self._alpha = alpha      # Smoothing factor (0~1, lower = stronger smoothing)
        self._initialized = False
        self._prev_value = 0.0

    def __call__(self, value: float, alpha: Optional[float] = None) -> float:
        if alpha is not None:
            self._alpha = alpha
        if not self._initialized:
            self._initialized = True
            self._prev_value = value
            return value
        # Exponential moving average: y[t] = alpha * x[t] + (1 - alpha) * y[t-1]
        result = self._alpha * value + (1.0 - self._alpha) * self._prev_value
        self._prev_value = result
        return result

    def has_last_value(self) -> bool:
        return self._initialized

    def last_value(self) -> float:
        return self._prev_value


class OneEuroFilter:
    """
    One Euro Filter - Adaptive low-pass filter

    Parameters:
        freq      : Data input frequency (Hz, typically video FPS)
        min_cutoff: Minimum cutoff frequency (Hz). Lower = stronger smoothing when static.
                    Default 1.0. Recommended 0.5~1.5 for exercise videos.
        beta      : Speed-based cutoff adjustment coefficient. Higher = better fast motion tracking.
                    Default 0.5. Recommended 0.3~1.0 for exercise videos.
        d_cutoff  : Derivative (speed) signal cutoff frequency. Usually fixed at 1.0.
    """

    def __init__(self, freq: float = 30.0, min_cutoff: float = 1.0,
                 beta: float = 0.5, d_cutoff: float = 1.0):
        self._freq = freq
        self._min_cutoff = min_cutoff
        self._beta = beta
        self._d_cutoff = d_cutoff
        # Separate filters for value and derivative (speed)
        self._x_filter = LowPassFilter()
        self._dx_filter = LowPassFilter()

    @staticmethod
    def _smoothing_factor(te: float, cutoff: float) -> float:
        """Calculate smoothing coefficient (alpha) for a given cutoff frequency"""
        r = 2.0 * math.pi * cutoff * te
        return r / (r + 1.0)

    def __call__(self, x: float) -> float:
        te = 1.0 / self._freq  # Sampling interval

        # 1) Estimate speed (derivative)
        if self._x_filter.has_last_value():
            dx = (x - self._x_filter.last_value()) / te
        else:
            dx = 0.0

        # 2) Low-pass filter the speed
        alpha_d = self._smoothing_factor(te, self._d_cutoff)
        dx_hat = self._dx_filter(dx, alpha_d)

        # 3) Adaptively adjust cutoff frequency based on speed magnitude
        cutoff = self._min_cutoff + self._beta * abs(dx_hat)

        # 4) Filter the original value with the adapted cutoff
        alpha = self._smoothing_factor(te, cutoff)
        return self._x_filter(x, alpha)


class PoseFilterBank:
    """
    One Euro Filter bank for 33 joints x 4 channels (x, y, z, visibility).
    Maintains independent filter instances for each coordinate channel.
    """

    def __init__(self, num_landmarks: int = 33, fps: float = 30.0,
                 min_cutoff: float = 1.0, beta: float = 0.5):
        self.filters: Dict[Tuple[int, str], OneEuroFilter] = {}
        self.num_landmarks = num_landmarks
        self.fps = fps
        self.min_cutoff = min_cutoff
        self.beta = beta

    def _get_filter(self, landmark_id: int, channel: str) -> OneEuroFilter:
        """Get or create filter instance for a specific joint ID + channel (x/y/z/v)"""
        key = (landmark_id, channel)
        if key not in self.filters:
            self.filters[key] = OneEuroFilter(
                freq=self.fps,
                min_cutoff=self.min_cutoff,
                beta=self.beta
            )
        return self.filters[key]

    def filter_landmarks(self, landmarks: List[dict]) -> List[dict]:
        """Filter one frame's landmark list and return stabilized results"""
        filtered = []
        for lm in landmarks:
            lid = lm["id"]
            filtered.append({
                "id":         lid,
                "name":       lm["name"],
                "x":          round(self._get_filter(lid, "x")(lm["x"]), 6),
                "y":          round(self._get_filter(lid, "y")(lm["y"]), 6),
                "z":          round(self._get_filter(lid, "z")(lm["z"]), 6),
                "visibility": round(self._get_filter(lid, "v")(lm["visibility"]), 4),
            })
        return filtered


# =============================================================================
# Joint Angle Calculation — for exercise analysis
# =============================================================================
# Calculates the angle at a joint formed by three points (in 3D).
# Useful for exercise form analysis (e.g., elbow angle during bench press,
# knee angle during squat).

# Key exercise angles to compute:
# Each entry: (angle_name, joint_A_id, joint_B_id(vertex), joint_C_id)
# The angle is measured at joint_B (the vertex of the angle)
EXERCISE_ANGLES = [
    # Arms
    ("left_elbow",     11, 13, 15),   # shoulder -> elbow -> wrist
    ("right_elbow",    12, 14, 16),
    ("left_shoulder",  13, 11, 23),   # elbow -> shoulder -> hip
    ("right_shoulder", 14, 12, 24),
    ("left_wrist",     13, 15, 19),   # elbow -> wrist -> index
    ("right_wrist",    14, 16, 20),
    # Legs
    ("left_knee",      23, 25, 27),   # hip -> knee -> ankle
    ("right_knee",     24, 26, 28),
    ("left_hip",       25, 23, 11),   # knee -> hip -> shoulder
    ("right_hip",      26, 24, 12),
    ("left_ankle",     25, 27, 31),   # knee -> ankle -> foot
    ("right_ankle",    26, 28, 32),
    # Torso
    ("torso_lean",     0,  11, 23),   # nose -> shoulder -> hip (approx torso angle)
]


def calculate_angle_3d(a: List[float], b: List[float], c: List[float]) -> float:
    """
    Calculate the angle at point B formed by vectors BA and BC (in 3D).
    Returns angle in degrees [0, 180].
    """
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)

    ba = a - b
    bc = c - b

    dot = np.dot(ba, bc)
    mag_ba = np.linalg.norm(ba)
    mag_bc = np.linalg.norm(bc)

    if mag_ba < 1e-8 or mag_bc < 1e-8:
        return 0.0

    cos_angle = np.clip(dot / (mag_ba * mag_bc), -1.0, 1.0)
    return round(float(np.degrees(np.arccos(cos_angle))), 1)


def compute_frame_angles(world_landmarks: List[dict]) -> List[dict]:
    """
    Compute exercise-relevant joint angles from world landmarks.
    Uses 3D world coordinates for accurate angle measurement.
    """
    if not world_landmarks or len(world_landmarks) < 33:
        return []

    # Build lookup: id -> [x, y, z]
    lm_map = {}
    for lm in world_landmarks:
        lm_map[lm["id"]] = [lm["x"], lm["y"], lm["z"]]

    angles = []
    for angle_name, id_a, id_b, id_c in EXERCISE_ANGLES:
        if id_a not in lm_map or id_b not in lm_map or id_c not in lm_map:
            continue
        angle_val = calculate_angle_3d(lm_map[id_a], lm_map[id_b], lm_map[id_c])
        angles.append({
            "name":    angle_name,
            "joint_a": id_a,
            "joint_b": id_b,  # vertex
            "joint_c": id_c,
            "angle":   angle_val,  # degrees
        })
    return angles


# =============================================================================
# Exercise Analyzer — Smart Repetition & Segmentation
# =============================================================================

class ExerciseAnalyzer:
    def __init__(self, fps: float):
        self.fps = fps

    def analyze(self, frames_data: list) -> dict:
        if not frames_data:
            return {"total_reps": 0, "exercise_type": "Unknown", "reps": []}

        # Collect angle signals over time
        angle_signals = collections.defaultdict(list)
        for frame in frames_data:
            for angle in frame.get("angles", []):
                angle_signals[angle["name"]].append(angle["angle"])
        
        variances = {name: np.var(sig) for name, sig in angle_signals.items() if len(sig) > 0}
        if not variances:
            return {"total_reps": 0, "exercise_type": "Unknown", "reps": []}
            
        # Find the most active joint (highest variance)
        primary_joint = max(variances, key=variances.get)
        
        # Heuristic for exercise type
        if "knee" in primary_joint or "hip" in primary_joint:
            exercise_type = "Squat / Deadlift (Lower Body)"
        elif "elbow" in primary_joint or "shoulder" in primary_joint:
            exercise_type = "Press / Pull (Upper Body)"
        else:
            exercise_type = "Full Body"

        signal = np.array(angle_signals[primary_joint])
        
        # Smooth signal to remove noise
        window = int(self.fps * 0.5)
        if window % 2 == 0: window += 1
        if len(signal) > window:
            try:
                smoothed = scipy.signal.savgol_filter(signal, window, 3)
            except:
                smoothed = signal
        else:
            smoothed = signal
            
        # Most exercises start extended (~180) and flex (~90). Find valleys (negative peaks).
        # We look for a minimum drop of 20 degrees.
        peaks, _ = scipy.signal.find_peaks(-smoothed, prominence=20, distance=self.fps)
        
        reps = []
        for i, peak in enumerate(peaks):
            reps.append({
                "rep_id": i + 1,
                "type": exercise_type,
                "peak_frame": int(peak),
                "peak_angle": round(float(smoothed[peak]), 1)
            })
            
        return {
            "primary_joint": primary_joint,
            "exercise_type": exercise_type,
            "total_reps": len(reps),
            "reps": reps
        }


# =============================================================================
# Pose Extraction Engine — MediaPipe Tasks API (v0.10.35+)
# =============================================================================

class PoseExtractor:
    """
    Main class for extracting joint coordinates from videos using
    MediaPipe PoseLandmarker (Tasks API).

    Parameters:
        model_path          : Path to the .task model file.
        min_detection_confidence : Minimum detection confidence. Default 0.5.
        min_tracking_confidence  : Minimum tracking confidence. Default 0.5.
        enable_filter       : Enable One Euro Filter. Default True.
        filter_min_cutoff   : Filter min_cutoff parameter. Default 1.0.
        filter_beta         : Filter beta parameter. Default 0.5.
    """

    def __init__(
        self,
        model_path: str = "pose_landmarker_heavy.task",
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        enable_filter: bool = True,
        filter_min_cutoff: float = 1.0,
        filter_beta: float = 0.5,
    ):
        self.model_path = model_path
        self.min_detection_confidence = min_detection_confidence
        self.min_tracking_confidence = min_tracking_confidence
        self.enable_filter = enable_filter
        self.filter_min_cutoff = filter_min_cutoff
        self.filter_beta = filter_beta

        # Verify model file exists
        if not os.path.isfile(self.model_path):
            print(f"[ERROR] Model file not found: {self.model_path}")
            print(f"  Download from: https://storage.googleapis.com/mediapipe-models/"
                  f"pose_landmarker/pose_landmarker_heavy/float16/latest/"
                  f"pose_landmarker_heavy.task")
            sys.exit(1)

    def extract_from_video(self, video_path: str) -> dict:
        """
        Extract pose coordinates from a single video.

        Args:
            video_path: Path to the video file

        Returns:
            dict: Extraction results (video_name, fps, width, height, total_frames, frames)
        """
        # Open video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"  [ERROR] Cannot open video: {video_path}")
            return {}

        # Extract video metadata
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        video_name = os.path.splitext(os.path.basename(video_path))[0]

        print(f"  Video: {width}x{height}, {fps:.1f}fps, {total_frames} frames")

        # Initialize One Euro Filter banks (if enabled)
        # Separate filter banks for 2D normalized and 3D world coordinates
        filter_bank_2d = None
        filter_bank_3d = None
        if self.enable_filter:
            filter_bank_2d = PoseFilterBank(
                num_landmarks=33,
                fps=fps,
                min_cutoff=self.filter_min_cutoff,
                beta=self.filter_beta,
            )
            filter_bank_3d = PoseFilterBank(
                num_landmarks=33,
                fps=fps,
                min_cutoff=self.filter_min_cutoff,
                beta=self.filter_beta,
            )
            print(f"  One Euro Filter ON (min_cutoff={self.filter_min_cutoff}, "
                  f"beta={self.filter_beta})")

        # Initialize MediaPipe PoseLandmarker (Tasks API)
        BaseOptions = mp.tasks.BaseOptions
        PoseLandmarker = mp.tasks.vision.PoseLandmarker
        PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
        VisionRunningMode = mp.tasks.vision.RunningMode

        options = PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=self.model_path),
            running_mode=VisionRunningMode.VIDEO,
            num_poses=1,                  # Single person per frame
            min_pose_detection_confidence=self.min_detection_confidence,
            min_pose_presence_confidence=self.min_detection_confidence,
            min_tracking_confidence=self.min_tracking_confidence,
            output_segmentation_masks=False,
        )

        landmarker = PoseLandmarker.create_from_options(options)

        # Per-frame coordinate extraction
        frames_data = []
        frame_id = 0
        start_time = time.time()

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Convert BGR -> RGB (MediaPipe input format)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Create MediaPipe Image object
            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb_frame
            )

            # Calculate timestamp in milliseconds
            timestamp_ms = int(frame_id * 1000.0 / fps)

            # Perform pose estimation
            results = landmarker.detect_for_video(mp_image, timestamp_ms)

            # Extract joint coordinates (2D normalized + 3D world)
            landmarks = []       # 2D normalized (for HTML viewer)
            world_landmarks = [] # 3D world in meters (for Unity / analysis)
            angles = []          # Joint angles (for exercise analysis)

            if results.pose_landmarks and len(results.pose_landmarks) > 0:
                pose_lms = results.pose_landmarks[0]

                # Get world landmarks (3D, meters, pelvis-centered)
                world_lms = None
                if (results.pose_world_landmarks and
                        len(results.pose_world_landmarks) > 0):
                    world_lms = results.pose_world_landmarks[0]

                for idx, lm in enumerate(pose_lms):
                    # 2D normalized landmarks (for HTML Canvas rendering)
                    z_screen = world_lms[idx].z if world_lms else (lm.z or 0.0)
                    landmarks.append({
                        "id":         idx,
                        "name":       LANDMARK_NAMES.get(idx, f"landmark_{idx}"),
                        "x":          round(lm.x or 0.0, 6),
                        "y":          round(lm.y or 0.0, 6),
                        "z":          round(z_screen, 6),
                        "visibility": round(lm.visibility or 0.0, 4),
                    })

                    # 3D world landmarks (meters, for Unity / 3D analysis)
                    if world_lms:
                        world_landmarks.append({
                            "id":         idx,
                            "name":       LANDMARK_NAMES.get(idx, f"landmark_{idx}"),
                            "x":          round(world_lms[idx].x or 0.0, 6),
                            "y":          round(world_lms[idx].y or 0.0, 6),
                            "z":          round(world_lms[idx].z or 0.0, 6),
                            "visibility": round(lm.visibility or 0.0, 4),
                        })

                # Apply One Euro Filter to 2D landmarks
                if filter_bank_2d is not None:
                    landmarks = filter_bank_2d.filter_landmarks(landmarks)

                # Apply One Euro Filter to 3D world landmarks
                if filter_bank_3d is not None and world_landmarks:
                    world_landmarks = filter_bank_3d.filter_landmarks(world_landmarks)

                # Compute joint angles from filtered world landmarks
                if world_landmarks:
                    angles = compute_frame_angles(world_landmarks)

            frames_data.append({
                "frame_id":        frame_id,
                "detected":        len(landmarks) > 0,
                "landmarks":       landmarks,
                "world_landmarks": world_landmarks,
                "angles":          angles,
            })

            # Progress display (every 10%)
            frame_id += 1
            if total_frames > 0 and frame_id % max(1, total_frames // 10) == 0:
                pct = frame_id / total_frames * 100
                print(f"  Progress: {pct:.0f}% ({frame_id}/{total_frames})")

        # Cleanup
        elapsed = time.time() - start_time
        landmarker.close()
        cap.release()

        print(f"  Done: {frame_id} frames processed ({elapsed:.1f}s, "
              f"{frame_id / max(elapsed, 0.001):.1f}fps)")

        # Analyze exercise
        analyzer = ExerciseAnalyzer(fps)
        analysis_result = analyzer.analyze(frames_data)
        
        print(f"  Analysis: Detected {analysis_result['total_reps']} reps of '{analysis_result['exercise_type']}' "
              f"(Primary Joint: {analysis_result['primary_joint']})")

        return {
            "video_name":   video_name,
            "source_file":  os.path.basename(video_path),
            "fps":          round(fps, 2),
            "width":        width,
            "height":       height,
            "total_frames": frame_id,
            "filter_applied": self.enable_filter,
            "filter_params": {
                "min_cutoff": self.filter_min_cutoff,
                "beta":       self.filter_beta,
            } if self.enable_filter else None,
            "analysis":     analysis_result,
            "landmark_names": LANDMARK_NAMES,
            "frames":       frames_data,
        }


def find_video_files(input_dir: str) -> List[str]:
    """
    Search for supported video files in the specified folder.
    Supported formats: mp4, avi, mov, mkv, webm
    """
    extensions = ("*.mp4", "*.avi", "*.mov", "*.mkv", "*.webm")
    video_files = []
    for ext in extensions:
        pattern = os.path.join(input_dir, ext)
        video_files.extend(glob.glob(pattern))
    # Also search uppercase extensions
    for ext in extensions:
        pattern = os.path.join(input_dir, ext.upper())
        video_files.extend(glob.glob(pattern))
    # Remove duplicates and sort
    video_files = sorted(set(video_files))
    return video_files


def save_json(data: dict, output_path: str) -> None:
    """Save extraction results to a JSON file."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    file_size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"  Saved: {output_path} ({file_size_mb:.2f}MB)")


def main():
    """Main function - CLI argument parsing and full extraction pipeline execution"""
    parser = argparse.ArgumentParser(
        description="MediaPipe PoseLandmarker based exercise video joint coordinate extractor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python extract_pose.py --input_dir ./videos --output_dir ./output/json
  python extract_pose.py --input_dir ./videos --output_dir ./output/json --no-filter
  python extract_pose.py --input_dir ./videos --filter_beta 0.3
        """,
    )
    parser.add_argument("--input_dir", type=str, default="./videos",
                        help="Input video folder path (default: ./videos)")
    parser.add_argument("--output_dir", type=str, default="./output/json",
                        help="JSON output folder path (default: ./output/json)")
    parser.add_argument("--model_path", type=str, default="./pose_landmarker_heavy.task",
                        help="Path to MediaPipe .task model file")
    parser.add_argument("--min_detection_confidence", type=float, default=0.5,
                        help="Minimum detection confidence (default: 0.5)")
    parser.add_argument("--min_tracking_confidence", type=float, default=0.5,
                        help="Minimum tracking confidence (default: 0.5)")
    parser.add_argument("--no-filter", action="store_true",
                        help="Disable One Euro Filter")
    parser.add_argument("--filter_min_cutoff", type=float, default=1.0,
                        help="Filter min_cutoff parameter (default: 1.0)")
    parser.add_argument("--filter_beta", type=float, default=0.5,
                        help="Filter beta parameter (default: 0.5)")

    args = parser.parse_args()

    # --- Verify input folder ---
    if not os.path.isdir(args.input_dir):
        print(f"[ERROR] Input folder not found: {args.input_dir}")
        sys.exit(1)

    # --- Find video files ---
    video_files = find_video_files(args.input_dir)
    if not video_files:
        print(f"[ERROR] No video files found in: {args.input_dir}")
        print("  Supported formats: mp4, avi, mov, mkv, webm")
        sys.exit(1)

    print("=" * 60)
    print(f"  Pose Extractor - MediaPipe PoseLandmarker")
    print(f"  Input Dir : {os.path.abspath(args.input_dir)}")
    print(f"  Output Dir: {os.path.abspath(args.output_dir)}")
    print(f"  Videos    : {len(video_files)}")
    print(f"  Model     : {args.model_path}")
    print(f"  Filter    : {'ON' if not args.no_filter else 'OFF'}")
    print("=" * 60)

    # --- Initialize pose extractor ---
    extractor = PoseExtractor(
        model_path=args.model_path,
        min_detection_confidence=args.min_detection_confidence,
        min_tracking_confidence=args.min_tracking_confidence,
        enable_filter=not args.no_filter,
        filter_min_cutoff=args.filter_min_cutoff,
        filter_beta=args.filter_beta,
    )

    # --- Process each video sequentially ---
    results_summary = []
    for i, video_path in enumerate(video_files, 1):
        video_name = os.path.basename(video_path)
        print(f"\n[{i}/{len(video_files)}] Processing: {video_name}")
        print("-" * 50)

        # Extract coordinates
        result = extractor.extract_from_video(video_path)
        if not result:
            print(f"  [SKIP] Extraction failed")
            continue

        # Save JSON
        output_filename = result["video_name"] + ".json"
        output_path = os.path.join(args.output_dir, output_filename)
        save_json(result, output_path)

        results_summary.append({
            "video":  video_name,
            "frames": result["total_frames"],
            "output": output_path,
        })

    # --- Final summary ---
    print("\n" + "=" * 60)
    print("  Extraction Summary")
    print("=" * 60)
    for r in results_summary:
        print(f"  > {r['video']} -> {r['frames']} frames -> {r['output']}")
    print(f"\n  Total: {len(results_summary)} videos processed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
