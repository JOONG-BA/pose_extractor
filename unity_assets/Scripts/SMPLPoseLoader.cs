using System;
using System.IO;
using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Loads SMPL pose data from JSON files exported by the pose_extractor pipeline.
/// Supports both SMPL (convert_smpl_to_unity.py output) and MediaPipe formats.
/// </summary>
[Serializable]
public class PoseData
{
    public string format;
    public string video_name;
    public float fps;
    public int total_frames;
    public string coordinate_system;
    public string rotation_format;
    public int smpl_joint_count;
    public FrameData[] frames;
}

[Serializable]
public class FrameData
{
    public int frame_id;
    public Vector3Data translation;
    public float[] shape;
    public JointRotation[] rotations;
    public JointPosition[] joints_3d;
    
    // MediaPipe compatibility
    public bool detected;
    public LandmarkData[] landmarks;
    public LandmarkData[] world_landmarks;
}

[Serializable]
public class Vector3Data
{
    public float x;
    public float y;
    public float z;
    
    public Vector3 ToVector3()
    {
        return new Vector3(x, y, z);
    }
}

[Serializable]
public class JointRotation
{
    public int joint_id;
    public string joint_name;
    public string unity_bone;
    public QuaternionData quaternion;
    public float[] axis_angle;
}

[Serializable]
public class QuaternionData
{
    public float x;
    public float y;
    public float z;
    public float w;
    
    public Quaternion ToQuaternion()
    {
        return new Quaternion(x, y, z, w);
    }
}

[Serializable]
public class JointPosition
{
    public int joint_id;
    public string joint_name;
    public string unity_bone;
    public Vector3Data position;
}

[Serializable]
public class LandmarkData
{
    public int id;
    public string name;
    public float x;
    public float y;
    public float z;
    public float visibility;
}

public class SMPLPoseLoader : MonoBehaviour
{
    [Header("Data Source")]
    [Tooltip("Path to the pose JSON file (relative to StreamingAssets or absolute)")]
    public string jsonFilePath = "";
    
    [Header("Status")]
    [SerializeField] private bool isLoaded = false;
    [SerializeField] private int loadedFrameCount = 0;
    [SerializeField] private string loadedVideoName = "";
    
    private PoseData poseData;
    
    /// <summary>Whether data has been successfully loaded</summary>
    public bool IsLoaded => isLoaded;
    
    /// <summary>The loaded pose data</summary>
    public PoseData Data => poseData;
    
    /// <summary>Total number of frames</summary>
    public int FrameCount => poseData?.total_frames ?? 0;
    
    /// <summary>FPS of the original video</summary>
    public float FPS => poseData?.fps ?? 30f;
    
    /// <summary>Whether the data is in SMPL format (vs MediaPipe)</summary>
    public bool IsSMPLFormat => poseData?.format == "smpl_unity";
    
    void Awake()
    {
        if (!string.IsNullOrEmpty(jsonFilePath))
        {
            LoadFromFile(jsonFilePath);
        }
    }
    
    /// <summary>
    /// Load pose data from a JSON file.
    /// </summary>
    /// <param name="path">File path (relative to StreamingAssets, or absolute)</param>
    /// <returns>True if loading succeeded</returns>
    public bool LoadFromFile(string path)
    {
        string fullPath = path;
        
        // Try StreamingAssets if not absolute
        if (!Path.IsPathRooted(path))
        {
            fullPath = Path.Combine(Application.streamingAssetsPath, path);
        }
        
        if (!File.Exists(fullPath))
        {
            Debug.LogError($"[SMPLPoseLoader] File not found: {fullPath}");
            isLoaded = false;
            return false;
        }
        
        try
        {
            string jsonContent = File.ReadAllText(fullPath);
            poseData = JsonUtility.FromJson<PoseData>(jsonContent);
            
            isLoaded = true;
            loadedFrameCount = poseData.total_frames;
            loadedVideoName = poseData.video_name;
            
            Debug.Log($"[SMPLPoseLoader] Loaded: {loadedVideoName}, " +
                      $"{loadedFrameCount} frames, {poseData.fps}fps, " +
                      $"format={poseData.format}");
            return true;
        }
        catch (Exception e)
        {
            Debug.LogError($"[SMPLPoseLoader] Failed to parse JSON: {e.Message}");
            isLoaded = false;
            return false;
        }
    }
    
    /// <summary>
    /// Load pose data from a JSON string.
    /// </summary>
    public bool LoadFromString(string jsonContent)
    {
        try
        {
            poseData = JsonUtility.FromJson<PoseData>(jsonContent);
            isLoaded = true;
            loadedFrameCount = poseData.total_frames;
            loadedVideoName = poseData.video_name;
            return true;
        }
        catch (Exception e)
        {
            Debug.LogError($"[SMPLPoseLoader] Failed to parse: {e.Message}");
            isLoaded = false;
            return false;
        }
    }
    
    /// <summary>
    /// Get frame data at a specific frame index.
    /// </summary>
    public FrameData GetFrame(int frameIndex)
    {
        if (!isLoaded || poseData.frames == null) return null;
        frameIndex = Mathf.Clamp(frameIndex, 0, poseData.frames.Length - 1);
        return poseData.frames[frameIndex];
    }
}
