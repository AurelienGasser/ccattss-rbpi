import os
import glob
import zipfile
import io
import cv2
import numpy as np
import json
from datetime import timedelta


def save_video(state_history, counters, duration_sec=10):
    states = state_history.states.copy()
    if len(states) == 0:
        print("No frames to save")
        return

    duration = states[-1].frame.timestamp - states[0].frame.timestamp
    print(f"Saving video with max duration {duration.total_seconds():.2f} seconds")

    while states[0].frame.timestamp < states[-1].frame.timestamp - timedelta(
        seconds=duration_sec
    ):
        states.pop(0)

    start_time = states[0].frame.timestamp
    end_time = states[-1].frame.timestamp
    timestamp = start_time.isoformat("T", "seconds")
    video_filename = get_video_filename(timestamp)
    metadata_filename = get_metadata_filename(timestamp)
    height, width, _ = states[0].frame.frame_lore.shape
    fps = 24.0
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(video_filename, fourcc, fps, (width, height))

    if not out.isOpened():
        print("ERROR: Could not open video writer")
        return

    delta = timedelta(seconds=1 / fps)
    cur_time = start_time
    tmp = []
    while cur_time < end_time:
        while len(states) > 0 and states[0].frame.timestamp < cur_time:
            states.pop(0)
        if len(states) == 0:
            break
        tmp.append(states[0])
        cur_time += delta

    states = tmp

    duration = (end_time - start_time).total_seconds()

    frames = []
    for i, state in enumerate(states):
        frame = cv2.imdecode(
            np.frombuffer(state.computed.frame_bytes, np.uint8),
            cv2.IMREAD_COLOR,
        )
        out.write(frame)
        current_time = state.frame.timestamp
        frames.append(
            {
                "frame_number": i + 1,
                "seconds_since_start": (current_time - start_time).total_seconds(),
                "timestamp": current_time.isoformat(),
                "cats": state.inference_result.cats if state.inference_result else None,
                "humans": (
                    state.inference_result.humans if state.inference_result else None
                ),
                "servo_pan": state.frame.servo_pan_ns,
                "servo_tilt": state.frame.servo_tilt_ns,
                "is_camera_pointing_inside_counter": state.computed.is_camera_pointing_inside_counter,
                "is_camera_pointing_at_human": state.computed.is_camera_pointing_at_human,
                "is_camera_pointing_at_cat": state.computed.is_camera_pointing_at_cat,
                "cat_confidence": state.computed.cat_confidence,
            }
        )

    out.release()

    metadata = {
        "video_filename": video_filename,
        "duration_seconds": duration,
        "captured_frames": len(states),
        "frames": frames,
    }

    with open(metadata_filename, "w") as f:
        json.dump(metadata, f, indent=2)

    print(
        f"Saved video to {video_filename} ({len(states)} frames), {duration:.2f} seconds at {fps} fps"
    )

    return { "timestamp": timestamp }


def list_videos():
    """List all available videos with their metadata"""
    try:
        video_files = glob.glob("video_*.mp4")
        videos = []

        for video_file in video_files:
            # Extract timestamp from filename
            timestamp = video_file[len("video_") : -len(".mp4")]
            metadata_file = f"{timestamp}_metadata.json"

            videos.append(
                {
                    "timestamp": timestamp,
                    "video_file": video_file,
                    "metadata_file": metadata_file,
                    "has_metadata": os.path.exists(metadata_file),
                    "size_bytes": os.path.getsize(video_file),
                }
            )

        # Sort by timestamp (newest first)
        videos.sort(key=lambda x: x["timestamp"], reverse=True)

        return {"videos": videos}
    except Exception as e:
        return ({"error": str(e)}), 500


def get_video_filename(timestamp):
    return f"video_{timestamp}.mp4"


def get_metadata_filename(timestamp):
    return f"video_{timestamp}_metadata.json"


def delete_video(timestamp):
    """Delete a video and its metadata. Returns False if the video doesn't exist."""
    video_file = get_video_filename(timestamp)
    if os.path.basename(video_file) != video_file or not os.path.exists(video_file):
        return False
    os.remove(video_file)
    metadata_file = get_metadata_filename(timestamp)
    if os.path.exists(metadata_file):
        os.remove(metadata_file)
    return True


def get_video_zip(timestamp):
    """Download a video and its metadata as a zip file"""
    video_file = get_video_filename(timestamp)
    metadata_file = get_metadata_filename(timestamp)

    if not os.path.exists(video_file):
        raise {"error": "Video file not found"}

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.write(video_file, os.path.basename(video_file))
        zip_file.write(metadata_file, os.path.basename(metadata_file))

    zip_buffer.seek(0)
    return zip_buffer
