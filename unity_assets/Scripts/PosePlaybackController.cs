using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Controls playback of pose animation data.
/// Provides play/pause, speed control, and frame scrubbing.
/// Attach to any GameObject and assign references in the Inspector.
/// </summary>
public class PosePlaybackController : MonoBehaviour
{
    [Header("Components")]
    public SMPLPoseLoader poseLoader;
    public MediaPipeAnimator poseAnimator;
    
    [Header("Playback Settings")]
    [SerializeField] private bool autoPlay = false;
    [SerializeField] private bool loop = true;
    [Range(0.1f, 4.0f)]
    [SerializeField] private float playbackSpeed = 1.0f;
    
    [Header("UI References (Optional)")]
    [Tooltip("Slider for frame scrubbing")]
    public Slider frameSlider;
    [Tooltip("Text for frame counter display")]
    public Text frameText;
    [Tooltip("Button for play/pause toggle")]
    public Button playPauseButton;
    [Tooltip("Text on the play/pause button")]
    public Text playPauseButtonText;
    [Tooltip("Slider for speed control")]
    public Slider speedSlider;
    [Tooltip("Text for speed display")]
    public Text speedText;
    
    [Header("Status (Read Only)")]
    [SerializeField] private bool isPlaying = false;
    [SerializeField] private int currentFrame = 0;
    [SerializeField] private float frameAccumulator = 0f;
    
    /// <summary>Current frame index</summary>
    public int CurrentFrame => currentFrame;
    
    /// <summary>Whether playback is active</summary>
    public bool IsPlaying => isPlaying;
    
    /// <summary>Current playback speed multiplier</summary>
    public float PlaybackSpeed
    {
        get => playbackSpeed;
        set => playbackSpeed = Mathf.Clamp(value, 0.1f, 4.0f);
    }
    
    void Start()
    {
        SetupUI();
        
        if (autoPlay && poseLoader != null && poseLoader.IsLoaded)
        {
            Play();
        }
    }
    
    void Update()
    {
        if (!isPlaying || poseLoader == null || !poseLoader.IsLoaded) return;
        
        // Advance frame based on FPS and speed
        float fps = poseLoader.FPS;
        float frameInterval = 1.0f / (fps * playbackSpeed);
        frameAccumulator += Time.deltaTime;
        
        while (frameAccumulator >= frameInterval)
        {
            frameAccumulator -= frameInterval;
            currentFrame++;
            
            if (currentFrame >= poseLoader.FrameCount)
            {
                if (loop)
                {
                    currentFrame = 0;
                }
                else
                {
                    currentFrame = poseLoader.FrameCount - 1;
                    Pause();
                    break;
                }
            }
        }
        
        // Apply the current frame
        if (poseAnimator != null)
        {
            poseAnimator.ApplyFrame(currentFrame);
        }
        
        // Update UI
        UpdateUI();
    }
    
    // ─── Public Control Methods ───
    
    public void Play()
    {
        isPlaying = true;
        frameAccumulator = 0f;
        UpdatePlayPauseUI();
    }
    
    public void Pause()
    {
        isPlaying = false;
        UpdatePlayPauseUI();
    }
    
    public void TogglePlayPause()
    {
        if (isPlaying) Pause();
        else Play();
    }
    
    public void Stop()
    {
        Pause();
        GoToFrame(0);
    }
    
    public void GoToFrame(int frame)
    {
        if (poseLoader == null || !poseLoader.IsLoaded) return;
        
        currentFrame = Mathf.Clamp(frame, 0, poseLoader.FrameCount - 1);
        frameAccumulator = 0f;
        
        if (poseAnimator != null)
        {
            poseAnimator.ApplyFrame(currentFrame);
        }
        
        UpdateUI();
    }
    
    public void NextFrame()
    {
        GoToFrame(currentFrame + 1);
    }
    
    public void PreviousFrame()
    {
        GoToFrame(currentFrame - 1);
    }
    
    public void SetSpeed(float speed)
    {
        playbackSpeed = Mathf.Clamp(speed, 0.1f, 4.0f);
        if (speedText != null)
        {
            speedText.text = $"{playbackSpeed:F1}x";
        }
    }
    
    // ─── UI Setup ───
    
    private void SetupUI()
    {
        // Frame slider
        if (frameSlider != null)
        {
            frameSlider.minValue = 0;
            if (poseLoader != null && poseLoader.IsLoaded)
            {
                frameSlider.maxValue = poseLoader.FrameCount - 1;
            }
            frameSlider.wholeNumbers = true;
            frameSlider.onValueChanged.AddListener(val => GoToFrame((int)val));
        }
        
        // Play/pause button
        if (playPauseButton != null)
        {
            playPauseButton.onClick.AddListener(TogglePlayPause);
        }
        
        // Speed slider
        if (speedSlider != null)
        {
            speedSlider.minValue = 0.1f;
            speedSlider.maxValue = 4.0f;
            speedSlider.value = playbackSpeed;
            speedSlider.onValueChanged.AddListener(SetSpeed);
        }
        
        UpdateUI();
    }
    
    private void UpdateUI()
    {
        if (frameSlider != null && !frameSlider.interactable)
        {
            // Don't update slider while user is dragging
        }
        else if (frameSlider != null)
        {
            frameSlider.SetValueWithoutNotify(currentFrame);
        }
        
        if (frameText != null && poseLoader != null)
        {
            frameText.text = $"{currentFrame} / {poseLoader.FrameCount - 1}";
        }
    }
    
    private void UpdatePlayPauseUI()
    {
        if (playPauseButtonText != null)
        {
            playPauseButtonText.text = isPlaying ? "Pause" : "Play";
        }
    }
    
    // ─── Keyboard Shortcuts ───
    
    void OnGUI()
    {
        Event e = Event.current;
        if (e == null || !e.isKey || e.type != EventType.KeyDown) return;
        
        switch (e.keyCode)
        {
            case KeyCode.Space:
                TogglePlayPause();
                e.Use();
                break;
            case KeyCode.LeftArrow:
                PreviousFrame();
                e.Use();
                break;
            case KeyCode.RightArrow:
                NextFrame();
                e.Use();
                break;
            case KeyCode.Home:
                Stop();
                e.Use();
                break;
        }
    }
}
