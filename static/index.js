const canvas = document.getElementById("myCanvas");
const videoCanvas = document.getElementById("videoCanvas");
let rect = canvas.getBoundingClientRect();
const ctx = canvas.getContext("2d");
const videoCtx = videoCanvas.getContext("2d");
const enableX = document.getElementById("enable_pan");
const enableY = document.getElementById("enable_tilt");
const enableCrosshair = document.getElementById("enable_crosshair");
const panValueElement = document.getElementById("pan_value");
const tiltValueElement = document.getElementById("tilt_value");

let currentPan = 0;
let currentTilt = 0;

const state = {
  canvas: {
    clickMode: localStorage.getItem("clickMode") || "relative",
    mouse: {
      latestPos: null,
      lastSentPos: null,
      isPressed: false,
    },
  },
  servo: {
    pan: null,
    tilt: null,
  },
  identifyMode: {
    isActive: false,
    step: "none",
    selectedCounter: 1,
    currentPoints: [],
  },
  tempCounterConfig: null,
  server: {
    image: {
      widthPx: null,
      heightPx: null,
    },
    camera: {
      focalLengthPx: null,
    },
    servo: {
      panNsPerDeg: null,
      tiltNsPerDeg: null,
    },
    counters: []
  },
  focalLengthAdjust: {
    x: 0,
    y: 0,
  },
};

// Keep both canvases square and sized to fit the viewport (capped at the
// native 540px). The overlay drawing math assumes the internal resolution
// matches the on-screen size, so we sync width/height (internal) with the
// CSS size and refresh the shared `rect` used for coordinate conversions.
const NATIVE_CANVAS_SIZE = 540;
function fitCanvas() {
  const available = window.innerWidth - 24; // breathing room on small screens
  const size = Math.max(200, Math.min(NATIVE_CANVAS_SIZE, Math.round(available)));
  for (const c of [canvas, videoCanvas]) {
    c.style.width = size + "px";
    c.style.height = size + "px";
    c.width = size;
    c.height = size;
  }
  rect = canvas.getBoundingClientRect();
  if (typeof redrawCanvas === "function") redrawCanvas();
}

window.addEventListener("load", fitCanvas);
window.addEventListener("resize", fitCanvas);
window.addEventListener("orientationchange", fitCanvas);

