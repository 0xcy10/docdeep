async function startScan(formEl, state) {
  state.loading = true;
  state.error = "";
  try {
    const formData = new FormData(formEl);
    const response = await fetch("/api/scan", { method: "POST", body: formData });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Scan request failed");
    }
    window.location.href = data.live_url;
  } catch (err) {
    state.error = err.message || "Unexpected scan error";
  } finally {
    state.loading = false;
  }
}

function copyText(value) {
  navigator.clipboard.writeText(value).catch(() => {
    // Clipboard permissions can fail in limited browser contexts.
  });
}

async function pollLiveTask() {
  const card = document.getElementById("live-task-card");
  if (!card) return;

  const taskId = card.dataset.taskId;
  const progressBar = card.querySelector(".progress-bar");
  const statusEl = document.getElementById("live-status");

  const tick = async () => {
    try {
      const resp = await fetch(`/api/scan/${taskId}`);
      if (!resp.ok) return;
      const task = await resp.json();
      progressBar.style.width = `${task.progress || 0}%`;
      statusEl.textContent = `${task.message || task.status} (${task.progress || 0}%)`;

      if (task.status === "completed" && task.scan_id) {
        window.location.href = `/results/${task.scan_id}`;
        return;
      }
      if (task.status === "failed") {
        statusEl.textContent = `Scan failed: ${task.error || "unknown error"}`;
        return;
      }
      setTimeout(tick, 1200);
    } catch {
      setTimeout(tick, 2000);
    }
  };

  tick();
}

document.addEventListener("DOMContentLoaded", pollLiveTask);
