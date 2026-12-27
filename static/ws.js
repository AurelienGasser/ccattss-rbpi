const COORD_SEND_RATE_MS = 100; // Rate to send data to the server (in milliseconds)
const socket = io({
  reconnection: true,
  reconnectionDelay: 1000,
  reconnectionDelayMax: 5000,
  reconnectionAttempts: Infinity,
  timeout: 10000,
});

// Listen for servo position updates
socket.on("servo_position", (data) => {
  state.servo.pan = data.pan;
  state.servo.tilt = data.tilt;
  panValueElement.textContent = data.pan.toLocaleString();
  tiltValueElement.textContent = data.tilt.toLocaleString();
  const panInput = document.getElementById("servo_pan_input");
  const tiltInput = document.getElementById("servo_tilt_input");
  if (document.activeElement !== panInput) panInput.value = data.pan;
  if (document.activeElement !== tiltInput) tiltInput.value = data.tilt;
  if (!state.identifyMode.isActive) {
    redrawCanvas();
  }
  renderPositionsTable();
});

// Connection status logging
socket.on("connect", () => {
  console.log("WebSocket connected");
  document.body.style.borderTop = "3px solid green";
  loadVideoList();
  socket.emit("get_frame");
});

// Load configuration from server
socket.on("config", (config) => {
  console.log("Received configuration:", config);

  // Initialize mode UI
  if (config) {
    state.server.image.widthPx = config.image.width_px;
    state.server.image.heightPx = config.image.height_px;
    state.server.camera.focalLengthPx = config.camera.focal_length_px;
    state.server.servo.panPerDeg = config.servo.pan_per_deg;
    state.server.servo.tiltPerDeg = config.servo.tilt_per_deg;
    state.server.counters = config.counters;
    initModeFromConfig(config);
  }

  // Store counter configuration
  if (config && config.counters) {
    state.loadedCounterConfig = config;
    console.log(
      `Loaded ${config.counters.length} counter positions`,
      config.counters,
    );
    renderPositionsTable();
  }

  // Initialize saving_training_images banner state
  if (config && config.saving_training_images !== undefined) {
    const banner = document.getElementById("trainingBanner");
    if (banner && config.saving_training_images) {
      banner.classList.add("active");
    } else if (banner) {
      banner.classList.remove("active");
    }
  }
});

socket.on("disconnect", () => {
  console.log("WebSocket disconnected");
  // Update UI to show disconnected state
  document.body.style.borderTop = "3px solid red";
});

socket.on("reconnect_attempt", (attemptNumber) => {
  console.log(`Reconnection attempt #${attemptNumber}`);
  document.body.style.borderTop = "3px solid orange";
});

socket.on("reconnect", (attemptNumber) => {
  console.log(`Reconnected after ${attemptNumber} attempts`);
  document.body.style.borderTop = "3px solid green";
  loadVideoList();
});

lastFrameReceivedTime = null;
fetchesPerSecond = 0;
frameCpt = 0;

// --- Video Frame WebSocket ---
socket.on("video_frame", (data) => {
  frame_bytes = data["frame_bytes"];
  is_camera_pointing_inside_counter = data["is_camera_pointing_inside_counter"];
  document.getElementById("stat-fps").textContent = data["fps"] ?? "-";
  document.getElementById("stat-dps").textContent = data["dps"] ?? "-";
  document.getElementById("stat-cats").textContent = data["num_cats"] > 0 ? data["num_cats"] : "-";
  document.getElementById("stat-humans").textContent = data["num_humans"] || "-";
  document.getElementById("stat-human-at-center").textContent = data["is_camera_pointing_at_human"] ? "🚫" : "-";
  document.getElementById("stat-counter").textContent = is_camera_pointing_inside_counter ? "✅" : "-";
  document.getElementById("stat-cat-at-center").textContent = data["is_camera_pointing_at_cat"] ? "✅" : "-";
  document.getElementById("stat-cat-confidence").textContent = data["cat_confidence"] != null ? `${(data["cat_confidence"] * 100).toFixed(0)}%` : "-";

  if (
    lastFrameReceivedTime == null ||
    Date.now() - lastFrameReceivedTime >= 1000
  ) {
    lastFrameReceivedTime = Date.now();
    fetchesPerSecond = frameCpt;
    frameCpt = 0;
  }
  ++frameCpt;
  document.getElementById("stats-fetches-per-second").textContent = fetchesPerSecond;
  const blob = new Blob([frame_bytes], { type: "image/jpeg" });
  const url = URL.createObjectURL(blob);
  document.getElementById("locked-on-target").style.display = data["num_cats"] > 0
    ? "block"
    : "none";
  document.getElementById("camera-pointing-inside-counter").style.display = is_camera_pointing_inside_counter
    ? "block"
    : "none";

  const img = new Image();
  img.onload = function () {
    videoCtx.drawImage(img, 0, 0, videoCanvas.width, videoCanvas.height);
    URL.revokeObjectURL(url);
  };
  img.src = url;
  socket.emit("get_frame");
});

// --- Save Video Response ---
socket.on("save_video_response", (data) => {
  console.log("Video saved successfully");
  loadVideoList();
});

// --- Saving Training Images State ---
socket.on("saving_training_images_state", (data) => {
  if (data.enabled !== undefined) {
    const banner = document.getElementById("trainingBanner");
    if (banner) {
      if (data.enabled) {
        banner.classList.add("active");
      } else {
        banner.classList.remove("active");
      }
    }
    console.log(
      "Training images saving:",
      data.enabled ? "enabled" : "disabled",
    );
  } else if (data.error) {
    console.error("Error updating training images state:", data.error);
  }
});

setInterval(() => {
  const mouse = state.canvas.mouse;
  if (!mouse.latestPos || !mouse.isPressed) {
    return;
  }
  const newPos = {
    x: enableX.checked ? mouse.latestPos.x : rect.width / 2,
    y: enableY.checked ? mouse.latestPos.y : rect.height / 2,
  };
  if (state.canvas.clickMode == "relative") {
    if (
      !mouse.lastSentPos ||
      newPos.x !== mouse.lastSentPos.x ||
      newPos.y !== mouse.lastSentPos.y
    ) {
      socket.emit("set_servo_coords_from_canvas", {
        x: newPos.x / rect.width,
        y: newPos.y / rect.height,
      });
      mouse.lastSentPos = mouse.lastSentPos || {};
      mouse.lastSentPos.x = newPos.x;
      mouse.lastSentPos.y = newPos.y;
    }
  }
}, COORD_SEND_RATE_MS);
