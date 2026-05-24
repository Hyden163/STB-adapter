const artworkPath = document.getElementById("artworkPath");
const artworkUpload = document.getElementById("artworkUpload");
const templateFile = document.getElementById("templateFile");
const descriptionFile = document.getElementById("descriptionFile");
const headerClient = document.getElementById("headerClient");
const headerTitle = document.getElementById("headerTitle");
const headerSpot = document.getElementById("headerSpot");
const headerDate = document.getElementById("headerDate");
const previewBtn = document.getElementById("previewBtn");
const previewPanel = document.getElementById("previewPanel");
const previewGrid = document.getElementById("previewGrid");
const outputDirPath = document.getElementById("outputDirPath");
const pickOutputDirBtn = document.getElementById("pickOutputDirBtn");
const outputName = document.getElementById("outputName");
const LAST_EXPORT_DIR_KEY = "stb_last_export_dir";
const confirmBtn = document.getElementById("confirmBtn");
const rejectBtn = document.getElementById("rejectBtn");
const summaryBtn = document.getElementById("summaryBtn");
const summaryCols = document.getElementById("summaryCols");
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("result");

let currentJobId = null;
let previewTimer = null;

const PREVIEW_TIMEOUT_MS = 8 * 60 * 1000;

function setWorkflowStep(activeStep) {
  document.querySelectorAll(".step[data-step]").forEach((el) => {
    const n = parseInt(el.dataset.step, 10);
    el.classList.toggle("is-active", n === activeStep);
    el.classList.toggle("is-done", n < activeStep);
    const numEl = el.querySelector(".step-num");
    if (numEl) numEl.textContent = String(n).padStart(2, "0");
  });
}

function bindFileNameDisplay(inputEl, nameEl, dropEl) {
  if (!inputEl || !nameEl) return;
  inputEl.addEventListener("change", () => {
    const files = inputEl.files;
    if (!files?.length) {
      nameEl.hidden = true;
      nameEl.textContent = "";
      dropEl?.classList.remove("has-file");
      return;
    }
    if (inputEl.webkitdirectory && files.length > 1) {
      nameEl.textContent = `已选 ${files.length} 个文件`;
    } else {
      nameEl.textContent = files[0].name;
    }
    nameEl.hidden = false;
    dropEl?.classList.add("has-file");
  });
}

bindFileNameDisplay(
  artworkUpload,
  document.getElementById("artworkUploadName"),
  artworkUpload?.closest(".file-drop")
);
bindFileNameDisplay(
  templateFile,
  document.getElementById("templateFileName"),
  templateFile?.closest(".file-drop")
);
bindFileNameDisplay(
  descriptionFile,
  document.getElementById("descriptionFileName"),
  descriptionFile?.closest(".file-drop")
);

setWorkflowStep(1);

function showStatus(msg, type = "loading") {
  statusEl.className = `status ${type}`;
  statusEl.textContent = msg;
  statusEl.classList.remove("hidden");
}

function hideStatus() {
  statusEl.classList.add("hidden");
}

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

async function parseApiResponse(res) {
  const text = await res.text();
  if (!text || !text.trim()) {
    throw new Error(
      `服务器返回空响应 (HTTP ${res.status})。请启动「分镜适配」应用，并访问 http://127.0.0.1:8765`
    );
  }
  try {
    return JSON.parse(text);
  } catch (_) {
    const snippet = text.trim().slice(0, 200).replace(/\s+/g, " ");
    throw new Error(
      `服务器返回非 JSON (HTTP ${res.status}): ${snippet}`
    );
  }
}

function buildFormData() {
  const form = new FormData();
  form.append("artwork_path", artworkPath.value.trim());
  form.append("template", templateFile.files[0]);
  form.append("description", descriptionFile.files[0]);
  form.append("header_client", headerClient.value.trim());
  form.append("header_title", headerTitle.value.trim());
  form.append("header_spot", headerSpot.value.trim());
  form.append("header_date", headerDate.value.trim());
  if (artworkUpload.files.length > 0) {
    for (const f of artworkUpload.files) {
      form.append("artwork_files", f, f.webkitRelativePath || f.name);
    }
  }
  return form;
}

function validateInputs() {
  if (!templateFile.files[0]) {
    showStatus("请选择模版文件", "error");
    return false;
  }
  if (!descriptionFile.files[0]) {
    showStatus("请选择分镜描述文件", "error");
    return false;
  }
  const hasPath = artworkPath.value.trim().length > 0;
  const hasUpload = artworkUpload.files.length > 0;
  if (!hasPath && !hasUpload) {
    showStatus("请填写画稿文件夹路径或上传画稿", "error");
    return false;
  }
  return true;
}

function renderWarnings(warnings) {
  if (!warnings?.length) return "";
  let html = `<p>提示 (${warnings.length}):</p><ul>`;
  warnings.forEach((w) => {
    html += `<li>${escapeHtml(w)}</li>`;
  });
  html += "</ul>";
  return html;
}

function previewLabelHtml(item) {
  const raw = item.label || "";
  if (/^归总第\d+页\s*$/.test(raw.trim())) {
    return `<span class="preview-label-page">${escapeHtml(raw.trim())}</span>`;
  }
  const m = raw.match(/^(第\d+页)\s*·\s*(.+)$/i);
  if (m) {
    const shots = m[2].replace(/shot/gi, "SHOT");
    return `<span class="preview-label-page">${escapeHtml(m[1])}</span><span class="preview-label-sep"> · </span><span class="preview-label-shots">${escapeHtml(shots)}</span>`;
  }
  const page = `第${item.page_number || 1}页`;
  const shot = item.shot_number
    ? `SHOT${String(item.shot_number).padStart(2, "0")}`
    : "";
  if (shot) {
    return `<span class="preview-label-page">${escapeHtml(page)}</span><span class="preview-label-sep"> · </span><span class="preview-label-shots">${escapeHtml(shot)}</span>`;
  }
  return `<span class="preview-label-page">${escapeHtml(page)}</span>`;
}

function fillPreviewHeaderMeta() {
  const meta = document.getElementById("previewHeaderMeta");
  if (!meta) return;
  const fields = [
    ["Client", headerClient?.value?.trim()],
    ["Title", headerTitle?.value?.trim()],
    ["Spot", headerSpot?.value?.trim()],
    ["Date", headerDate?.value?.trim()],
  ].filter(([, v]) => v);
  if (!fields.length) {
    meta.classList.add("hidden");
    meta.innerHTML = "";
    return;
  }
  meta.innerHTML = fields
    .map(
      ([k, v]) =>
        `<div><dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd></div>`
    )
    .join("");
  meta.classList.remove("hidden");
}

function showPreview(data) {
  currentJobId = data.job_id;
  previewGrid.innerHTML = "";
  fillPreviewHeaderMeta();
  const images = data.preview_images || [];
  if (!images.length) {
    previewGrid.innerHTML =
      "<p class='hint'>未生成预览图（填充可能已完成）。请查看下方提示，或确认 Keynote 权限后重试；也可直接确认导出。</p>";
  } else {
    images.forEach((item) => {
      const card = document.createElement("div");
      card.className = "preview-card film-frame";
      const alt = item.label || `第${item.page_number || 1}页`;
      card.innerHTML = `
        <div class="preview-label">${previewLabelHtml(item)}</div>
        <img src="${escapeHtml(item.url)}" alt="${escapeHtml(alt)}" loading="lazy">
      `;
      previewGrid.appendChild(card);
    });
  }
  previewPanel.classList.remove("hidden");
  setWorkflowStep(3);
  restoreLastExportDir();
  previewPanel.scrollIntoView({ behavior: "smooth", block: "start" });
}

function stopPreviewProgress() {
  if (previewTimer) {
    clearInterval(previewTimer);
    previewTimer = null;
  }
}

function isPreviewFinished(data) {
  return (
    data.step === "done" ||
    data.step === "error" ||
    data.status === "awaiting_confirm" ||
    data.status === "failed"
  );
}

async function pollPreviewJob(jobId, controller) {
  while (true) {
    if (controller.signal.aborted) throw new DOMException("Aborted", "AbortError");
    const res = await fetch(`/api/preview/${jobId}/status`, {
      signal: controller.signal,
    });
    const data = await parseApiResponse(res);
    if (data.message) {
      showStatus(data.message);
    }
    if (isPreviewFinished(data)) {
      return data;
    }
    await new Promise((r) => setTimeout(r, 1000));
  }
}

previewBtn.addEventListener("click", async () => {
  if (!validateInputs()) return;

  previewBtn.disabled = true;
  setWorkflowStep(2);
  showStatus("正在上传文件…");

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), PREVIEW_TIMEOUT_MS);

  try {
    const res = await fetch("/api/preview", {
      method: "POST",
      body: buildFormData(),
      signal: controller.signal,
    });
    const startData = await parseApiResponse(res);

    if (!res.ok || !startData.job_id) {
      showStatus(startData.error || "无法启动预览任务", "error");
      return;
    }

    currentJobId = startData.job_id;
    showStatus(startData.message || "任务已开始…");

    const data = await pollPreviewJob(startData.job_id, controller);

    const fillFailed =
      !data.ok ||
      (data.filled_image_count !== undefined && data.filled_image_count === 0);

    if (fillFailed) {
      showStatus(data.error || "画稿未能填入模版", "error");
      resultEl.classList.remove("hidden");
      resultEl.className = "result error";
      resultEl.innerHTML = renderWarnings(data.warnings);
      if (data.preview_images?.length) {
        showPreview(data);
      } else {
        previewPanel.classList.add("hidden");
      }
      return;
    }

    showPreview(data);
    hideStatus();
    resultEl.classList.remove("hidden");
    resultEl.className = "result ok";
    const imgN = data.filled_image_count ?? "?";
    const txtN = data.filled_text_count ?? "?";
    const previewNote = data.preview_export_ok
      ? ""
      : "（预览图未导出，填充已完成，可尝试确认导出）";
    const htmlLink = data.html_storyboard_url
      ? `<p><a href="${data.html_storyboard_url}" target="_blank" rel="noopener">在浏览器中打开 HTML 分镜页</a>（影院主题，含逐镜画稿与描述）</p>`
      : "";
    resultEl.innerHTML = `<p><strong>预览任务完成${previewNote}</strong> — 已替换 <strong>${imgN}</strong> 张画稿、<strong>${txtN}</strong> 条描述；共 ${data.shot_count} 张画稿，${data.preview_images?.length || 0} 页预览。请核对每页 4×2 格子后确认导出。</p>${htmlLink}${renderWarnings(data.warnings)}`;
  } catch (err) {
    if (err.name === "AbortError") {
      showStatus(
        "处理超时（超过 8 分钟）。请关闭 Keynote 弹窗、确认自动化权限后重试；Mobil 模版请使用 .key，不要从 Keynote 导出 PPTX。",
        "error"
      );
    } else if (err.message === "Failed to fetch" || err.name === "TypeError") {
      showStatus(
        "无法连接服务器。请启动「分镜适配」应用，并用 http://127.0.0.1:8765 打开页面",
        "error"
      );
    } else {
      showStatus(`请求失败: ${err.message}`, "error");
    }
  } finally {
    clearTimeout(timeoutId);
    stopPreviewProgress();
    previewBtn.disabled = false;
  }
});

function restoreLastExportDir() {
  try {
    const saved = localStorage.getItem(LAST_EXPORT_DIR_KEY);
    if (saved && !outputDirPath.value.trim()) {
      outputDirPath.value = saved;
    }
  } catch (_) {}
}

pickOutputDirBtn.addEventListener("click", async () => {
  pickOutputDirBtn.disabled = true;
  showStatus("请在弹出的窗口中选择文件夹…");
  try {
    const res = await fetch("/api/pick-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        default_path: outputDirPath.value.trim(),
      }),
    });
    const data = await parseApiResponse(res);
    if (data.cancelled) {
      hideStatus();
      return;
    }
    if (!data.ok || !data.path) {
      showStatus(data.error || "未选择文件夹", "error");
      return;
    }
    outputDirPath.value = data.path;
    try {
      localStorage.setItem(LAST_EXPORT_DIR_KEY, data.path);
    } catch (_) {}
    hideStatus();
  } catch (err) {
    showStatus(`选择文件夹失败: ${err.message}`, "error");
  } finally {
    pickOutputDirBtn.disabled = false;
  }
});

summaryBtn.addEventListener("click", async () => {
  if (!currentJobId) {
    showStatus("请先生成预览", "error");
    return;
  }
  const cols = parseInt(summaryCols?.value ?? "6", 10);
  if (![6, 7, 8].includes(cols)) {
    showStatus("每行格数请选择 6、7 或 8", "error");
    summaryCols?.focus();
    return;
  }

  summaryBtn.disabled = true;
  showStatus("正在生成归总页并导出预览（Keynote 可能需要数十秒）…");

  try {
    const res = await fetch("/api/summary", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_id: currentJobId,
        cols_per_row: cols,
      }),
    });
    const data = await parseApiResponse(res);

    if (!data.ok && !data.preview_images?.length) {
      showStatus(data.error || "归总页生成失败", "error");
      resultEl.classList.remove("hidden");
      resultEl.className = "result error";
      resultEl.innerHTML = renderWarnings(data.warnings);
      return;
    }

    showPreview({
      job_id: data.job_id,
      preview_images: data.preview_images,
      shot_count: data.shot_count,
      warnings: data.warnings,
    });
    hideStatus();
    resultEl.classList.remove("hidden");
    resultEl.className = "result ok";
    const htmlLink = data.html_storyboard_url
      ? `<p><a href="${data.html_storyboard_url}" target="_blank" rel="noopener">在浏览器中打开 HTML 分镜页</a></p>`
      : "";
    const pageN = data.preview_images?.length || 0;
    resultEl.innerHTML = `<p><strong>归总页已生成</strong> — 共 ${data.shot_count} 张画稿，当前预览 ${pageN} 页（含分镜页与归总页）。请核对后导出。</p>${htmlLink}${renderWarnings(data.warnings)}`;
  } catch (err) {
    showStatus(`请求失败: ${err.message}`, "error");
  } finally {
    summaryBtn.disabled = false;
  }
});

confirmBtn.addEventListener("click", async () => {
  if (!currentJobId) {
    showStatus("请先生成预览", "error");
    return;
  }
  const exportDir = outputDirPath.value.trim();
  if (!exportDir) {
    showStatus("请填写导出文件夹路径", "error");
    outputDirPath.focus();
    return;
  }

  confirmBtn.disabled = true;
  showStatus("正在导出文件…");

  try {
    const res = await fetch("/api/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_id: currentJobId,
        output_dir: exportDir,
        output_name: outputName.value.trim() || "分镜",
      }),
    });
    const data = await parseApiResponse(res);

    if (!data.ok) {
      showStatus(data.error || "导出失败", "error");
      resultEl.classList.remove("hidden");
      resultEl.innerHTML = renderWarnings(data.warnings);
      return;
    }

    try {
      localStorage.setItem(LAST_EXPORT_DIR_KEY, exportDir);
    } catch (_) {}
    hideStatus();
    resultEl.classList.remove("hidden");
    resultEl.className = "result ok";
    resultEl.innerHTML = `
      <p><strong>导出成功</strong></p>
      <p>文件名: <code>${escapeHtml(data.export_filename)}</code></p>
      <p>路径: <code>${escapeHtml(data.export_path)}</code></p>
      ${renderWarnings(data.warnings)}
    `;
  } catch (err) {
    showStatus(`请求失败: ${err.message}`, "error");
  } finally {
    confirmBtn.disabled = false;
  }
});

rejectBtn.addEventListener("click", async () => {
  if (currentJobId) {
    try {
      const res = await fetch("/api/reject", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job_id: currentJobId }),
      });
      await parseApiResponse(res);
    } catch (_) {}
  }
  currentJobId = null;
  previewPanel.classList.add("hidden");
  previewGrid.innerHTML = "";
  resultEl.classList.add("hidden");
  hideStatus();
  outputName.value = "";
  outputDirPath.value = "";
  setWorkflowStep(1);
  document.querySelectorAll(".file-drop").forEach((d) => d.classList.remove("has-file"));
  document.querySelectorAll(".file-name").forEach((el) => {
    el.hidden = true;
    el.textContent = "";
  });
});

async function checkServer() {
  if (location.protocol === "file:") {
    showStatus(
      "请启动「分镜适配」后访问 http://127.0.0.1:8765 ，不要直接打开本地 HTML 文件",
      "error"
    );
    previewBtn.disabled = true;
    return;
  }
  try {
    const res = await fetch("/api/health", { signal: AbortSignal.timeout(4000) });
    if (!res.ok) throw new Error("bad health");
  } catch (_) {
    showStatus(
      "本地服务未运行。请启动「分镜适配」应用，然后用 http://127.0.0.1:8765 打开本页",
      "error"
    );
    previewBtn.disabled = true;
  }
}

checkServer();
