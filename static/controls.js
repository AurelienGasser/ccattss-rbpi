const renderControls = () => {
  renderPositionsTable();
};

// Track spacebar state for training images
let spacebarPressed = false;

// Set up spacebar handlers for saving training images
document.addEventListener("keydown", (e) => {
  if (e.code === "Space" && !spacebarPressed) {
    e.preventDefault();
    spacebarPressed = true;
    socket.emit("set_saving_training_images", { enabled: true });
    document.getElementById("trainingBanner").classList.add("active");
  }
});

document.addEventListener("keyup", (e) => {
  if (e.code === "Space" && spacebarPressed) {
    e.preventDefault();
    spacebarPressed = false;
    socket.emit("set_saving_training_images", { enabled: false });
    document.getElementById("trainingBanner").classList.remove("active");
  }
});

// Set up 'x' key handler for saving single frame
document.addEventListener("keydown", (e) => {
  if (e.code === "KeyX") {
    e.preventDefault();
    socket.emit("save_single_frame");
    console.log("Saving single frame...");

    // Show the frame saved alert
    const alert = document.getElementById("frameSavedAlert");
    alert.classList.add("fade-out");
    alert.classList.add("show");

    setTimeout(() => {
      alert.classList.remove("show", "fade-out");
    }, 300); // Wait for fade-out animation to complete
  }
});

const CORNER_KEYS = ["bottomLeft", "topLeft", "topRight", "bottomRight"];

function renderPositionsTable() {
  const counters = state.server.counters;
  const tbody = document.getElementById("positionsBody");
  tbody.innerHTML = "";

  if (!counters) {
    return;
  }

  counters.forEach(({name, coords}) => {
    CORNER_KEYS.forEach((corner, i) => {
      const pos = coords && coords[corner];
      const row = tbody.insertRow();

      if (i === 0) {
        const nameCell = row.insertCell(0);
        nameCell.textContent = name;
        nameCell.rowSpan = CORNER_KEYS.length;
        nameCell.style.verticalAlign = "middle";
        nameCell.style.fontWeight = "bold";
      }

      row.insertCell(-1).textContent = corner;

      const posCell = row.insertCell(-1);
      posCell.style.fontFamily = "monospace";
      posCell.style.fontSize = "11px";
      posCell.textContent = pos ? `${pos.pan} / ${pos.tilt}` : "—";
      if (posCell.textContent != '-' && state.servo.pan) {
        posCell.textContent += ` (${pos.pan - state.servo.pan} / ${pos.tilt - state.servo.tilt})`
      }

      const btnCell = row.insertCell(-1);
      btnCell.style.whiteSpace = "nowrap";

      const goBtn = document.createElement("button");
      goBtn.textContent = "Go";
      goBtn.title = pos ? `pan: ${pos.pan}, tilt: ${pos.tilt}` : "No position saved";
      goBtn.disabled = !pos;
      goBtn.style.marginRight = "4px";
      goBtn.onclick = () => {
        socket.emit("set_servo_coords", { pan: pos.pan, tilt: pos.tilt });
      };
      btnCell.appendChild(goBtn);

      const setBtn = document.createElement("button");
      setBtn.textContent = "Set pos";
      setBtn.title = "Save current servo position to this corner";
      setBtn.onclick = () => {
        socket.emit("update_counter_corner", {
          counter_name: name,
          corner,
          pan: state.servo.pan,
          tilt: state.servo.tilt,
        });
      };
      btnCell.appendChild(setBtn);
    });
  });

  document.getElementById("positionsTable").style.display = "block";
}

function setServoPosition() {
  const pan = parseInt(document.getElementById("servo_pan_input").value, 10);
  const tilt = parseInt(document.getElementById("servo_tilt_input").value, 10);
  if (isNaN(pan) || isNaN(tilt)) return;
  socket.emit("set_servo_coords", { pan: pan, tilt: tilt });
}

const servoCenter = () => {
  socket.emit("servo_center");
};

const spray = () => {
  socket.emit("spray", { spray_sec: parseFloat(document.getElementById('spray_sec').value) });
};
