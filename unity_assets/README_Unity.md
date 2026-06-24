# Unity Integration Guide — Pose Extractor

## 개요
이 가이드는 Python `pose_extractor` 파이프라인에서 추출한 MediaPipe 포즈 데이터를
Unity에서 3D 휴머노이드 캐릭터에 직접 적용하는 방법을 설명합니다.

MediaPipe의 3D 월드 좌표(World Landmarks)를 기반으로 
캐릭터의 뼈대(Bone) 방향을 계산하여 회전시키는 방식(간단한 포워드 IK)을 사용합니다.

---

## 지원 데이터 형식

### MediaPipe 형식 (`output/json/*.json`)
- 33개 관절의 2D 정규화 좌표 + **3D 월드 좌표(미터 단위)** + 관절 각도
- `extract_pose.py`에서 추출된 JSON을そのまま 사용합니다. (변환 필요 없음)

---

## 빠른 시작 (Quick Start)

### Step 1: 스크립트 복사
`unity_assets/Scripts/` 폴더의 C# 파일 3개를 Unity 프로젝트의
`Assets/Scripts/` 폴더에 복사합니다:

```
unity_assets/Scripts/
├── SMPLPoseLoader.cs         ← JSON 데이터 로더
├── MediaPipeAnimator.cs      ← 3D 좌표 기반 관절 회전 적용기
└── PosePlaybackController.cs ← 재생 컨트롤러
```

### Step 2: JSON 데이터 배치
추출된 JSON 파일을 Unity 프로젝트의 `Assets/StreamingAssets/` 폴더에 넣습니다:

```
Assets/StreamingAssets/
└── bench-press.json          ← 파이프라인에서 생성된 파일 복사
```

### Step 3: 씬 구성

1. **Humanoid 캐릭터 임포트**
   - 3D 모델을 Import하고 Rig > Animation Type을 **Humanoid**로 설정
   - Configure에서 뼈(Hips, Spine, 팔, 다리 등)가 올바르게 매핑되었는지 확인
   - **중요:** 캐릭터 모델이 Scene에 배치될 때 표준 T-Pose 상태여야 방향 계산이 정확합니다.

2. **컴포넌트 추가** (캐릭터 오브젝트에)
   - `SMPLPoseLoader` 컴포넌트 추가
     - `Json File Path`에 파일명 입력 (예: `bench-press.json`)
   - `MediaPipeAnimator` 컴포넌트 추가
     - `Pose Loader` → 위 SMPLPoseLoader 연결
     - `Target Animator` → 캐릭터의 Animator 연결
   - `PosePlaybackController` 컴포넌트 추가
     - `Pose Loader` → SMPLPoseLoader 연결
     - `Pose Animator` → MediaPipeAnimator 연결

3. **Play!**
   - Play 버튼을 누르면 캐릭터가 영상의 움직임을 따라합니다.
   - Space키로 재생/일시정지
   - ←→ 화살표로 프레임 이동

---

## 작동 원리 및 좌표계 변환

MediaPipe의 3D 랜드마크는 골반(Hips)을 원점으로 하는 미터(meter) 단위 좌표계입니다.
- **MediaPipe:** X (오른쪽), Y (아래쪽), Z (앞쪽)
- **Unity:** X (오른쪽), Y (위쪽), Z (앞쪽)

`MediaPipeAnimator` 스크립트는 이 좌표를 Unity에 맞게 Y, Z축을 반전시키고,
T-Pose를 기준으로 각 뼈(Bone)가 향해야 할 3D 방향 벡터(Direction Vector)를 계산하여 `Quaternion.FromToRotation`으로 회전시킵니다.

---

## Inspector 설정 참고

### MediaPipeAnimator 설정
| 프로퍼티 | 설명 | 기본값 |
|---------|------|--------|
| Translation Scale | 위치 이동 스케일 (점프나 스쿼트 시 몸 전체의 이동폭 조절) | 1.0 |
| Enable Smoothing | 프레임 간 보간 활성화 (떨림 방지) | true |
| Smoothing Factor | 보간 속도 (낮을수록 부드럽지만 반응이 느려짐) | 0.5 |

### PosePlaybackController 설정
| 프로퍼티 | 설명 | 기본값 |
|---------|------|--------|
| Auto Play | 시작 시 자동 재생 | false |
| Loop | 반복 재생 | true |
| Playback Speed | 재생 속도 (0.1x ~ 4x) | 1.0 |

---

## 키보드 단축키 (PosePlaybackController)

| 키 | 기능 |
|----|------|
| Space | 재생 / 일시정지 |
| ← | 이전 프레임 |
| → | 다음 프레임 |
| Home | 처음으로 |
