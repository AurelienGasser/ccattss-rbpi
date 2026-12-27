function redrawCanvas() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  drawCrosshair();
  if (state.canvas.clickMode == "relative" && state.canvas.mouse.lastSentPos) {
    drawCircle(
      state.canvas.mouse.lastSentPos.x,
      state.canvas.mouse.lastSentPos.y,
    );
  }
  if (state.identifyMode.isActive) {
    drawTempCounterPolygons();
  } else {
    if (document.getElementById("showCounters").checked) {
      drawSavedCounterPolygons();
    }
  }
}

const drawTempCounterPolygons = () => {
  if (state.identifyMode.currentPoints.length > 0) {
    const fillColor =
      state.identifyMode.selectedCounter == 1
        ? "rgba(0, 122, 255, 0.3)"
        : "rgba(40, 167, 69, 0.3)";
    const strokeColor =
      state.identifyMode.selectedCounter == 1 ? "#007bff" : "#28a745";
    drawCounterPolygon(
      state.identifyMode.currentPoints,
      fillColor,
      strokeColor,
    );
  }
};

const getCoords = (servoCoords) => {
  deltaPan = servoCoords.pan - state.servo.pan;
  deltaTilt = servoCoords.tilt - state.servo.tilt;
  angleXDeg = deltaPan / state.server.servo.panPerDeg;
  angleYDeg = deltaTilt / state.server.servo.tiltPerDeg;
  angleXRad = (angleXDeg * Math.PI) / 180;
  angleYRad = (angleYDeg * Math.PI) / 180;
  [deltaXLorePx, deltaYLorePx] = getDeltaLorePxFromAngleDeltaRad(
    angleXRad,
    angleYRad,
  );
  deltaXPercent = deltaXLorePx / state.server.image.widthPx;
  deltaYPercent = deltaYLorePx / state.server.image.heightPx;
  const rect = canvas.getBoundingClientRect();
  return {
    x: rect.width / 2 - deltaXPercent * rect.width,
    y: rect.height / 2 + deltaYPercent * rect.height,
  };
};

const multiplierX = 1000;
const multiplierY = 1000;

const getDeltaLorePxFromAngleDeltaRad = (panDeltaRad, tiltDeltaRad) => {
  const customB = state.focalLengthAdjust.x;
  const customA = state.focalLengthAdjust.y;
  const L = customA * multiplierX;
  const l = customB * multiplierY;
  const f = state.server.camera.focalLengthPx;
  return [get_D(f, l, L, panDeltaRad), get_D(f, 0, 0, tiltDeltaRad)];
};

const get_D = (f, l, L, alpha) => {
  return (f + l) * Math.tan(alpha) + L * (1 / Math.cos(alpha) - 1);
};

const drawSavedCounterPolygons = () => {
  const counters = state.server.counters;
  if (!counters) return;
  for (const { name, coords } of counters) {
    const interpolatedPoints = [
      getCoords(coords.bottomLeft),
      getCoords(coords.bottomRight),
      getCoords(coords.topRight),
      getCoords(coords.topLeft),
    ];
    const color = true ? "rgba(0, 122, 255, 0.2)" : "rgba(40, 167, 69, 0.2)";
    const strokeColor = true ? "#007bff" : "#28a745";
    drawCounterPolygon(interpolatedPoints, color, strokeColor);
  }
};

const invertPan = (pan) => {
  return 100000000 - pan;
};

const drawCounterPolygon = (points, fillColor, strokeColor) => {
  if (points.length === 0) return;

  ctx.beginPath();

  // Draw lines connecting points
  ctx.moveTo(points[0].x, points[0].y);
  for (let i = 1; i < points.length; i++) {
    ctx.lineTo(points[i].x, points[i].y);
  }

  // Close polygon if 4 points
  if (points.length === 4) {
    ctx.closePath();
    ctx.fillStyle = fillColor;
    ctx.fill();
  }

  ctx.strokeStyle = strokeColor;
  ctx.lineWidth = 2;
  ctx.stroke();

  // Draw points
  points.forEach((point, idx) => {
    ctx.beginPath();
    ctx.arc(point.x, point.y, 6, 0, 2 * Math.PI);
    ctx.fillStyle = strokeColor;
    ctx.fill();
    ctx.strokeStyle = "white";
    ctx.lineWidth = 2;
    ctx.stroke();

    // Draw point number
    ctx.fillStyle = "white";
    ctx.font = "12px Arial";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText((idx + 1).toString(), point.x, point.y);
  });
};

const drawCrosshair = () => {
  if (!enableCrosshair.checked) return;

  const centerX = canvas.width / 2;
  const centerY = canvas.height / 2;
  const size = 20; // Half-length of each line in the X

  ctx.beginPath();
  // Draw X crosshair
  ctx.moveTo(centerX - size, centerY - size);
  ctx.lineTo(centerX + size, centerY + size);
  ctx.moveTo(centerX + size, centerY - size);
  ctx.lineTo(centerX - size, centerY + size);

  ctx.strokeStyle = "rgba(255, 0, 0, 0.7)";
  ctx.lineWidth = 2;
  ctx.stroke();
};

function drawCircle(x, y) {
  // Clear the entire canvas before drawing a new circle
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  // Draw crosshair first (so it's behind the circle)
  drawCrosshair();

  // Begin a new path
  ctx.beginPath();

  // Draw the circle
  ctx.arc(x, y, 20, 0, 2 * Math.PI, false); // 20px radius

  // Style the circle
  ctx.fillStyle = "rgba(0, 122, 255, 0.7)";
  ctx.fill();
  ctx.lineWidth = 2;
  ctx.strokeStyle = "#0062cc";
  ctx.stroke();
}

// Draw initial crosshair on page load
drawCrosshair();
