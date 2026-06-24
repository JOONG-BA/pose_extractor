using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Animates a Unity Humanoid using MediaPipe 3D World Landmarks.
/// </summary>
public class MediaPipeAnimator : MonoBehaviour
{
    [Header("Components")]
    public SMPLPoseLoader poseLoader;
    public Animator targetAnimator;
    
    [Header("Settings")]
    public float translationScale = 1.0f;
    public bool enableSmoothing = true;
    [Range(0.01f, 1.0f)] public float smoothingFactor = 0.5f;

    private Dictionary<HumanBodyBones, Transform> bones = new Dictionary<HumanBodyBones, Transform>();
    
    // T-Pose 상태의 초기 월드 회전값과 뼈대 방향 벡터 저장
    private Dictionary<HumanBodyBones, Quaternion> initialRotations = new Dictionary<HumanBodyBones, Quaternion>();
    private Dictionary<HumanBodyBones, Vector3> initialDirections = new Dictionary<HumanBodyBones, Vector3>();
    
    private Dictionary<HumanBodyBones, Quaternion> targetRotations = new Dictionary<HumanBodyBones, Quaternion>();
    
    private Vector3 targetPosition;
    private bool isInitialized = false;

    void Start() 
    { 
        Initialize(); 
    }

    public void Initialize()
    {
        if (targetAnimator == null) targetAnimator = GetComponent<Animator>();
        
        if (targetAnimator == null || !targetAnimator.isHuman)
        {
            Debug.LogError("[MediaPipeAnimator] Target Animator is missing or not set to Humanoid Rig.");
            return;
        }

        HumanBodyBones[] requiredBones = {
            HumanBodyBones.Hips, HumanBodyBones.Spine, HumanBodyBones.Chest,
            HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftLowerArm, HumanBodyBones.LeftHand,
            HumanBodyBones.RightUpperArm, HumanBodyBones.RightLowerArm, HumanBodyBones.RightHand,
            HumanBodyBones.LeftUpperLeg, HumanBodyBones.LeftLowerLeg, HumanBodyBones.LeftFoot,
            HumanBodyBones.RightUpperLeg, HumanBodyBones.RightLowerLeg, HumanBodyBones.RightFoot
        };

        foreach (var b in requiredBones)
        {
            Transform t = targetAnimator.GetBoneTransform(b);
            if (t != null)
            {
                bones[b] = t;
                initialRotations[b] = t.rotation;
                targetRotations[b] = t.rotation;
            }
        }

        // 각 뼈대의 초기 방향 벡터(World Direction)를 동적으로 계산 (T-Pose 종속성 제거)
        Vector3 GetDir(HumanBodyBones start, HumanBodyBones end) {
            if (bones.ContainsKey(start) && bones.ContainsKey(end))
                return (bones[end].position - bones[start].position).normalized;
            return Vector3.zero;
        }

        initialDirections[HumanBodyBones.Spine] = GetDir(HumanBodyBones.Hips, HumanBodyBones.Spine);
        if (initialDirections[HumanBodyBones.Spine] == Vector3.zero) initialDirections[HumanBodyBones.Spine] = Vector3.up;

        initialDirections[HumanBodyBones.LeftUpperArm] = GetDir(HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftLowerArm);
        initialDirections[HumanBodyBones.LeftLowerArm] = GetDir(HumanBodyBones.LeftLowerArm, HumanBodyBones.LeftHand);
        
        initialDirections[HumanBodyBones.RightUpperArm] = GetDir(HumanBodyBones.RightUpperArm, HumanBodyBones.RightLowerArm);
        initialDirections[HumanBodyBones.RightLowerArm] = GetDir(HumanBodyBones.RightLowerArm, HumanBodyBones.RightHand);

        initialDirections[HumanBodyBones.LeftUpperLeg] = GetDir(HumanBodyBones.LeftUpperLeg, HumanBodyBones.LeftLowerLeg);
        initialDirections[HumanBodyBones.LeftLowerLeg] = GetDir(HumanBodyBones.LeftLowerLeg, HumanBodyBones.LeftFoot);
        
        initialDirections[HumanBodyBones.RightUpperLeg] = GetDir(HumanBodyBones.RightUpperLeg, HumanBodyBones.RightLowerLeg);
        initialDirections[HumanBodyBones.RightLowerLeg] = GetDir(HumanBodyBones.RightLowerLeg, HumanBodyBones.RightFoot);

        targetPosition = transform.position;
        isInitialized = true;
    }

    public void ApplyFrame(int frameIndex)
    {
        if (!isInitialized || poseLoader == null || !poseLoader.IsLoaded) return;
        
        FrameData frame = poseLoader.GetFrame(frameIndex);
        if (frame == null || frame.world_landmarks == null || frame.world_landmarks.Length < 33) return;

        var lms = frame.world_landmarks;
        
        // MediaPipe -> Unity 좌표계 변환
        // MP는 Z가 Depth(카메라 기준 거리). Unity는 Z가 Forward.
        Vector3 GetPos(int idx) => new Vector3(lms[idx].x, -lms[idx].y, lms[idx].z);

        Vector3 lShoulder = GetPos(11), rShoulder = GetPos(12);
        Vector3 lElbow = GetPos(13), rElbow = GetPos(14);
        Vector3 lWrist = GetPos(15), rWrist = GetPos(16);
        Vector3 lHip = GetPos(23), rHip = GetPos(24);
        Vector3 lKnee = GetPos(25), rKnee = GetPos(26);
        Vector3 lAnkle = GetPos(27), rAnkle = GetPos(28);

        Vector3 hipsPos = (lHip + rHip) * 0.5f;
        Vector3 shouldersPos = (lShoulder + rShoulder) * 0.5f;
        Vector3 spineDir = (shouldersPos - hipsPos).normalized;

        targetPosition = hipsPos * translationScale;

        // 1. 골반(Root) 회전 계산
        Vector3 hipDir = (lHip - rHip).normalized;
        Vector3 forwardDir = Vector3.Cross(hipDir, spineDir).normalized; // 가슴이 바라보는 방향
        
        if (forwardDir.sqrMagnitude > 0.001f && bones.ContainsKey(HumanBodyBones.Hips)) 
        {
            Quaternion hipTargetRot = Quaternion.LookRotation(forwardDir, spineDir);
            Quaternion initialHipLook = Quaternion.LookRotation(Vector3.forward, Vector3.up);
            Quaternion offset = hipTargetRot * Quaternion.Inverse(initialHipLook);
            targetRotations[HumanBodyBones.Hips] = offset * initialRotations[HumanBodyBones.Hips];
        }

        // 2. 팔다리 관절 회전 계산
        void AlignBone(HumanBodyBones bone, Vector3 startPos, Vector3 endPos)
        {
            if (!bones.ContainsKey(bone) || !initialDirections.ContainsKey(bone)) return;
            
            Vector3 targetDir = (endPos - startPos).normalized;
            Vector3 initialDir = initialDirections[bone];
            
            if (targetDir.sqrMagnitude < 0.001f || initialDir.sqrMagnitude < 0.001f) return;
            
            // 초기 T-Pose 방향 벡터에서 목표 방향 벡터로의 회전량을 구함
            Quaternion rotOffset = Quaternion.FromToRotation(initialDir, targetDir);
            
            // 해당 뼈대의 월드 회전값에 적용
            targetRotations[bone] = rotOffset * initialRotations[bone];
        }

        AlignBone(HumanBodyBones.Spine, hipsPos, shouldersPos);
        
        AlignBone(HumanBodyBones.LeftUpperArm, lShoulder, lElbow);
        AlignBone(HumanBodyBones.LeftLowerArm, lElbow, lWrist);
        
        AlignBone(HumanBodyBones.RightUpperArm, rShoulder, rElbow);
        AlignBone(HumanBodyBones.RightLowerArm, rElbow, rWrist);
        
        AlignBone(HumanBodyBones.LeftUpperLeg, lHip, lKnee);
        AlignBone(HumanBodyBones.LeftLowerLeg, lKnee, lAnkle);
        
        AlignBone(HumanBodyBones.RightUpperLeg, rHip, rKnee);
        AlignBone(HumanBodyBones.RightLowerLeg, rKnee, rAnkle);
    }

    void LateUpdate()
    {
        if (!isInitialized) return;
        
        transform.position = enableSmoothing ? Vector3.Lerp(transform.position, targetPosition, smoothingFactor) : targetPosition;

        foreach (var kvp in targetRotations)
        {
            if (!bones.ContainsKey(kvp.Key)) continue;
            Transform t = bones[kvp.Key];
            
            // 월드 회전값(rotation)을 덮어씌워서 부모 회전의 영향을 무시하고 절대적인 방향을 맞춤
            t.rotation = enableSmoothing ? Quaternion.Slerp(t.rotation, kvp.Value, smoothingFactor) : kvp.Value;
        }
    }
}
