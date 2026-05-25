const materialRoot = document.getElementById("materialRoot");
const pickMaterialBtn = document.getElementById("pickMaterialBtn");
const materialPickHint = document.getElementById("materialPickHint");
const materialResolved = document.getElementById("materialResolved");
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
let materialReady = false;
let pickingMaterialFolder = false;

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

setWorkflowStep(1);

function showMaterialPickHint(msg, isError = false) {
  if (!materialPickHint) return;
  materialPickHint.textContent = msg;
  materialPickHint.classList.remove("hidden", "is-error");
  if (isError) materialPickHint.classList.add("is-error");
}

function hideMaterialPickHint() {
  materialPickHint?.classList.add("hidden");
}

function showStatus(msg, type = "loading") {
  if (!statusEl) {
    showMaterialPickHint(msg, type === "error");
    return;
  }
  statusEl.className = `status ${type}`;
  statusEl.textContent = msg;
  statusEl.classList.remove("hidden");
  statusEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function hideStatus() {
  statusEl?.classList.add("hidden");
}

async function ensureServerOnline() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 4000);
  try {
    const res = await fetch("/api/health", { signal: controller.signal });
    return res.ok;
  } catch (_) {
    return false;
  } finally {
    clearTimeout(timer);
  }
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

function clearMaterialResolvedWarn() {
  document.getElementById("materialResolvedWarn")?.remove();
}

function renderMaterialResolved(data) {
  if (!materialResolved) return;
  clearMaterialResolvedWarn();
  if (!data?.ok) {
    materialResolved.classList.add("hidden");
    materialResolved.innerHTML = "";
    materialReady = false;
    return;
  }
  materialReady = true;
  materialResolved.classList.remove("hidden");
  let html = "";
  html += `<div><dt>画稿 <span class="label-en">Artwork</span></dt><dd>${escapeHtml(data.artwork_dir)}</dd></div>`;
  html += `<div><dt>模版 <span class="label-en">Template</span></dt><dd>${escapeHtml(data.template_path)}</dd></div>`;
  html += `<div><dt>描述 <span class="label-en">Script</span></dt><dd>${escapeHtml(data.description_path)}</dd></div>`;
  materialResolved.innerHTML = html;
  if (data.warnings?.length) {
    const warn = document.createElement("div");
    warn.id = "materialResolvedWarn";
    warn.className = "hint";
    warn.innerHTML = renderWarnings(data.warnings);
    materialResolved.after(warn);
  }
}

async function resolveMaterialPath(path) {
  const trimmed = (path || "").trim();
  if (!trimmed) {
    materialReady = false;
    renderMaterialResolved(null);
    return null;
  }
  const res = await fetch("/api/resolve-material", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ material_root: trimmed }),
  });
  const data = await parseApiResponse(res);
  if (!data.ok) {
    materialReady = false;
    renderMaterialResolved(null);
    showStatus(data.error || "分镜素材文件夹不符合约定", "error");
    return null;
  }
  renderMaterialResolved(data);
  return data;
}

let resolveDebounce = null;
materialRoot?.addEventListener("change", () => {
  clearTimeout(resolveDebounce);
  resolveDebounce = setTimeout(() => resolveMaterialPath(materialRoot.value), 400);
});
materialRoot?.addEventListener("blur", () => resolveMaterialPath(materialRoot.value));

async function requestPickFolder(url, defaultPath) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 320000);
  try {
    return await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ default_path: defaultPath || "" }),
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}

async function handlePickMaterialFolder(ev) {
  ev?.preventDefault?.();
  if (pickingMaterialFolder) return;
  if (!pickMaterialBtn) {
    showMaterialPickHint("页面未加载完整，请硬刷新 (Cmd+Shift+R)", true);
    return;
  }
  pickingMaterialFolder = true;
  const prevLabel = pickMaterialBtn.textContent;
  pickMaterialBtn.disabled = true;
  pickMaterialBtn.textContent = "选择中…";
  showMaterialPickHint("正在连接本地服务…");
  showStatus(
    "请在 Finder 弹出的对话框中选择分镜素材文件夹（若被浏览器挡住，请点 Dock 中的 Finder）…"
  );

  if (!(await ensureServerOnline())) {
    const offlineMsg =
      "本地服务未启动。请双击「启动分镜适配.command」或运行 ./run.sh，再刷新本页。";
    showMaterialPickHint(offlineMsg, true);
    showStatus(offlineMsg, "error");
    pickMaterialBtn.disabled = false;
    pickMaterialBtn.textContent = prevLabel;
    return;
  }

  showMaterialPickHint("等待 Finder 对话框…");
  try {
    const res = await requestPickFolder(
      "/api/pick-material-folder",
      materialRoot?.value?.trim() || ""
    );
    const data = await parseApiResponse(res);
    if (data.cancelled) {
      hideMaterialPickHint();
      hideStatus();
      return;
    }
    if (!data.ok) {
      const extra = data.warnings?.length
        ? ` ${data.warnings.join(" ")}`
        : "";
      const errMsg = (data.error || "未能识别分镜素材") + extra;
      showMaterialPickHint(errMsg, true);
      showStatus(errMsg, "error");
      if (data.path && materialRoot) materialRoot.value = data.path;
      return;
    }
    if (materialRoot) materialRoot.value = data.path;
    renderMaterialResolved(data);
    showMaterialPickHint("已选择素材文件夹");
    hideStatus();
  } catch (err) {
    const msg =
      err.name === "AbortError"
        ? "选择文件夹超时，请重试或手动粘贴路径"
        : err.message;
    showMaterialPickHint(`选择失败: ${msg}`, true);
    showStatus(`选择文件夹失败: ${msg}`, "error");
  } finally {
    pickingMaterialFolder = false;
    pickMaterialBtn.disabled = false;
    pickMaterialBtn.textContent = prevLabel;
  }
}

pickMaterialBtn?.addEventListener("click", handlePickMaterialFolder);

function buildFormData() {
  const form = new FormData();
  form.append("material_root", materialRoot?.value?.trim() || "");
  form.append("header_client", headerClient.value.trim());
  form.append("header_title", headerTitle.value.trim());
  form.append("header_spot", headerSpot.value.trim());
  form.append("header_date", headerDate.value.trim());
  return form;
}

async function validateInputs() {
  const path = materialRoot?.value?.trim();
  if (!path) {
    showStatus("请选择分镜素材文件夹", "error");
    materialRoot?.focus();
    return false;
  }
  if (!materialReady) {
    const data = await resolveMaterialPath(path);
    if (!data?.ok) return false;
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
  meta.classList.remove("hidden");
  meta.innerHTML = fields
    .map(
      ([k, v]) =>
        `<div><dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd></div>`
    )
    .join("");
}

function showPreview(data) {
  currentJobId = data.job_id;
  previewPanel.classList.remove("hidden");
  setWorkflowStep(2);
  fillPreviewHeaderMeta();
  previewGrid.innerHTML = "";
  (data.preview_images || []).forEach((item) => {
    const card = document.createElement("div");
    card.className = "preview-card";
    card.innerHTML = `
      <div class="preview-label">${previewLabelHtml(item)}</div>
      <img src="${item.url}?t=${Date.now()}" alt="${escapeHtml(item.label || "")}" loading="lazy">
    `;
    previewGrid.appendChild(card);
  });
}

previewBtn?.addEventListener("click", async () => {
  if (!(await validateInputs())) return;

  previewBtn.disabled = true;
  showStatus("正在提交分镜预览任务…");

  try {
    const res = await fetch("/api/preview", {
      method: "POST",
      body: buildFormData(),
    });
    const data = await parseApiResponse(res);

    if (!data.ok) {
      showStatus(data.error || "预览任务启动失败", "error");
      previewBtn.disabled = false;
      return;
    }

    currentJobId = data.job_id;
    const started = Date.now();
    showStatus("正在填充模版并生成预览（Keynote 可能需要数十秒）…");

    const poll = async () => {
      if (Date.now() - started > PREVIEW_TIMEOUT_MS) {
        showStatus("预览超时，请检查 Keynote 权限后重试", "error");
        previewBtn.disabled = false;
        return;
      }
      const st = await fetch(`/api/preview/${currentJobId}/status`);
      const prog = await parseApiResponse(st);
      if (!prog.ok && prog.error) {
        showStatus(prog.error, "error");
        previewBtn.disabled = false;
        return;
      }
      if (prog.status === "processing") {
        showStatus(prog.message || "处理中…");
        previewTimer = setTimeout(poll, 1500);
        return;
      }
      previewBtn.disabled = false;
      if (prog.status === "failed") {
        showStatus(prog.error || "预览失败", "error");
        resultEl.classList.remove("hidden");
        resultEl.className = "result error";
        resultEl.innerHTML = renderWarnings(prog.warnings);
        return;
      }
      showPreview(prog);
      hideStatus();
      resultEl.classList.remove("hidden");
      resultEl.className = "result ok";
      const imgN = prog.filled_image_count ?? 0;
      const txtN = prog.filled_text_count ?? 0;
      const previewNote =
        prog.preview_export_ok === false
          ? "（模版已填充，预览图导出可能未完成）"
          : "";
      const htmlLink = prog.html_storyboard_url
        ? `<p><a href="${prog.html_storyboard_url}" target="_blank" rel="noopener">在浏览器中打开 HTML 分镜页</a></p>`
        : "";
      resultEl.innerHTML = `<p><strong>预览任务完成${previewNote}</strong> — 已替换 <strong>${imgN}</strong> 张画稿、<strong>${txtN}</strong> 条描述；共 ${prog.shot_count} 张画稿，${prog.preview_images?.length || 0} 页预览。请核对每页 4×2 格子后确认导出。</p>${htmlLink}${renderWarnings(prog.warnings)}`;
    };

    poll();
  } catch (err) {
    showStatus(`请求失败: ${err.message}`, "error");
    previewBtn.disabled = false;
  }
});

pickOutputDirBtn?.addEventListener("click", async () => {
  if (!pickOutputDirBtn) return;
  pickOutputDirBtn.disabled = true;
  showStatus("请在 Finder 弹出的对话框中选择导出文件夹…");
  try {
    const res = await requestPickFolder(
      "/api/pick-folder",
      outputDirPath.value.trim() || localStorage.getItem(LAST_EXPORT_DIR_KEY) || ""
    );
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
    localStorage.setItem(LAST_EXPORT_DIR_KEY, data.path);
    hideStatus();
  } catch (err) {
    showStatus(`选择文件夹失败: ${err.message}`, "error");
  } finally {
    pickOutputDirBtn.disabled = false;
  }
});

summaryBtn?.addEventListener("click", async () => {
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
    showStatus(`归总页失败: ${err.message}`, "error");
  } finally {
    summaryBtn.disabled = false;
  }
});

confirmBtn?.addEventListener("click", async () => {
  if (!currentJobId) {
    showStatus("请先生成预览", "error");
    return;
  }
  const dir = outputDirPath.value.trim();
  if (!dir) {
    showStatus("请选择导出文件夹", "error");
    return;
  }

  confirmBtn.disabled = true;
  showStatus("正在导出…");

  try {
    const res = await fetch("/api/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_id: currentJobId,
        output_name: outputName.value.trim() || "分镜",
        output_dir: dir,
      }),
    });
    const data = await parseApiResponse(res);

    if (!data.ok) {
      showStatus(data.error || "导出失败", "error");
      resultEl.classList.remove("hidden");
      resultEl.className = "result error";
      resultEl.innerHTML = renderWarnings(data.warnings);
      return;
    }

    setWorkflowStep(3);
    hideStatus();
    resultEl.classList.remove("hidden");
    resultEl.className = "result ok";
    resultEl.innerHTML = `<p><strong>导出成功</strong></p><p>文件：${escapeHtml(data.export_path || data.export_filename || "")}</p>${renderWarnings(data.warnings)}`;
  } catch (err) {
    showStatus(`导出失败: ${err.message}`, "error");
  } finally {
    confirmBtn.disabled = false;
  }
});

rejectBtn?.addEventListener("click", async () => {
  if (!currentJobId) return;
  try {
    await fetch("/api/reject", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id: currentJobId }),
    });
  } catch (_) {
    /* ignore */
  }
  currentJobId = null;
  previewPanel.classList.add("hidden");
  setWorkflowStep(1);
  hideStatus();
  resultEl.classList.add("hidden");
});
