"""
=============================================================================
generate_viewer.py — 스켈레톤 좌표 데이터를 웹 브라우저에서 시각화하는
                     독립형 HTML 파일 생성 스크립트
=============================================================================

이 스크립트는 extract_pose.py가 출력한 JSON 파일을 읽어,
JSON 데이터가 내장된 단일 HTML 파일을 생성합니다.
생성된 HTML은 외부 의존성 없이 브라우저에서 바로 열어 스켈레톤 애니메이션을
재생/일시정지하고, 프레임 슬라이더로 특정 시점을 확인할 수 있습니다.

사용법:
  python generate_viewer.py --input_dir ./output/json --output_dir ./output/html
"""

import os
import sys
import json
import glob
import argparse


# =============================================================================
# HTML 템플릿 — 스켈레톤 시각화 뷰어
# =============================================================================
# 이 템플릿은 바닐라 JS + HTML5 Canvas로 구현되며,
# {POSE_DATA_JSON} 플레이스홀더가 실제 JSON 데이터로 치환됩니다.

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Pose Viewer — {VIDEO_NAME}</title>
<style>
/* ============================================= */
/* 다크 테마 기반 모던 UI 스타일                  */
/* ============================================= */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

:root {
  --bg-primary: #0a0a0f;
  --bg-secondary: #12121a;
  --bg-card: #1a1a28;
  --bg-card-hover: #222236;
  --accent-primary: #6c5ce7;
  --accent-secondary: #a29bfe;
  --accent-glow: rgba(108, 92, 231, 0.3);
  --text-primary: #e8e8f0;
  --text-secondary: #8888a0;
  --text-muted: #55556a;
  --border-color: rgba(255, 255, 255, 0.06);
  --success: #00cec9;
  --warning: #fdcb6e;
  --danger: #ff6b6b;
  --joint-left: #74b9ff;
  --joint-right: #ff7675;
  --joint-center: #ffeaa7;
  --bone-color: rgba(255, 255, 255, 0.7);
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  background: var(--bg-primary);
  color: var(--text-primary);
  min-height: 100vh;
  overflow-x: hidden;
}

/* 배경 그라디언트 애니메이션 */
body::before {
  content: '';
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background:
    radial-gradient(ellipse at 20% 50%, rgba(108, 92, 231, 0.08) 0%, transparent 50%),
    radial-gradient(ellipse at 80% 20%, rgba(0, 206, 201, 0.05) 0%, transparent 50%),
    radial-gradient(ellipse at 50% 80%, rgba(253, 203, 110, 0.04) 0%, transparent 50%);
  pointer-events: none;
  z-index: 0;
}

/* 메인 컨테이너 */
.app-container {
  position: relative;
  z-index: 1;
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}

/* 헤더 */
.header {
  text-align: center;
  margin-bottom: 28px;
}

.header h1 {
  font-size: 1.6rem;
  font-weight: 700;
  background: linear-gradient(135deg, var(--accent-secondary), var(--success));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  margin-bottom: 4px;
}

.header .subtitle {
  font-size: 0.85rem;
  color: var(--text-secondary);
  font-weight: 400;
}

/* 캔버스 카드 */
.canvas-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  padding: 20px;
  margin-bottom: 20px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
  position: relative;
  overflow: hidden;
}

.canvas-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--accent-primary), var(--success), var(--accent-secondary));
}

.canvas-wrapper {
  display: flex;
  justify-content: center;
  background: #08080d;
  border-radius: 10px;
  overflow: hidden;
  position: relative;
}

canvas {
  display: block;
  max-width: 100%;
  height: auto;
}

/* 프레임 정보 오버레이 */
.frame-info-overlay {
  position: absolute;
  top: 12px;
  left: 12px;
  background: rgba(0, 0, 0, 0.7);
  backdrop-filter: blur(10px);
  border-radius: 8px;
  padding: 8px 14px;
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--text-primary);
  pointer-events: none;
  border: 1px solid rgba(255,255,255,0.08);
}

.frame-info-overlay .label {
  color: var(--text-secondary);
  margin-right: 4px;
}

.frame-info-overlay .value {
  color: var(--accent-secondary);
  font-variant-numeric: tabular-nums;
}

/* 컨트롤 패널 */
.controls-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  padding: 20px 24px;
  margin-bottom: 20px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
}

/* 프레임 슬라이더 */
.slider-row {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 18px;
}

.slider-row label {
  font-size: 0.78rem;
  font-weight: 500;
  color: var(--text-secondary);
  white-space: nowrap;
  min-width: 40px;
}

.slider-row input[type="range"] {
  flex: 1;
  -webkit-appearance: none;
  appearance: none;
  height: 6px;
  background: var(--bg-secondary);
  border-radius: 3px;
  outline: none;
  cursor: pointer;
}

.slider-row input[type="range"]::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--accent-primary);
  box-shadow: 0 0 10px var(--accent-glow);
  cursor: grab;
  transition: transform 0.15s;
}

.slider-row input[type="range"]::-webkit-slider-thumb:hover {
  transform: scale(1.2);
}

.slider-row input[type="range"]::-moz-range-thumb {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--accent-primary);
  border: none;
  box-shadow: 0 0 10px var(--accent-glow);
  cursor: grab;
}

.frame-display {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--accent-secondary);
  font-variant-numeric: tabular-nums;
  min-width: 90px;
  text-align: right;
}

/* 버튼 행 */
.button-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px 20px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background: var(--bg-secondary);
  color: var(--text-primary);
  font-family: inherit;
  font-size: 0.82rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  user-select: none;
}

.btn:hover {
  background: var(--bg-card-hover);
  border-color: var(--accent-primary);
  box-shadow: 0 0 12px var(--accent-glow);
}

.btn:active {
  transform: scale(0.97);
}

.btn-primary {
  background: var(--accent-primary);
  border-color: var(--accent-primary);
  color: #fff;
  min-width: 100px;
}

.btn-primary:hover {
  background: #7c6cf0;
  border-color: #7c6cf0;
}

.btn .icon {
  font-size: 1.1em;
}

/* 속도 선택기 */
.speed-group {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
  background: var(--bg-secondary);
  border-radius: 8px;
  padding: 3px;
  border: 1px solid var(--border-color);
}

.speed-btn {
  padding: 6px 12px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 0.75rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.speed-btn:hover {
  color: var(--text-primary);
}

.speed-btn.active {
  background: var(--accent-primary);
  color: #fff;
  box-shadow: 0 2px 8px var(--accent-glow);
}

/* 정보 패널 */
.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 12px;
  margin-bottom: 20px;
}

.info-item {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 14px 16px;
  text-align: center;
}

.info-item .info-label {
  font-size: 0.7rem;
  font-weight: 500;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 4px;
}

.info-item .info-value {
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--text-primary);
}

/* 뷰 옵션 체크박스 */
.view-options {
  display: flex;
  gap: 16px;
  align-items: center;
  margin-left: 10px;
}

.view-options label {
  font-size: 0.78rem;
  color: var(--text-secondary);
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 5px;
  transition: color 0.2s;
}

.view-options label:hover {
  color: var(--text-primary);
}

.view-options input[type="checkbox"] {
  accent-color: var(--accent-primary);
  width: 14px;
  height: 14px;
}

/* 분석 패널 */
.analysis-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  padding: 20px 24px;
  margin-bottom: 20px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
}

.analysis-card h3 {
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--success);
  margin-bottom: 14px;
}

.analysis-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.analysis-stat-item {
  background: var(--bg-secondary);
  border-radius: 8px;
  padding: 10px;
  text-align: center;
}

.analysis-stat-item .label {
  font-size: 0.7rem;
  color: var(--text-muted);
  display: block;
  margin-bottom: 4px;
}

.analysis-stat-item .value {
  font-size: 1rem;
  font-weight: 700;
  color: var(--accent-secondary);
}

.rep-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.rep-btn {
  background: rgba(108, 92, 231, 0.1);
  border: 1px solid var(--accent-primary);
  color: var(--text-primary);
  padding: 6px 12px;
  border-radius: 20px;
  font-size: 0.75rem;
  cursor: pointer;
  transition: all 0.2s;
}

.rep-btn:hover {
  background: var(--accent-primary);
  color: white;
}

/* 좌표 테이블 */
.coords-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  padding: 20px 24px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
}

.coords-card h3 {
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 14px;
}

.coords-table-wrapper {
  max-height: 300px;
  overflow-y: auto;
  border-radius: 8px;
}

.coords-table-wrapper::-webkit-scrollbar {
  width: 6px;
}

.coords-table-wrapper::-webkit-scrollbar-track {
  background: var(--bg-secondary);
}

.coords-table-wrapper::-webkit-scrollbar-thumb {
  background: var(--accent-primary);
  border-radius: 3px;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.75rem;
}

th {
  position: sticky;
  top: 0;
  background: var(--bg-secondary);
  color: var(--text-secondary);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  padding: 10px 12px;
  text-align: left;
  border-bottom: 1px solid var(--border-color);
}

td {
  padding: 7px 12px;
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}

tr:hover td {
  background: rgba(108, 92, 231, 0.06);
}

.vis-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 0.7rem;
  font-weight: 600;
}

.vis-high { background: rgba(0, 206, 201, 0.15); color: var(--success); }
.vis-mid  { background: rgba(253, 203, 110, 0.15); color: var(--warning); }
.vis-low  { background: rgba(255, 107, 107, 0.15); color: var(--danger); }

/* 반응형 */
@media (max-width: 768px) {
  .app-container { padding: 12px; }
  .button-row { justify-content: center; }
  .speed-group { margin-left: 0; margin-top: 8px; }
  .info-grid { grid-template-columns: repeat(2, 1fr); }
}
</style>
</head>
<body>

<div class="app-container">
  <!-- 헤더 -->
  <div class="header">
    <h1>🦴 Skeleton Pose Viewer</h1>
    <div class="subtitle">{VIDEO_NAME} — MediaPipe Pose 33 Landmarks</div>
  </div>

  <!-- 영상 정보 -->
  <div class="info-grid">
    <div class="info-item">
      <div class="info-label">영상 이름</div>
      <div class="info-value" id="infoName" style="font-size:0.85rem;">{VIDEO_NAME}</div>
    </div>
    <div class="info-item">
      <div class="info-label">해상도</div>
      <div class="info-value" id="infoRes">—</div>
    </div>
    <div class="info-item">
      <div class="info-label">FPS</div>
      <div class="info-value" id="infoFps">—</div>
    </div>
    <div class="info-item">
      <div class="info-label">총 프레임</div>
      <div class="info-value" id="infoFrames">—</div>
    </div>
    <div class="info-item">
      <div class="info-label">필터</div>
      <div class="info-value" id="infoFilter">—</div>
    </div>
  </div>

    <!-- Analysis Info -->
    <div class="analysis-card" id="analysisCard" style="display: none;">
      <h3>⚡ 지능형 운동 분석 결과</h3>
      <div class="analysis-stats">
        <div class="analysis-stat-item">
          <span class="label">운동 종류</span>
          <span class="value" id="analysisType">-</span>
        </div>
        <div class="analysis-stat-item">
          <span class="label">총 횟수</span>
          <span class="value" id="analysisReps">-</span>
        </div>
        <div class="analysis-stat-item">
          <span class="label">주요 관절</span>
          <span class="value" id="analysisJoint">-</span>
        </div>
      </div>
      <div class="rep-buttons" id="repButtons"></div>
    </div>

  <!-- 캔버스 -->
  <div class="canvas-card">
    <div class="canvas-wrapper">
      <canvas id="skeletonCanvas" width="800" height="600"></canvas>
      <div class="frame-info-overlay">
        <span class="label">Frame</span>
        <span class="value" id="overlayFrame">0 / 0</span>
      </div>
    </div>
  </div>

  <!-- 컨트롤 -->
  <div class="controls-card">
    <div class="slider-row">
      <label for="frameSlider">프레임</label>
      <input type="range" id="frameSlider" min="0" max="0" value="0">
      <span class="frame-display" id="frameDisplay">0 / 0</span>
    </div>
    <div class="button-row">
      <button class="btn btn-primary" id="btnPlayPause">
        <span class="icon">▶</span>
        <span id="btnPlayText">재생</span>
      </button>
      <button class="btn" id="btnPrevFrame"><span class="icon">⏮</span> 이전</button>
      <button class="btn" id="btnNextFrame">다음 <span class="icon">⏭</span></button>
      <button class="btn" id="btnReset"><span class="icon">⟲</span> 처음</button>

      <div class="view-options">
        <label><input type="checkbox" id="chkJoints" checked> 관절점</label>
        <label><input type="checkbox" id="chkBones" checked> 뼈대선</label>
        <label><input type="checkbox" id="chkLabels"> 이름표</label>
        <label><input type="checkbox" id="chkMirror"> 좌우반전</label>
        <label><input type="checkbox" id="chkHideFace" checked> 얼굴 간소화</label>
      </div>

      <div class="speed-group">
        <button class="speed-btn" data-speed="0.25">0.25x</button>
        <button class="speed-btn" data-speed="0.5">0.5x</button>
        <button class="speed-btn active" data-speed="1">1x</button>
        <button class="speed-btn" data-speed="1.5">1.5x</button>
        <button class="speed-btn" data-speed="2">2x</button>
      </div>
    </div>
  </div>

  <!-- 좌표 테이블 -->
  <div class="coords-card">
    <h3>📍 현재 프레임 관절 좌표</h3>
    <div class="coords-table-wrapper">
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>관절 이름</th>
            <th>X</th>
            <th>Y</th>
            <th>Z (깊이)</th>
            <th>Visibility</th>
          </tr>
        </thead>
        <tbody id="coordsBody"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
// =====================================================================
// 포즈 데이터 (빌드 시 JSON 데이터로 치환됨)
// =====================================================================
const POSE_DATA = {POSE_DATA_JSON};

// =====================================================================
// MediaPipe Pose 33개 관절의 뼈대 연결 정의
// 각 연결은 [시작 관절 ID, 끝 관절 ID] 쌍
// =====================================================================
const SKELETON_CONNECTIONS = [
  // Face
  [0, 1], [1, 2], [2, 3], [3, 7],
  [0, 4], [4, 5], [5, 6], [6, 8],
  [9, 10],
  // Upper Body
  [11, 12],
  [11, 13], [13, 15],
  [12, 14], [14, 16],
  // Hands
  [15, 17], [15, 19], [15, 21], [17, 19],
  [16, 18], [16, 20], [16, 22], [18, 20],
  // Torso
  [11, 23], [12, 24], [23, 24],
  // Lower Body
  [23, 25], [25, 27],
  [24, 26], [26, 28],
  // Feet
  [27, 29], [29, 31], [27, 31],
  [28, 30], [30, 32], [28, 32],
];

// Face landmark IDs (0~10) for hide/simplify option
const FACE_IDS = new Set([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);

// Body-only connections (exclude face-only connections)
const BODY_CONNECTIONS = SKELETON_CONNECTIONS.filter(
  ([a, b]) => !(FACE_IDS.has(a) && FACE_IDS.has(b))
);

// 관절 색상 분류: 왼쪽(파랑), 오른쪽(빨강), 중앙(노랑)
const JOINT_SIDE = {};
[1,2,3,7,9, 11,13,15,17,19,21, 23,25,27,29,31].forEach(i => JOINT_SIDE[i] = 'left');
[4,5,6,8,10, 12,14,16,18,20,22, 24,26,28,30,32].forEach(i => JOINT_SIDE[i] = 'right');
[0].forEach(i => JOINT_SIDE[i] = 'center');

// 뼈대 색상: 왼쪽(파랑 계열), 오른쪽(빨강 계열), 중앙/연결(회색)
function getBoneColor(id1, id2) {
  const s1 = JOINT_SIDE[id1], s2 = JOINT_SIDE[id2];
  if (s1 === 'left' && s2 === 'left') return 'rgba(116, 185, 255, 0.8)';
  if (s1 === 'right' && s2 === 'right') return 'rgba(255, 118, 117, 0.8)';
  return 'rgba(255, 255, 255, 0.45)';
}

function getJointColor(id) {
  const side = JOINT_SIDE[id];
  if (side === 'left') return '#74b9ff';
  if (side === 'right') return '#ff7675';
  return '#ffeaa7';
}

// =====================================================================
// 애플리케이션 상태
// =====================================================================
const state = {
  currentFrame: 0,
  playing: false,
  speed: 1.0,
  animationId: null,
  lastTimestamp: 0,
  accumulator: 0,
  showJoints: true,
  showBones: true,
  showLabels: false,
  mirror: false,
  hideFace: true,
};

// =====================================================================
// DOM 요소 참조
// =====================================================================
const canvas = document.getElementById('skeletonCanvas');
const ctx = canvas.getContext('2d');
const frameSlider = document.getElementById('frameSlider');
const frameDisplay = document.getElementById('frameDisplay');
const overlayFrame = document.getElementById('overlayFrame');
const btnPlayPause = document.getElementById('btnPlayPause');
const btnPlayText = document.getElementById('btnPlayText');
const btnPrevFrame = document.getElementById('btnPrevFrame');
const btnNextFrame = document.getElementById('btnNextFrame');
const btnReset = document.getElementById('btnReset');
const coordsBody = document.getElementById('coordsBody');
const chkJoints = document.getElementById('chkJoints');
const chkBones = document.getElementById('chkBones');
const chkLabels = document.getElementById('chkLabels');
const chkMirror = document.getElementById('chkMirror');
const chkHideFace = document.getElementById('chkHideFace');

// =====================================================================
// 초기화
// =====================================================================
function init() {
  const data = POSE_DATA;
  const totalFrames = data.total_frames;

  // 캔버스 크기 설정 (영상 비율 유지, 최대 800px)
  const aspectRatio = data.width / data.height;
  const maxW = 800;
  canvas.width = Math.min(data.width, maxW);
  canvas.height = Math.round(canvas.width / aspectRatio);

  // 슬라이더 범위 설정
  frameSlider.max = Math.max(0, totalFrames - 1);
  frameSlider.value = 0;

  // 영상 정보 표시
  document.getElementById('infoRes').textContent = data.width + '×' + data.height;
  document.getElementById('infoFps').textContent = data.fps;
  document.getElementById('infoFrames').textContent = totalFrames.toLocaleString();
  document.getElementById('infoFilter').textContent = data.filter_applied
    ? 'One Euro (' + data.filter_params.min_cutoff + ', ' + data.filter_params.beta + ')'
    : 'OFF';

  // Analysis Data
  if (data.analysis && data.analysis.total_reps > 0) {
    document.getElementById('analysisCard').style.display = 'block';
    document.getElementById('analysisType').textContent = data.analysis.exercise_type;
    document.getElementById('analysisReps').textContent = data.analysis.total_reps + ' 회';
    document.getElementById('analysisJoint').textContent = data.analysis.primary_joint;

    const repContainer = document.getElementById('repButtons');
    repContainer.innerHTML = '';
    data.analysis.reps.forEach(rep => {
      const btn = document.createElement('button');
      btn.className = 'rep-btn';
      btn.textContent = `Rep ${rep.rep_id} (최대점)`;
      btn.onclick = () => {
        stopPlay();
        goToFrame(rep.peak_frame);
      };
      repContainer.appendChild(btn);
    });
  }

  // 이벤트 바인딩
  bindEvents();

  // 첫 프레임 렌더링
  renderFrame(0);
  updateFrameDisplay(0);
}

// =====================================================================
// 이벤트 바인딩
// =====================================================================
function bindEvents() {
  // 재생/일시정지
  btnPlayPause.addEventListener('click', togglePlay);

  // 프레임 이동
  btnPrevFrame.addEventListener('click', () => goToFrame(state.currentFrame - 1));
  btnNextFrame.addEventListener('click', () => goToFrame(state.currentFrame + 1));
  btnReset.addEventListener('click', () => { stopPlay(); goToFrame(0); });

  // 슬라이더
  frameSlider.addEventListener('input', (e) => {
    goToFrame(parseInt(e.target.value));
  });

  // 속도 버튼
  document.querySelectorAll('.speed-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      state.speed = parseFloat(btn.dataset.speed);
      document.querySelectorAll('.speed-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
    });
  });

  // View options
  chkJoints.addEventListener('change', (e) => { state.showJoints = e.target.checked; renderFrame(state.currentFrame); });
  chkBones.addEventListener('change', (e) => { state.showBones = e.target.checked; renderFrame(state.currentFrame); });
  chkLabels.addEventListener('change', (e) => { state.showLabels = e.target.checked; renderFrame(state.currentFrame); });
  chkMirror.addEventListener('change', (e) => { state.mirror = e.target.checked; renderFrame(state.currentFrame); });
  chkHideFace.addEventListener('change', (e) => { state.hideFace = e.target.checked; renderFrame(state.currentFrame); });

  // 키보드 단축키
  document.addEventListener('keydown', (e) => {
    if (e.code === 'Space') { e.preventDefault(); togglePlay(); }
    if (e.code === 'ArrowLeft') goToFrame(state.currentFrame - 1);
    if (e.code === 'ArrowRight') goToFrame(state.currentFrame + 1);
    if (e.code === 'Home') { stopPlay(); goToFrame(0); }
    if (e.code === 'End') { stopPlay(); goToFrame(POSE_DATA.total_frames - 1); }
  });
}

// =====================================================================
// 재생 컨트롤
// =====================================================================
function togglePlay() {
  if (state.playing) {
    stopPlay();
  } else {
    startPlay();
  }
}

function startPlay() {
  if (state.currentFrame >= POSE_DATA.total_frames - 1) {
    state.currentFrame = 0;
  }
  state.playing = true;
  state.lastTimestamp = 0;
  state.accumulator = 0;
  btnPlayText.textContent = '일시정지';
  btnPlayPause.querySelector('.icon').textContent = '⏸';
  state.animationId = requestAnimationFrame(animationLoop);
}

function stopPlay() {
  state.playing = false;
  btnPlayText.textContent = '재생';
  btnPlayPause.querySelector('.icon').textContent = '▶';
  if (state.animationId) {
    cancelAnimationFrame(state.animationId);
    state.animationId = null;
  }
}

function animationLoop(timestamp) {
  if (!state.playing) return;

  if (state.lastTimestamp === 0) {
    state.lastTimestamp = timestamp;
  }

  const delta = timestamp - state.lastTimestamp;
  state.lastTimestamp = timestamp;

  // FPS에 맞춰 프레임 전진 (속도 배율 적용)
  const frameInterval = 1000.0 / (POSE_DATA.fps * state.speed);
  state.accumulator += delta;

  while (state.accumulator >= frameInterval) {
    state.accumulator -= frameInterval;
    state.currentFrame++;

    if (state.currentFrame >= POSE_DATA.total_frames) {
      state.currentFrame = 0; // 루프 재생
    }
  }

  renderFrame(state.currentFrame);
  updateFrameDisplay(state.currentFrame);
  frameSlider.value = state.currentFrame;

  state.animationId = requestAnimationFrame(animationLoop);
}

function goToFrame(frameIdx) {
  frameIdx = Math.max(0, Math.min(POSE_DATA.total_frames - 1, frameIdx));
  state.currentFrame = frameIdx;
  frameSlider.value = frameIdx;
  renderFrame(frameIdx);
  updateFrameDisplay(frameIdx);
}

function updateFrameDisplay(frameIdx) {
  const text = frameIdx + ' / ' + (POSE_DATA.total_frames - 1);
  frameDisplay.textContent = text;
  overlayFrame.textContent = text;
}

// =====================================================================
// 캔버스 렌더링
// =====================================================================
function renderFrame(frameIdx) {
  const w = canvas.width;
  const h = canvas.height;

  // Clear background
  ctx.fillStyle = '#08080d';
  ctx.fillRect(0, 0, w, h);

  // Grid lines (subtle reference)
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.03)';
  ctx.lineWidth = 1;
  const gridStep = 50;
  for (let x = gridStep; x < w; x += gridStep) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
  }
  for (let y = gridStep; y < h; y += gridStep) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
  }

  // Get frame data
  const frame = POSE_DATA.frames[frameIdx];
  if (!frame || !frame.detected || frame.landmarks.length === 0) {
    ctx.fillStyle = 'rgba(255, 107, 107, 0.8)';
    ctx.font = '500 16px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('No Pose Detected', w / 2, h / 2);
    
    // Analysis Info
    const analysisCard = document.getElementById('analysisCard');
    if (analysisCard) analysisCard.style.display = 'block';

    updateCoordsTable([]);
    return;
  }

  const landmarks = frame.landmarks;

  // Convert normalized coordinates (0~1) to canvas pixels directly
  function toPixel(lm) {
    let px = lm.x * w;
    let py = lm.y * h;
    if (state.mirror) {
      px = w - px;
    }
    return { x: px, y: py, z: lm.z, v: lm.visibility };
  }

  // Determine which connections to draw
  const connections = state.hideFace ? BODY_CONNECTIONS : SKELETON_CONNECTIONS;

  // ── Draw bones ──
  if (state.showBones) {
    for (const [id1, id2] of connections) {
      const lm1 = landmarks.find(l => l.id === id1);
      const lm2 = landmarks.find(l => l.id === id2);
      if (!lm1 || !lm2) continue;

      const minVis = Math.min(lm1.visibility, lm2.visibility);
      if (minVis < 0.3) continue;

      const p1 = toPixel(lm1);
      const p2 = toPixel(lm2);

      ctx.beginPath();
      ctx.moveTo(p1.x, p1.y);
      ctx.lineTo(p2.x, p2.y);
      ctx.strokeStyle = getBoneColor(id1, id2);
      ctx.lineWidth = 3;
      ctx.globalAlpha = 0.4 + 0.6 * minVis;
      ctx.stroke();
      ctx.globalAlpha = 1.0;
    }
  }

  // ── Draw joints ──
  if (state.showJoints) {
    for (const lm of landmarks) {
      if (lm.visibility < 0.3) continue;

      const isFace = FACE_IDS.has(lm.id);

      // In hideFace mode: skip face landmarks except nose (0)
      if (state.hideFace && isFace && lm.id !== 0) continue;

      const p = toPixel(lm);
      // Face joints are smaller, body joints are larger for clarity
      const baseRadius = isFace ? 2 : 5;
      const radius = baseRadius + lm.visibility * (isFace ? 1 : 3);
      const color = getJointColor(lm.id);

      // Glow effect
      ctx.beginPath();
      ctx.arc(p.x, p.y, radius + 5, 0, Math.PI * 2);
      const glowColor = color.replace('#', '');
      const r = parseInt(glowColor.substring(0, 2), 16);
      const g = parseInt(glowColor.substring(2, 4), 16);
      const b = parseInt(glowColor.substring(4, 6), 16);
      ctx.fillStyle = `rgba(${r}, ${g}, ${b}, 0.15)`;
      ctx.fill();

      // Main dot
      ctx.beginPath();
      ctx.arc(p.x, p.y, radius, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.globalAlpha = 0.5 + 0.5 * lm.visibility;
      ctx.fill();
      ctx.globalAlpha = 1.0;

      // White border for major joints
      if (!isFace) {
        ctx.beginPath();
        ctx.arc(p.x, p.y, radius, 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(255,255,255,0.3)';
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      // Labels
      if (state.showLabels && !isFace) {
        ctx.font = '500 10px Inter, sans-serif';
        ctx.fillStyle = 'rgba(255, 255, 255, 0.8)';
        ctx.textAlign = 'left';
        const shortName = lm.name.replace('left_', 'L.').replace('right_', 'R.');
        ctx.fillText(shortName, p.x + radius + 4, p.y - 3);
      }
    }
  }

  // Update coordinate table
  updateCoordsTable(landmarks);
}

// =====================================================================
// 좌표 테이블 업데이트
// =====================================================================
function updateCoordsTable(landmarks) {
  if (!landmarks || landmarks.length === 0) {
    coordsBody.innerHTML = '<tr><td colspan="6" style="text-align:center; color:var(--text-muted)">데이터 없음</td></tr>';
    return;
  }

  let html = '';
  for (const lm of landmarks) {
    const vis = lm.visibility;
    let visCls = 'vis-low', visText = '낮음';
    if (vis >= 0.8) { visCls = 'vis-high'; visText = '높음'; }
    else if (vis >= 0.5) { visCls = 'vis-mid'; visText = '보통'; }

    html += '<tr>' +
      '<td>' + lm.id + '</td>' +
      '<td>' + lm.name + '</td>' +
      '<td>' + lm.x.toFixed(4) + '</td>' +
      '<td>' + lm.y.toFixed(4) + '</td>' +
      '<td>' + lm.z.toFixed(4) + '</td>' +
      '<td><span class="vis-badge ' + visCls + '">' + vis.toFixed(2) + ' (' + visText + ')</span></td>' +
      '</tr>';
  }
  coordsBody.innerHTML = html;
}

// =====================================================================
// 앱 시작
// =====================================================================
document.addEventListener('DOMContentLoaded', init);
</script>

</body>
</html>
"""


# =============================================================================
# HTML 생성 함수
# =============================================================================

def generate_html_viewer(json_path: str, output_dir: str) -> str:
    """
    JSON 파일을 읽어 독립형 HTML 뷰어 파일을 생성합니다.

    Args:
        json_path  : 입력 JSON 파일 경로
        output_dir : HTML 출력 디렉토리

    Returns:
        str: 생성된 HTML 파일의 경로
    """
    # JSON 데이터 로드
    with open(json_path, "r", encoding="utf-8") as f:
        pose_data = json.load(f)

    video_name = pose_data.get("video_name", "Unknown")

    # JSON 데이터를 문자열로 직렬화 (HTML에 내장)
    json_str = json.dumps(pose_data, ensure_ascii=False)

    # 템플릿에 데이터 삽입
    html_content = HTML_TEMPLATE.replace("{POSE_DATA_JSON}", json_str)
    html_content = html_content.replace("{VIDEO_NAME}", video_name)

    # HTML 파일 저장
    os.makedirs(output_dir, exist_ok=True)
    output_filename = video_name + "_viewer.html"
    output_path = os.path.join(output_dir, output_filename)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    file_size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"  HTML 생성 완료: {output_path} ({file_size_mb:.2f}MB)")

    return output_path


def main():
    """메인 함수 — CLI 인자 파싱 및 HTML 뷰어 생성"""
    parser = argparse.ArgumentParser(
        description="스켈레톤 좌표 JSON → 웹 시각화 HTML 생성기",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
사용 예시:
  python generate_viewer.py --input_dir ./output/json --output_dir ./output/html
  python generate_viewer.py --input_file ./output/json/squat.json --output_dir ./output/html
        """,
    )
    parser.add_argument("--input_dir", type=str, default="./output/json",
                        help="JSON 파일이 있는 폴더 경로 (기본값: ./output/json)")
    parser.add_argument("--input_file", type=str, default=None,
                        help="단일 JSON 파일 경로 (지정 시 input_dir 무시)")
    parser.add_argument("--output_dir", type=str, default="./output/html",
                        help="HTML 출력 폴더 경로 (기본값: ./output/html)")

    args = parser.parse_args()

    # 처리할 JSON 파일 목록 구성
    json_files = []
    if args.input_file:
        if not os.path.isfile(args.input_file):
            print(f"[오류] 파일을 찾을 수 없습니다: {args.input_file}")
            sys.exit(1)
        json_files = [args.input_file]
    else:
        if not os.path.isdir(args.input_dir):
            print(f"[오류] 폴더를 찾을 수 없습니다: {args.input_dir}")
            sys.exit(1)
        json_files = sorted(glob.glob(os.path.join(args.input_dir, "*.json")))

    if not json_files:
        print(f"[오류] JSON 파일이 없습니다: {args.input_dir}")
        sys.exit(1)

    print("=" * 60)
    print("  Pose Viewer — HTML 시각화 파일 생성기")
    print(f"  입력     : {len(json_files)}개 JSON 파일")
    print(f"  출력 폴더: {os.path.abspath(args.output_dir)}")
    print("=" * 60)

    generated = []
    for i, json_path in enumerate(json_files, 1):
        filename = os.path.basename(json_path)
        print(f"\n[{i}/{len(json_files)}] 처리 중: {filename}")
        html_path = generate_html_viewer(json_path, args.output_dir)
        generated.append(html_path)

    print("\n" + "=" * 60)
    print("  생성 완료!")
    print("=" * 60)
    for path in generated:
        print(f"  ✓ {path}")
    print(f"\n  브라우저에서 HTML 파일을 열어 스켈레톤을 확인하세요!")
    print("=" * 60)


if __name__ == "__main__":
    main()
