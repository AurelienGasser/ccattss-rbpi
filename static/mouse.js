canvas.addEventListener("mousedown", (event) => {
  // If in identify mode, add point instead of moving servo
  if (
    state.identifyMode.isActive &&
    state.identifyMode.step == "click-points"
  ) {
    onIdentifyCounterModeCanvasClick(
      state.canvas.mouse.latestPos.x,
      state.canvas.mouse.latestPos.y,
    );
    return;
  }
  state.canvas.mouse.isPressed = true;
});

canvas.addEventListener("mouseup", (event) => {
  const rect = canvas.getBoundingClientRect();
  if (state.canvas.clickMode == "absolute") {
    const delta_x_percent = (event.clientX - rect.left) / rect.width - 0.5;
    const delta_y_percent = (event.clientY - rect.top) / rect.height - 0.5;
    const delta_x_lore_px = delta_x_percent * state.server.image.widthPx;
    const delta_y_lore_px = delta_y_percent * state.server.image.heightPx;
    const angle_x_rad = Math.atan2(
      delta_x_lore_px,
      state.server.camera.focalLengthPx,
    );
    const angle_y_rad = Math.atan2(
      delta_y_lore_px,
      state.server.camera.focalLengthPx,
    );
    const angle_x_deg = (angle_x_rad * 180) / Math.PI;
    const angle_y_deg = (angle_y_rad * 180) / Math.PI;
    const delta_pan = angle_x_deg * state.server.servo.panPerDeg;
    const delta_tilt = angle_y_deg * state.server.servo.tiltPerDeg;
    const newPan = Math.round(state.servo.pan - delta_pan);
    const newTilt = Math.round(state.servo.tilt + delta_tilt);
    socket.emit("set_servo_coords", {
      pan: newPan,
      tilt: newTilt,
    });
    console.log(
      `Mouse down: delta_x_percent=${delta_x_percent.toFixed(3)}, delta_y_percent=${delta_y_percent.toFixed(3)}, angle_x_deg=${angle_x_deg.toFixed(2)}, angle_y_deg=${angle_y_deg.toFixed(2)}, delta_pan=${delta_pan.toFixed(0)}, delta_tilt=${delta_tilt.toFixed(0)},
    state.servo.pan=${state.servo.pan}, state.servo.tilt=${state.servo.tilt},
    new_pan=${newPan}, new_tilt=${newTilt}`,
    );
    return;
  }
});

canvas.addEventListener("mousemove", (event) => {
  // Get mouse position relative to the canvas
  const rect = canvas.getBoundingClientRect();
  state.canvas.mouse.latestPos = {
    x: event.clientX - rect.left,
    y: event.clientY - rect.top,
  };
  redrawCanvas();
});

canvas.addEventListener("mouseup", () => {
  state.canvas.mouse.isPressed = false;
});
canvas.addEventListener("mouseleave", () => {
  state.canvas.mouse.isPressed = false;
});
