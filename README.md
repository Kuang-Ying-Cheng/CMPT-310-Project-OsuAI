# Osu AI Project

A vision-based AI training and evaluation framework for **osu! (standard mode)** built on a modified **osu!lazer** (`osu-2026.1005.0-lazer`) client and a Python computer-vision / tracking / control pipeline.

The system provides:
1. **Deterministic Frame-by-Frame Capture**: Modifies osu!lazer's gameplay clock to step deterministically, exporting frame-aligned gameplay videos (`.mp4`) and full per-frame ground-truth states (`.jsonl`).
2. **YOLO-Pose Visual Perception**: Trains a single 8-class **YOLO26-Pose** model to detect circles (including un-hit slider heads), approach circles, sliders (with 9 path keypoints), slider balls, reverse arrows, spinners (pre-expansion & expanded), and cursors.
3. **Approach-Circle-Driven State Tracking**: Tracks detected objects across frames in 3D `(x, y, scale)` space, handles stacked notes, estimates approach rate (`TimePreempt`) and slider progress online, and outputs 19-dimensional observations.
4. **Lock-Step Live Gameplay Control**: Connects Python to the modified osu!lazer client over local TCP so either a rule-based baseline (`C_ScriptedPolicy`) or an external RL policy can play real beatmaps frame-by-frame.

> **Note on Player RL Policy**: The PPO player policy (`model.zip`, 19-dim `bladee_path_tracking_v1` observation / 3-dim continuous action) used in `gameplay_test` is trained by an **external project** (`osuRL`), not implemented in this repository. This project focuses on the osu!lazer environment instrumentation, visual recognition, state tracking, and live control bridge.

---

## Requirements

### System Tools

- **.NET SDK**: Version matching `osu-2026.1005.0-lazer-ai/global.json` (for building osu!lazer).
- **FFmpeg**: Must be installed and available in system `PATH` (used by both the C# recorder and Python video/audio tools).
- **Python**: `3.12`.
- **GPU (Recommended)**: CUDA or ROCm GPU for YOLO training and real-time inference. (Current model is trained in ROCm environment. )

### Python Dependencies

Install dependencies inside `Osu AI - Python/`:

```bash
pip install -r requirements.txt
```

Core packages: `numpy`, `opencv-python`, `torch`, `torchvision`, `ultralytics`, `stable-baselines3`, `gymnasium`.

ROCm users need manual install of ROCm `torch` and `torchvision`.

---

## Building & Running Modified osu!lazer

### Using Visual Studio

1. Open `osu.Desktop.slnf`.
2. Set `osu.Desktop` as the startup project.
3. Build and run.

> **Output Directory**: Recorded `.mp4` and `.jsonl` pairs are saved to osu!lazer's user data directory under `videos/` (e.g., `%AppData%\Roaming\osu\videos\`).

---

## Usage Guide

### 1. Recording Gameplay Videos & Ground-Truth States (C# Client)

Two recording workflows are supported (both use deterministic clock stepping and output paired `<name>.mp4` + `<name>.jsonl` files):

- **Option A — `REC` (`Video Recorder`) Mod**:
  1. In Song Select, open Mod Select -> **Automation** column -> enable **`REC` (Video Recorder)**.
  2. Adjust **`Target FPS`** and **`Export Frame State`** in the mod customisation panel.
  3. Start the beatmap.

- **Option B — Enable Replay Recording**:
  1. Play normally with the setting **`Record Replays` disabled** so your replay is saved.
  2. Open **Settings -> Rulesets -> osu!** and enable **`Record Replays`**, **`Export Replay Frame State`**, and set **`Record Replay FPS`**.
  3. Watch any saved replay from the local leaderboard or results screen to automatically export its `.mp4` and `.jsonl`.

Disable any fps limitation for fast recording.

---

### 2. Inspecting Ground-Truth Exports (`C_ExportedGameplayInspector`)

Use `video_inspect(...)` in `main.py` to verify alignment between exported `.mp4` frames and `.jsonl` annotations:

```python
video_inspect( target = r"Border Line/[Border Line] [Easy] [Autoplay].mp4", manual_inspect = True, export_file = False )
```

**Interactive Hotkeys**:

- `Space`: Play / Pause
- `A` / `D`: Step `-1` / `+1` frame
- `Z` / `C`: Jump `-10` / `+10` frames
- `M`: Toggle between **`Screen`** mode (all visible elements) and **`Label`** mode (exact targets exported to YOLO)
- `Q` / `Esc`: Quit

---

### 3. Exporting a YOLO-Pose Dataset (`C_YoloDatasetExporter`)

Use `data_labeling(...)` in `main.py` to sample frames from all `.mp4` + `.jsonl` pairs under `Resources/Osu/Gameplay/Exported/`, randomly split them into `train`/`val`, and generate `dataset.yaml`:

```python
data_labeling( frame_stride = 10, gameplay_count = 100 )
```

- **8 Classes (`E_YoloClass`)**:
  - `0: cursor`
  - `1: circle` *(standalone hit circles + un-hit slider heads)*
  - `2: approach_circle` *(for both circles and slider heads)*
  - `3: slider` *(9 evenly resampled path keypoints along the visible curve)*
  - `4: slider_ball`
  - `5: reverse_arrow`
  - `6: spinner` *(expanded active spinner)*
  - `7: spinner_pre` *(unexpanded pre-spin ring)*
- **Dynamic Rare-Class Sampling**: Pass `class_strides` (e.g., `{ E_YoloClass.spinner_pre: 2, E_YoloClass.spinner: 3, E_YoloClass.reverse_arrow: 3 }`) to oversample frames containing rare classes using the shortest matching stride.

---

### 4. Training & Evaluating YOLO26-Pose

1. Place pretrained `yolo26n-pose.pt` in `Resources/YOLO/Models/`.
2. Run `train( epochs = 100 )` in `main.py` (with `degrees = 0.0`, `flipud = 0.0`, `fliplr = 0.0` to preserve osu! orientation and slider keypoint ordering).
3. Inspect model predictions on unseen videos using `model_inspect(...)` (`C_YoloVideoInspector`):

```python
model_inspect( target = r"Border Line/[Border Line] [Easy] [Autoplay].mp4", manual_inspect = True, export_file = False )
```

**Interactive Hotkeys**: `Space` (Play/Pause), `A`/`D` (±1 frame), `Z`/`C` (±10 frames), `[` / `]` (±0.05 confidence threshold), `Q`/`Esc` (Quit).

---

### 5. Live Gameplay Control & Live Overlay Recording (`AGT` Mod + `C_OsuClientBridge`)

1. In osu!lazer Song Select, open Mod Select -> **Automation** -> enable **`AGT` (AI Agent)** (optionally configure `TCP Port`, default `8765`; optionally enable `No Fail` to prevent failing during tests).
2. Start a beatmap. The client will pause on frame 0 waiting for a TCP connection on `127.0.0.1:8765`.
3. Run `gameplay_test(...)` in `main.py`:

```python
# Rule-based baseline policy with full vision pipeline (YOLO + C_GameplayTracker)
gameplay_test( model = None, use_vision = True, port = 8765, print_interval = 10 )

# External osuRL PPO policy (set use_vision=False to feed exact client ground-truth 19-dim obs)
gameplay_test( model = r'path/to/osurl_model.zip', use_vision = True, port = 8765 )
```

- **`use_vision = False`**: Skips GPU screenshots and feeds exact 19-dim `osuRL` observations directly from osu!lazer (fast state-only evaluation/RL stepping).
- **`use_vision = True`**: Runs the full vision closed loop (`Client Screenshot -> C_YoloPredictor -> C_GameplayTracker -> Policy -> TCP Action`) and simultaneously records an annotated debug video (`live_test.mp4`) via `C_YoloLiveRecorder`.
- Saved replays of `AGT` runs can be watched and recorded normally in osu!lazer.

---

### 6. Post-Processing Audio Muxing (`ToolScripts/VideoAudioMerger.py`)

Because deterministic recording captures silent video, use `ToolScripts/VideoAudioMerger.py` to losslessly mux the beatmap's audio track (`.mp3` / `.ogg`) into any exported, inspected, or live-recorded video:

```python
from ToolScripts.VideoAudioMerger import calc_audio_offset_by_jsonl, mux_audio_at_offset

offset_sec, rate, ref_fps = calc_audio_offset_by_jsonl( state_path )
mux_audio_at_offset( video_path, audio_path, output_path, offset_sec, rate )
```

- Automatically handles negative lead-in times, intro skips (`SkipIntro`), rate mods (`DT`/`HT`), and mismatched frame rates between the reference `.jsonl` and target `.mp4` (e.g., aligning a 60 FPS `live_test.mp4` using a 30 FPS `.jsonl`).
