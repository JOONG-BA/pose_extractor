# Pose Extractor

운동 동영상에서 MediaPipe PoseLandmarker를 이용해 33개 관절의 3D 좌표를 추출하고,
웹 브라우저 기반 스켈레톤 뷰어(HTML)와 스켈레톤 영상(MP4)을 자동 생성하는 파이프라인입니다.
추출된 데이터를 Unity 휴머노이드 캐릭터에 적용하는 스크립트도 포함되어 있습니다.

---

## 주요 기능

- MediaPipe PoseLandmarker를 이용한 33개 관절 3D 좌표 추출
- One Euro Filter 기반 좌표 안정화 (떨림 방지)
- 관절 각도 자동 계산 (어깨, 팔꿈치, 무릎 등)
- 독립형 HTML 스켈레톤 뷰어 생성 (외부 의존성 없음)
- 스켈레톤 MP4 영상 렌더링
- Unity 휴머노이드 캐릭터 연동 스크립트

---

## 프로젝트 구조

```
pose_extractor/
├── run_pipeline.py          # 통합 파이프라인 (추출 -> HTML -> MP4)
├── extract_pose.py          # 포즈 추출 모듈
├── generate_viewer.py       # HTML 스켈레톤 뷰어 생성
├── generate_video.py        # MP4 스켈레톤 영상 생성
├── requirements.txt         # Python 의존성
├── unity_assets/            # Unity 연동 스크립트
│   ├── README_Unity.md      # Unity 연동 가이드
│   └── Scripts/
│       ├── SMPLPoseLoader.cs
│       ├── MediaPipeAnimator.cs
│       └── PosePlaybackController.cs
├── videos/                  # 입력 동영상 폴더 (git 미포함)
├── output/                  # 출력 폴더 (git 미포함)
│   ├── json/                #   추출된 관절 좌표 JSON
│   ├── html/                #   스켈레톤 뷰어 HTML
│   └── mp4/                 #   스켈레톤 영상
└── pose_landmarker_heavy.task  # MediaPipe 모델 (git 미포함)
```

---

## 요구사항

- Python 3.9 이상
- MediaPipe PoseLandmarker 모델 파일 (`pose_landmarker_heavy.task`)

### MediaPipe 모델 다운로드

모델 파일은 용량 문제로 저장소에 포함되어 있지 않습니다.
아래 링크에서 다운로드하여 프로젝트 루트에 배치하세요.

```
https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task
```

---

## 설치

```bash
git clone https://github.com/JOONG-BA/pose_extractor.git
cd pose_extractor
pip install -r requirements.txt
```

---

## 사용법

### 1. 동영상 준비

`videos/` 폴더를 만들고 분석할 운동 동영상 파일을 넣습니다.
지원 형식: mp4, avi, mov, mkv, webm

```bash
mkdir videos
# 동영상 파일을 videos/ 폴더에 복사
```

### 2. 통합 파이프라인 실행

```bash
python run_pipeline.py
```

실행하면 다음 단계가 순서대로 진행됩니다:

1. `videos/` 폴더의 동영상에서 관절 좌표 추출
2. 추출된 JSON으로 HTML 스켈레톤 뷰어 생성
3. 스켈레톤 MP4 영상 렌더링

### 3. 결과 확인

- `output/json/` : 관절 좌표 JSON 파일
- `output/html/` : 브라우저에서 열 수 있는 스켈레톤 뷰어
- `output/mp4/`  : 스켈레톤 애니메이션 영상

HTML 파일을 브라우저에서 열면 재생/일시정지, 프레임 이동, 속도 조절 등이 가능합니다.

---

## 파이프라인 옵션

```
python run_pipeline.py [옵션]

옵션:
  --input_dir DIR          입력 동영상 폴더 (기본값: ./videos)
  --output_dir DIR         출력 루트 폴더 (기본값: ./output)
  --model_path PATH        MediaPipe .task 모델 파일 경로
  --no-filter              One Euro Filter 비활성화
  --filter_min_cutoff N    필터 min_cutoff (기본값: 1.0)
  --filter_beta N          필터 beta (기본값: 0.5)
  --open-browser           완료 후 HTML을 브라우저에서 자동으로 열기
```

### 실행 예시

```bash
# 기본 실행
python run_pipeline.py

# 다른 폴더의 동영상 사용
python run_pipeline.py --input_dir ./my_videos

# 필터 없이 실행
python run_pipeline.py --no-filter

# 완료 후 브라우저에서 결과 열기
python run_pipeline.py --open-browser
```

---

## 개별 스크립트 실행

파이프라인 대신 개별 단계를 실행할 수도 있습니다.

### 포즈 추출만

```bash
python extract_pose.py --input_dir ./videos --output_dir ./output/json
```

### HTML 뷰어 생성만

```bash
python generate_viewer.py --input_dir ./output/json --output_dir ./output/html
```

### MP4 영상 생성만

```bash
python generate_video.py --input_dir ./output/json --output_dir ./output/mp4
```

---

## Unity 연동

추출된 JSON 데이터를 Unity의 휴머노이드 캐릭터에 적용할 수 있습니다.
자세한 설정 방법은 [unity_assets/README_Unity.md](unity_assets/README_Unity.md)를 참고하세요.

### 구성 요약

1. `unity_assets/Scripts/` 폴더의 C# 파일 3개를 Unity 프로젝트의 `Assets/Scripts/`에 복사
2. 추출된 JSON 파일을 `Assets/StreamingAssets/`에 배치
3. 캐릭터 오브젝트에 `SMPLPoseLoader`, `MediaPipeAnimator`, `PosePlaybackController` 컴포넌트 추가
4. Play

---

## 출력 JSON 형식

```json
{
  "video_name": "bench-press",
  "width": 1920,
  "height": 1080,
  "fps": 30.0,
  "total_frames": 900,
  "frames": [
    {
      "frame_index": 0,
      "landmarks": [
        {
          "id": 0,
          "name": "nose",
          "x": 0.52,
          "y": 0.31,
          "z": -0.15,
          "visibility": 0.99,
          "world_x": 0.012,
          "world_y": -0.534,
          "world_z": 0.021
        }
      ],
      "angles": {
        "left_elbow": 92.3,
        "right_elbow": 88.7
      }
    }
  ]
}
```

---

## 라이선스

이 프로젝트에서 사용하는 MediaPipe는 Apache License 2.0을 따릅니다.
