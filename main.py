from flask import Flask, render_template, request, jsonify, send_file
from lib.dataset_capture_mode import DatasetCaptureMode
from lib.state_history import StateHistory, State
from lib.sentinel_mode import SentinelMode
from lib.config_manager import ConfigManager
from lib.frame_generator import (
    FrameGenerator,
    LORE_RESOLUTION_W,
    LORE_RESOLUTION_H,
    FOCAL_LENGTH_PX,
)
from lib.object_detector import ObjectDetector
from lib.videos import list_videos, get_video_filename, delete_video
from lib.servo import (
    Servo,
    VIRT_PAN_PER_DEG,
    VIRT_TILT_PER_DEG,
    servo_cycle_to_virt_coord,
    virt_cord_to_servo_cycle,
)
from flask import Flask
import time
from flask_socketio import SocketIO, emit
import threading
from lib.geometry import is_camera_pointing_inside_counter
from lib.videos import save_video
from datetime import datetime
from lib.sprayer import Sprayer
from lib.pump import spray, test_pump

enable_camera = True

client_threads = {}
thread_lock = threading.Lock()

servo = Servo()
frame_generator = FrameGenerator(servo)
object_detector = ObjectDetector(frame_generator)
sentinel_mode = SentinelMode(servo, object_detector)
dataset_capture_mode = DatasetCaptureMode(servo, object_detector)
config_manager = ConfigManager()
state_history = StateHistory(
    frame_generator,
    object_detector,
    lambda: config_manager.config["counters"],
    lambda state: sprayer.on_new_state(state),
)
sprayer = Sprayer(lambda: record_video())

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
socketio = SocketIO(app, cors_allowed_origins="*")


def record_video():
    return save_video(state_history, config_manager.config["counters"])


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/videos")
def app_list_videos():
    """List all available videos with their metadata"""
    return jsonify(list_videos())


@app.route("/api/videos/<timestamp>/download")
def download_video(timestamp):
    filename = get_video_filename(timestamp)
    return send_file(
        filename,
        mimetype="video/mp4",
        as_attachment=True,
        download_name=filename,
    )


@app.route("/api/videos/<timestamp>", methods=["DELETE"])
def app_delete_video(timestamp):
    if not delete_video(timestamp):
        return jsonify({"error": "Video not found"}), 404
    return jsonify({"status": "deleted"})


@app.route("/api/videos/<timestamp>/download-zip")
def download_video_zip(timestamp):
    """Download a video and its metadata as a zip file"""
    zip_buffer = get_video_zip(timestamp)
    return send_file(
        zip_buffer,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"{timestamp}_video.zip",
    )


@socketio.on("connect")
def handle_connect():
    client_id = request.sid
    print(
        f"Client connected ({request.remote_addr}): {client_id} - {len(client_threads) + 1} total clients"
    )
    stop_event = threading.Event()
    with thread_lock:
        client_threads[client_id] = {
            "stop_event": stop_event,
            "servo_thread": socketio.start_background_task(
                target=servo_position_broadcaster,
                client_id=client_id,
                stop_event=stop_event,
            ),
        }
    emit_config()


def emit_config():
    config = config_manager.config.copy()
    config["saving_training_images"] = object_detector.saving_training_images
    config["image"] = {
        "width_px": LORE_RESOLUTION_W,
        "height_px": LORE_RESOLUTION_H,
    }
    config["camera"] = {"focal_length_px": FOCAL_LENGTH_PX}
    config["servo"] = {
        "pan_per_deg": VIRT_PAN_PER_DEG,
        "tilt_per_deg": VIRT_TILT_PER_DEG,
    }
    emit("config", config)


@socketio.on("disconnect")
def handle_disconnect():
    client_id = request.sid
    print(f"Client disconnected: {client_id}")
    with thread_lock:
        if client_id in client_threads:
            client = client_threads[client_id]
            del client_threads[client_id]
            client["stop_event"].set()


@socketio.on("set_servo_coords_from_canvas")
def handle_set_servo_coords_from_canvas(data):
    if config_manager.config["mode"] != "manual":
        print(
            "Ignoring set_servo_coords_from_canvas command because not in manual mode"
        )
        return
    x = data.get("x")
    y = data.get("y")
    # print(f"Received coordinates x={x}, y={y}")
    servo.move_canvas(1 - x, y)


@socketio.on("set_servo_coords")
def handle_set_servo_coords(data):
    if config_manager.config["mode"] != "manual":
        print("Ignoring set_servo_coords command because not in manual mode")
        return
    virt_pan = (int)(data.get("pan"))
    virt_tilt = (int)(data.get("tilt"))
    # print(f"Received coordinates pan_ns={pan_ns}, tilt_ns={tilt_ns}")
    pan_ns, tilt_ns = virt_cord_to_servo_cycle(virt_pan, virt_tilt)
    servo.set_position(pan_ns, tilt_ns)


@socketio.on("servo_center")
def handle_servo_center():
    try:
        print("Centering servo")
        servo.move_to_center()
    except Exception as e:
        print(f"Error centering servo: {e}")


@socketio.on("spray")
def handle_spray(data):
    spray_sec = (float)(data.get("spray_sec"))
    spray(spray_sec)


@socketio.on("dangerous_pan_spin")
def handle_dangerous_pan_spin():
    try:
        print("Spinning bottom servo")
        servo.dangerous_pan_spin()
    except Exception as e:
        print(f"Error spinning bottom servo: {e}")


@socketio.on("save_config")
def handle_save_config(data):
    try:
        config_manager.update_counters(data.get("counters", []))
        print(
            f"Saved counter configuration with {len(data.get('counters', []))} entries"
        )
        emit("save_config_response", {"status": "success"})
    except Exception as e:
        print(f"Error saving counter config: {e}")
        emit("save_config_response", {"status": "error", "message": str(e)})


@socketio.on("update_counter_corner")
def handle_update_counter_corner(data):
    counter_name = data.get("counter_name")
    corner = data.get("corner")
    virt_pan = int(data.get("pan"))
    virt_tilt = int(data.get("tilt"))
    counters = config_manager.config["counters"]
    for counter in counters:
        if counter["name"] == counter_name:
            counter["coords"][corner] = {"pan": virt_pan, "tilt": virt_tilt}
            break
    config_manager.update_counters(counters)
    emit_config()


@socketio.on("save_video")
def handle_save_video():
    print("Saving video from last frames...")
    record_video()
    emit("save_video_response", {"status": "success"})


@socketio.on("change_mode")
def handle_change_mode(new_config):
    try:
        # Update configuration
        new_config = {
            "mode": new_config["mode"],
            "sentinel_speed_ns_per_sec": int(new_config["sentinel_speed_ns_per_sec"]),
        }
        config_manager.update_config(new_config)
        config = config_manager.config

        if config["mode"] == "sentinel":
            sentinel_mode.set_speed(config["sentinel_speed_ns_per_sec"])
            sentinel_mode.enable()
        else:
            sentinel_mode.disable()

    except Exception as e:
        print(f"Error changing mode: {e}")
    finally:
        emit_config()


@socketio.on("set_saving_training_images")
def handle_set_saving_training_images(data):
    enabled = data.get("enabled", False)
    object_detector.saving_training_images = enabled


@socketio.on("save_single_frame")
def handle_save_single_frame():
    object_detector.save_single_frame()


@socketio.on("get_frame")
def handle_get_frame():
    state = state_history.current_state
    inference = state.inference_result if state else None
    emit(
        "video_frame",
        {
            "frame_bytes": state.computed.frame_bytes if state else None,
            "locked_on_target": sentinel_mode.enabled == True
            and sentinel_mode.locked_on_target is not None,
            "is_camera_pointing_inside_counter": (
                state.computed.is_camera_pointing_inside_counter if state else False
            ),
            "is_camera_pointing_at_human": (
                state.computed.is_camera_pointing_at_human if state else False
            ),
            "is_camera_pointing_at_cat": (
                state.computed.is_camera_pointing_at_cat if state else False
            ),
            "cat_confidence": state.computed.cat_confidence if state else None,
            "fps": state.frame.fps if state else 0,
            "dps": inference.dps if inference else 0,
            "num_humans": len(inference.humans) if inference else 0,
            "num_cats": len(inference.cats) if inference else 0,
        },
    )


def sentinel_mode_loop(stop_event):
    """Sentinel mode loop - moves pan servo back and forth"""
    print("Starting sentinel mode loop")
    while not stop_event.is_set():
        sentinel_mode.update()
        time.sleep(0.01)  # 10ms loop

    print("Stopped sentinel mode loop")


def servo_position_broadcaster(client_id, stop_event):
    """Background task to broadcast servo position updates"""
    last_pan = None
    last_tilt = None
    while not stop_event.is_set():

        time.sleep(0.1)  # Check every 100ms
        virt_pan, virt_tilt = servo_cycle_to_virt_coord(
            servo.pan_duty_cycle_ns, servo.tilt_duty_cycle_ns
        )

        # Only send updates when values change
        if virt_pan != last_pan or virt_tilt != last_tilt:
            with thread_lock:
                is_connected = client_id in client_threads
            if not is_connected:
                # Client disconnected, stop broadcasting
                break
            try:
                socketio.emit(
                    "servo_position",
                    {"pan": virt_pan, "tilt": virt_tilt},
                    room=client_id,
                )
                last_pan = virt_pan
                last_tilt = virt_tilt
            except Exception as emit_error:
                print(
                    f"Error emitting servo position to client {client_id}: {emit_error}"
                )
                break


if __name__ == "__main__":
    import logging

    log = logging.getLogger("werkzeug")
    log.setLevel(logging.ERROR)

    # Load configuration at startup
    print("Loading configuration...")
    config = config_manager.load()
    sentinel_mode.set_speed(config.get("sentinel_speed_ns_per_sec"))
    print("Done loading configuration")

    # Enable sentinel mode if configured
    if config_manager.config["mode"] == "sentinel":
        sentinel_mode.enable()

    # Start sentinel mode thread
    sentinel_stop_event = threading.Event()
    sentinel_thread = threading.Thread(
        target=sentinel_mode_loop, args=(sentinel_stop_event,), daemon=True
    )
    sentinel_thread.start()
    print("Sentinel mode thread started")

    if enable_camera:
        frame_generator.run()
        object_detector.run()
        # dataset_capture_mode.run()

    print("Server starting... Press Ctrl+C to stop")
    socketio.run(
        app, host="0.0.0.0", port=5000, debug=False, allow_unsafe_werkzeug=True
    )
