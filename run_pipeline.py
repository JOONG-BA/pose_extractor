"""
=============================================================================
run_pipeline.py — 포즈 추출 → HTML 시각화 통합 파이프라인
=============================================================================

이 스크립트 하나로 전체 파이프라인을 실행합니다:
  1) videos/ 폴더의 동영상에서 관절 좌표 추출 (extract_pose.py)
  2) 추출된 JSON으로 HTML 시각화 파일 생성 (generate_viewer.py)

사용법:
  python run_pipeline.py
  python run_pipeline.py --input_dir ./my_videos --no-filter
  python run_pipeline.py --input_dir ./videos --model_complexity 1
"""

import os
import sys
import time
import argparse
import webbrowser

# 같은 디렉토리의 모듈 임포트
from extract_pose import PoseExtractor, find_video_files, save_json
from generate_viewer import generate_html_viewer


def main():
    parser = argparse.ArgumentParser(
        description="운동 동영상 → 포즈 추출 → 웹 시각화 통합 파이프라인",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
사용 예시:
  python run_pipeline.py
  python run_pipeline.py --input_dir ./my_videos
  python run_pipeline.py --no-filter --model_complexity 1
  python run_pipeline.py --open-browser
        """,
    )
    # ─── 입출력 경로 ───
    parser.add_argument("--input_dir", type=str, default="./videos",
                        help="입력 동영상 폴더 (기본값: ./videos)")
    parser.add_argument("--output_dir", type=str, default="./output",
                        help="출력 루트 폴더 (기본값: ./output)")

    # --- MediaPipe Settings ---
    parser.add_argument("--model_path", type=str, default="./pose_landmarker_heavy.task",
                        help="Path to MediaPipe .task model file")
    parser.add_argument("--min_detection_confidence", type=float, default=0.5,
                        help="Min detection confidence (default: 0.5)")
    parser.add_argument("--min_tracking_confidence", type=float, default=0.5,
                        help="Min tracking confidence (default: 0.5)")

    # ─── 필터 설정 ───
    parser.add_argument("--no-filter", action="store_true",
                        help="One Euro Filter 비활성화")
    parser.add_argument("--filter_min_cutoff", type=float, default=1.0,
                        help="필터 min_cutoff (기본값: 1.0)")
    parser.add_argument("--filter_beta", type=float, default=0.5,
                        help="필터 beta (기본값: 0.5)")

    # ─── 기타 ───
    parser.add_argument("--open-browser", action="store_true",
                        help="완료 후 생성된 HTML을 브라우저에서 자동으로 열기")

    args = parser.parse_args()

    # 출력 경로 구성
    json_dir = os.path.join(args.output_dir, "json")
    html_dir = os.path.join(args.output_dir, "html")

    # ─── 입력 폴더 확인 ───
    if not os.path.isdir(args.input_dir):
        print(f"[오류] 입력 폴더가 존재하지 않습니다: {args.input_dir}")
        print(f"  '{args.input_dir}' 폴더를 생성하고 동영상 파일을 넣어주세요.")
        sys.exit(1)

    # ─── 동영상 파일 검색 ───
    video_files = find_video_files(args.input_dir)
    if not video_files:
        print(f"[오류] 동영상 파일을 찾을 수 없습니다: {args.input_dir}")
        print("  지원 형식: mp4, avi, mov, mkv, webm")
        sys.exit(1)

    # --- Pipeline Start ---
    print()
    print("+" + "=" * 58 + "+")
    print("|   Pose Extractor - Pipeline                             |")
    print("+" + "=" * 58 + "+")
    print(f"|  Input Dir  : {os.path.abspath(args.input_dir):<43}|")
    print(f"|  JSON Output: {os.path.abspath(json_dir):<43}|")
    print(f"|  HTML Output: {os.path.abspath(html_dir):<43}|")
    print(f"|  Videos     : {len(video_files):<43}|")
    print(f"|  Model      : {os.path.basename(args.model_path):<43}|")
    print(f"|  Filter     : {'OFF' if args.no_filter else 'ON':<43}|")
    print("+" + "=" * 58 + "+")
    print()

    total_start = time.time()

    # =============================================================
    # [STEP 1] Pose Extraction
    # =============================================================
    print("-" * 60)
    print("  [STEP 1] Pose Extraction (MediaPipe Pose)")
    print("-" * 60)

    extractor = PoseExtractor(
        model_path=args.model_path,
        min_detection_confidence=args.min_detection_confidence,
        min_tracking_confidence=args.min_tracking_confidence,
        enable_filter=not args.no_filter,
        filter_min_cutoff=args.filter_min_cutoff,
        filter_beta=args.filter_beta,
    )

    json_files = []
    for i, video_path in enumerate(video_files, 1):
        video_name = os.path.basename(video_path)
        print(f"\n[{i}/{len(video_files)}] 처리 중: {video_name}")
        print("-" * 50)

        result = extractor.extract_from_video(video_path)
        if not result:
            print(f"  [건너뜀] 추출 실패")
            continue

        output_path = os.path.join(json_dir, result["video_name"] + ".json")
        save_json(result, output_path)
        json_files.append(output_path)

    if not json_files:
        print("\n[오류] 추출된 데이터가 없습니다. 파이프라인을 종료합니다.")
        sys.exit(1)

    # =============================================================
    # [STEP 2] HTML Viewer Generation
    # =============================================================
    print("\n" + "-" * 60)
    print("  [STEP 2] HTML Viewer Generation")
    print("-" * 60)

    html_files = []
    for i, json_path in enumerate(json_files, 1):
        filename = os.path.basename(json_path)
        print(f"\n[{i}/{len(json_files)}] 변환 중: {filename}")
        html_path = generate_html_viewer(json_path, html_dir)
        html_files.append(html_path)

    # =============================================================
    # [STEP 3] MP4 Video Generation
    # =============================================================
    print("\n" + "-" * 60)
    print("  [STEP 3] MP4 Video Generation")
    print("-" * 60)
    
    mp4_dir = os.path.join(args.output_dir, "mp4")
    os.makedirs(mp4_dir, exist_ok=True)
    import generate_video
    
    mp4_files = []
    for i, json_path in enumerate(json_files, 1):
        filename = os.path.basename(json_path)
        base_name = os.path.splitext(filename)[0]
        output_path = os.path.join(mp4_dir, f"{base_name}_skeleton.mp4")
        
        print(f"[{i}/{len(json_files)}] MP4 렌더링 중: {base_name}.mp4")
        generate_video.generate_mp4_from_json(json_path, output_path)
        mp4_files.append(output_path)

    total_elapsed = time.time() - total_start

    # =============================================================
    # Final Summary
    # =============================================================
    print("\n")
    print("+" + "=" * 58 + "+")
    print("|   Pipeline Complete!                                     |")
    print("+" + "=" * 58 + "+")
    for hp in html_files:
        name = os.path.basename(hp)
        print(f"|  -> {name:<53}|")
    print("+" + "=" * 58 + "+")
    print(f"|  Total Time: {total_elapsed:.1f}s{' ' * (43 - len(f'{total_elapsed:.1f}s'))}|")
    print("+" + "=" * 58 + "+")
    print()
    print("  JSON: " + os.path.abspath(json_dir))
    print("  HTML: " + os.path.abspath(html_dir))
    print()
    print("  Open the HTML file in a browser to view the skeleton animation!")

    # Auto-open browser (optional)
    if args.open_browser and html_files:
        print("\n  Opening browser...")
        for hp in html_files:
            webbrowser.open("file://" + os.path.abspath(hp))


if __name__ == "__main__":
    main()
