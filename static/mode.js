// Mode management state
const modeState = {
  configLoaded: false,
};

if (state.canvas.clickMode === "relative") {
  document.getElementById("click_mode_relative").checked = true;
} else if (state.canvas.clickMode === "absolute") {
  document.getElementById("click_mode_absolute").checked = true;
}

// Add event listeners for mode change
document
  .getElementById("mode_manual")
  .addEventListener("change", updateModeConfig);
document
  .getElementById("mode_sentinel")
  .addEventListener("change", updateModeConfig);

// Initialize mode from config
function initModeFromConfig(config) {
  modeState.configLoaded = true;
  modeState.mode = config.mode;
  modeState.sentinel_speed_ns_per_sec = config.sentinel_speed_ns_per_sec;
  renderModePanel();
}

// Render mode panel based on current state
const renderModePanel = () => {
  const el = (id) => document.getElementById(id);
  const manualRadio = el("mode_manual");
  const sentinelRadio = el("mode_sentinel");
  const sentinelParams = el("sentinel_params");

  if (!modeState.configLoaded) {
    manualRadio.disabled = true;
    sentinelRadio.disabled = true;
    return;
  }

  manualRadio.disabled = false;
  sentinelRadio.disabled = false;

  // Set checked state
  if (modeState.mode === "manual") {
    manualRadio.checked = true;
    sentinelParams.style.display = "none";
  } else if (modeState.mode === "sentinel") {
    sentinelRadio.checked = true;
    sentinelParams.style.display = "block";
  }
  el("sentinel_speed_ns_per_sec").value = modeState.sentinel_speed_ns_per_sec;
};

function updateModeConfig() {
  mode = document.querySelector('input[name="mode"]:checked').value;

  const modeData = {
    mode: mode,
    sentinel_speed_ns_per_sec: document.getElementById(
      "sentinel_speed_ns_per_sec",
    ).value,
  };

  console.log(modeData);

  console.log(`Sending mode config ${modeData}`);
  socket.emit("change_mode", modeData);
  socket.once("config", initModeFromConfig);
}

function onClickModeChanged() {
  const clickMode = document.querySelector(
    'input[name="click_mode"]:checked',
  ).value;
  state.canvas.clickMode = clickMode;
  localStorage.setItem("clickMode", clickMode);
  state.canvas.mouse.lastSentPos = null;
}
