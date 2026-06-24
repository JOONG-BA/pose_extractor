import os
import sys
import json
import glob
import argparse
import time
import cv2
import numpy as np

# MediaPipe Skeleton Connections
SKELETON_CONNECTIONS = [
    # Face
    (0, 1), (1, 2), (2, 3), (3, 7),
    (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10),
    # Torso
    (11, 12), (11, 23), (12, 24), (23, 24),
    # Arms
    (11, 13), (13, 15), (15, 17), (15, 19), (15, 21), (17, 19),
    (12, 14), (14, 16), (16, 18), (16, 20), (16, 22), (18, 20),
    # Legs
    (23, 25), (25, 27), (27, 29), (27, 31), (29, 31),
    (24, 26), (26, 28), (28, 30), (28, 32), (30, 32)
]

def get_joint_color(idx: int) -> tuple:
    """Return BGR color based on joint index (Left, Right, Center)"""
    if idx == 0:
        return (167, 234, 255) # Center (Nose) - Yellowish
    elif idx % 2 == 1:
        return (255, 185, 116) # Left (Odd indices) - Blueish
    else:
        return (117, 118, 255) # Right (Even indices) - Reddish

def draw_skeleton(frame_bg, landmarks, width, height, mirror=False):
    """Draw the skeleton on the given background image"""
    
    # 1. Convert to pixel coordinates
    pixel_lms = {}
    for lm in landmarks:
        idx = lm["id"]
        x = lm["x"] * width
        y = lm["y"] * height
        if mirror:
            x = width - x
        pixel_lms[idx] = (int(x), int(y))

    # 2. Draw Bones
    bone_color = (200, 200, 200) # Light gray
    for connection in SKELETON_CONNECTIONS:
        idx1, idx2 = connection
        if idx1 in pixel_lms and idx2 in pixel_lms:
            pt1 = pixel_lms[idx1]
            pt2 = pixel_lms[idx2]
            cv2.line(frame_bg, pt1, pt2, bone_color, 2, cv2.LINE_AA)

    # 3. Draw Joints
    for idx, pt in pixel_lms.items():
        color = get_joint_color(idx)
        cv2.circle(frame_bg, pt, 4, color, -1, cv2.LINE_AA)
        
    return frame_bg

def generate_mp4_from_json(json_path: str, output_path: str, bg_color=(13, 8, 8)):
    """Read a JSON file and render a skeleton MP4 video"""
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    fps = data.get("fps", 30.0)
    width = data.get("width", 1280)
    height = data.get("height", 720)
    frames = data.get("frames", [])
    
    # Prepare Video Writer
    fourcc = cv2.VideoWriter_fourcc(*'mp4v') # mp4v is universally supported in OpenCV
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    total_frames = len(frames)
    
    for i, frame_data in enumerate(frames):
        # Create a blank background
        frame_img = np.full((height, width, 3), bg_color, dtype=np.uint8)
        
        # Grid lines (optional, for aesthetics)
        grid_step = 50
        grid_color = (20, 20, 20)
        for x in range(grid_step, width, grid_step):
            cv2.line(frame_img, (x, 0), (x, height), grid_color, 1)
        for y in range(grid_step, height, grid_step):
            cv2.line(frame_img, (0, y), (width, y), grid_color, 1)
            
        landmarks = frame_data.get("landmarks", [])
        
        if landmarks:
            # Mirror the skeleton horizontally as done in the HTML viewer by default
            frame_img = draw_skeleton(frame_img, landmarks, width, height, mirror=True)
        else:
            # No pose detected
            cv2.putText(frame_img, "No Pose Detected", (width//2 - 100, height//2), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (107, 107, 255), 2, cv2.LINE_AA)
        
        out.write(frame_img)
        
    out.release()
    
    file_size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"  Saved MP4: {output_path} ({file_size_mb:.2f}MB, {total_frames} frames)")

def main():
    parser = argparse.ArgumentParser(description="Render JSON skeleton data to MP4 video")
    parser.add_argument("--input_dir", type=str, default="./output/json", help="Input JSON folder path")
    parser.add_argument("--output_dir", type=str, default="./output/mp4", help="Output MP4 folder path")
    args = parser.parse_args()

    if not os.path.isdir(args.input_dir):
        print(f"[ERROR] Input folder not found: {args.input_dir}")
        sys.exit(1)

    os.makedirs(args.output_dir, exist_ok=True)
    json_files = glob.glob(os.path.join(args.input_dir, "*.json"))

    if not json_files:
        print(f"[ERROR] No JSON files found in {args.input_dir}")
        sys.exit(1)

    print("=" * 60)
    print(f"  Pose Extractor - MP4 Video Generator")
    print(f"  Input JSON Dir : {os.path.abspath(args.input_dir)}")
    print(f"  Output MP4 Dir : {os.path.abspath(args.output_dir)}")
    print(f"  Files          : {len(json_files)}")
    print("=" * 60)

    start_time = time.time()

    for i, json_path in enumerate(json_files, 1):
        filename = os.path.basename(json_path)
        base_name = os.path.splitext(filename)[0]
        output_path = os.path.join(args.output_dir, f"{base_name}_skeleton.mp4")
        
        print(f"[{i}/{len(json_files)}] Rendering: {base_name}.mp4")
        generate_mp4_from_json(json_path, output_path)

    elapsed = time.time() - start_time
    print(f"\n  Total Rendering Time: {elapsed:.1f}s")
    print("=" * 60)

if __name__ == "__main__":
    main()
