(() => {
  const $ = (id) => document.getElementById(id);

  const fields = {
    prep_template: $("prep-template-path"),
    template: $("template-path"),
    png: $("png-path"),
    desc: $("desc-path"),
    correct_desc: $("correct-desc-path"),
    keynote: $("keynote-path"),
    output: $("output-path"),
    desc_keynote: $("desc-keynote-path"),
    paste_source: $("paste-source-path"),
    paste_target: $("paste-target-path"),
  };
  const shotCountEl = $("shot-count");
  const statusText = $("status-text");
  const logEl = $("log");
  const prepareBtn = $("btn-prepare");
  const correctCheckBtn = $("btn-correct-check");
  const correctApplyBtn = $("btn-correct-apply");
  const organizeLabelEl = $("organize-label");
  const organizeTextEl = $("organize-text");
  const organizeExistingEl = $("organize-existing");
  const organizeSaveBtn = $("btn-organize-save");
  const runBtn = $("btn-run");
  const insertBtn = $("btn-insert");
  const extractBtn = $("btn-extract");
  const extractDescBtn = $("btn-extract-desc");
  const pasteBtn = $("btn-paste");
  const stopButtons = {
    prepare: $("btn-stop-prepare"),
    correct_check: $("btn-stop-correct-check"),
    correct_apply: $("btn-stop-correct-apply"),
    replace: $("btn-stop-run"),
    sequential: $("btn-stop-insert"),
    extract: $("btn-stop-extract"),
    extract_desc: $("btn-stop-extract-desc"),
    paste: $("btn-stop-paste"),
  };
  let activeMode = null;
  let busyToken = 0;
  const correctResultEl = $("correct-result");
  const correctSummaryEl = $("correct-summary");
  const correctChangesEl = $("correct-changes");
  const prepareSpinner = prepareBtn.querySelector(".btn-spinner");
  const prepareLabel = prepareBtn.querySelector(".btn-label");
  const correctCheckSpinner = correctCheckBtn.querySelector(".btn-spinner");
  const correctCheckLabel = correctCheckBtn.querySelector(".btn-label");
  const correctApplySpinner = correctApplyBtn.querySelector(".btn-spinner");
  const correctApplyLabel = correctApplyBtn.querySelector(".btn-label");
  const runSpinner = runBtn.querySelector(".btn-spinner");
  const runLabel = runBtn.querySelector(".btn-label");
  const insertSpinner = insertBtn.querySelector(".btn-spinner");
  const insertLabel = insertBtn.querySelector(".btn-label");
  const extractSpinner = extractBtn.querySelector(".btn-spinner");
  const extractLabel = extractBtn.querySelector(".btn-label");
  const extractDescSpinner = extractDescBtn.querySelector(".btn-spinner");
  const extractDescLabel = extractDescBtn.querySelector(".btn-label");
  const pasteSpinner = pasteBtn.querySelector(".btn-spinner");
  const pasteLabel = pasteBtn.querySelector(".btn-label");

  const storageKey = "keynote-sorter-v2-paths-v1";
  const extractIndicesEl = $("extract-indices");
  const extractScopeAll = $("extract-scope-all");
  const extractScopeRange = $("extract-scope-range");
  let pendingCorrect = null;
  let canApplyCorrect = false;
  let organizeLookupToken = 0;
  let dictationHintShown = false;
  let filledFor = "";
  let caretPlacedByUser = false;
  let userSelected = false;
  let savedCaret = 0;
  const organizeTemplateFlag = "keynote-sorter-v2-organize-template";
  const shotLabelPattern = /^(\d+)(?:_(\d+)|([A-Za-z]))?$/;

  const pickLabels = {
    prep_template: "模版文件",
    template: "模版文件",
    png: "PNG 文件夹",
    desc: "分镜描述",
    correct_desc: "分镜描述",
    keynote: "分镜文件",
    output: "保存文件夹",
    desc_keynote: "分镜文件",
    paste_source: "源文件",
    paste_target: "目标文件",
  };

  function setStatus(text) {
    statusText.textContent = text;
  }

  function appendLog(line) {
    logEl.hidden = false;
    logEl.textContent += `${line}\n`;
    logEl.scrollTop = logEl.scrollHeight;
  }

  function clearLog() {
    logEl.hidden = false;
    logEl.textContent = "";
  }

  function extractScope() {
    return extractScopeRange.checked ? "range" : "all";
  }

  function syncExtractScopeUI() {
    const isRange = extractScope() === "range";
    extractIndicesEl.disabled = !isRange;
    if (!isRange) {
      extractIndicesEl.placeholder = "选择「按序号提取」后填写";
    } else {
      extractIndicesEl.placeholder = "例如 3 或 1,3,5 或 12-38";
      extractIndicesEl.focus();
    }
  }

  function persist() {
    localStorage.setItem(
      storageKey,
      JSON.stringify({
        prep_template: fields.prep_template.value,
        template: fields.template.value,
        png: fields.png.value,
        desc: fields.desc.value,
        correct_desc: fields.correct_desc.value,
        keynote: fields.keynote.value,
        output: fields.output.value,
        desc_keynote: fields.desc_keynote.value,
        paste_source: fields.paste_source.value,
        paste_target: fields.paste_target.value,
        shot_count: shotCountEl.value,
        extract_scope: extractScope(),
        extract_indices: extractIndicesEl.value,
      })
    );
  }

  function restore() {
    try {
      const data = JSON.parse(localStorage.getItem(storageKey) || "{}");
      for (const key of Object.keys(fields)) {
        if (data[key]) fields[key].value = data[key];
      }
      if (data.shot_count) shotCountEl.value = data.shot_count;
      if (data.extract_indices) extractIndicesEl.value = data.extract_indices;
      if (data.extract_scope === "range") {
        extractScopeRange.checked = true;
      } else {
        extractScopeAll.checked = true;
      }
      syncExtractScopeUI();
    } catch (_) {
      syncExtractScopeUI();
    }
  }

  function clearCorrectResult() {
    pendingCorrect = null;
    canApplyCorrect = false;
    correctResultEl.hidden = true;
    correctSummaryEl.textContent = "";
    correctChangesEl.innerHTML = "";
    correctApplyBtn.disabled = true;
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /** 简易对比：标出 a→b 中变化的片段（红色）。 */
  function highlightDiff(a, b) {
    const left = String(a ?? "");
    const right = String(b ?? "");
    if (left === right) return escapeHtml(right);

    let prefix = 0;
    const minLen = Math.min(left.length, right.length);
    while (prefix < minLen && left[prefix] === right[prefix]) prefix += 1;

    let suffix = 0;
    while (
      suffix < minLen - prefix &&
      left[left.length - 1 - suffix] === right[right.length - 1 - suffix]
    ) {
      suffix += 1;
    }

    const leftMid = left.slice(prefix, left.length - suffix);
    const rightMid = right.slice(prefix, right.length - suffix);
    const head = escapeHtml(right.slice(0, prefix));
    const tail = escapeHtml(right.slice(right.length - suffix));

    if (!rightMid && leftMid) {
      // 纯删除：在原串高亮删除段；改后串只显示前后
      return `${head}<span class="correct-diff correct-diff-del">（删）</span>${tail}`;
    }
    return `${head}<span class="correct-diff">${escapeHtml(rightMid)}</span>${tail}`;
  }

  function highlightDiffOriginal(a, b) {
    const left = String(a ?? "");
    const right = String(b ?? "");
    if (left === right) return escapeHtml(left);

    let prefix = 0;
    const minLen = Math.min(left.length, right.length);
    while (prefix < minLen && left[prefix] === right[prefix]) prefix += 1;

    let suffix = 0;
    while (
      suffix < minLen - prefix &&
      left[left.length - 1 - suffix] === right[right.length - 1 - suffix]
    ) {
      suffix += 1;
    }

    const leftMid = left.slice(prefix, left.length - suffix);
    const head = escapeHtml(left.slice(0, prefix));
    const tail = escapeHtml(left.slice(left.length - suffix));
    if (!leftMid) return escapeHtml(left);
    return `${head}<span class="correct-diff correct-diff-old">${escapeHtml(leftMid)}</span>${tail}`;
  }

  function renderCorrectResult(data) {
    pendingCorrect = {
      path: data.path,
      items: data.items || [],
    };
    correctResultEl.hidden = false;
    correctChangesEl.innerHTML = "";
    const changes = data.changes || [];
    if (!changes.length) {
      correctSummaryEl.textContent = `已检查文件里的 ${data.total || 0} 条，没有需要改的地方。`;
      canApplyCorrect = false;
      correctApplyBtn.disabled = true;
      return;
    }
    correctSummaryEl.textContent = `已检查文件里的 ${data.total || 0} 条，发现 ${changes.length} 处要改：`;
    for (const row of changes) {
      const li = document.createElement("li");
      li.className = "correct-change-item";

      const idx = document.createElement("p");
      idx.className = "correct-change-index";
      idx.textContent = `序号 ${row.index}`;

      const orig = document.createElement("p");
      orig.className = "correct-change-original";
      orig.innerHTML = `原：${highlightDiffOriginal(row.original, row.corrected)}`;

      const fixed = document.createElement("p");
      fixed.className = "correct-change-corrected";
      fixed.innerHTML = `改：${highlightDiff(row.original, row.corrected)}`;

      const reason = document.createElement("p");
      reason.className = "correct-change-reason";
      reason.textContent = `原因：${row.reason || "语法/错别字修正"}`;

      li.append(idx, orig, fixed, reason);
      correctChangesEl.appendChild(li);
    }
    canApplyCorrect = true;
    correctApplyBtn.disabled = false;
  }

  function setBusy(busy, mode) {
    prepareBtn.disabled = busy;
    organizeSaveBtn.disabled = busy;
    correctCheckBtn.disabled = busy;
    correctApplyBtn.disabled = busy || !canApplyCorrect;
    runBtn.disabled = busy;
    insertBtn.disabled = busy;
    extractBtn.disabled = busy;
    extractDescBtn.disabled = busy;
    pasteBtn.disabled = busy;
    if (busy) {
      busyToken += 1;
      activeMode = mode || null;
    } else {
      activeMode = null;
    }
    Object.keys(stopButtons).forEach((key) => {
      const btn = stopButtons[key];
      if (!btn) return;
      btn.disabled = !busy || key !== activeMode;
    });
    if (mode === "prepare") {
      prepareSpinner.hidden = !busy;
      prepareLabel.textContent = busy ? "预备中…" : "开始预备";
    }
    if (mode === "correct_check") {
      correctCheckSpinner.hidden = !busy;
      correctCheckLabel.textContent = busy ? "检查中…" : "开始检查";
    }
    if (mode === "correct_apply") {
      correctApplySpinner.hidden = !busy;
      correctApplyLabel.textContent = busy ? "更新中…" : "确认更新文件";
    }
    if (mode === "replace") {
      runSpinner.hidden = !busy;
      runLabel.textContent = busy ? "替换中…" : "开始替换";
    }
    if (mode === "sequential") {
      insertSpinner.hidden = !busy;
      insertLabel.textContent = busy ? "插入中…" : "顺序插入";
    }
    if (mode === "extract") {
      extractSpinner.hidden = !busy;
      extractLabel.textContent = busy ? "提取中…" : "开始提取";
    }
    if (mode === "extract_desc") {
      extractDescSpinner.hidden = !busy;
      extractDescLabel.textContent = busy ? "提取中…" : "开始提取描述";
    }
    if (mode === "paste") {
      pasteSpinner.hidden = !busy;
      pasteLabel.textContent = busy ? "转换中…" : "开始转换";
    }
    if (!busy) {
      prepareSpinner.hidden = true;
      correctCheckSpinner.hidden = true;
      correctApplySpinner.hidden = true;
      runSpinner.hidden = true;
      insertSpinner.hidden = true;
      extractSpinner.hidden = true;
      extractDescSpinner.hidden = true;
      pasteSpinner.hidden = true;
      prepareLabel.textContent = "开始预备";
      correctCheckLabel.textContent = "开始检查";
      correctApplyLabel.textContent = "确认更新文件";
      runLabel.textContent = "开始替换";
      insertLabel.textContent = "顺序插入";
      extractLabel.textContent = "开始提取";
      extractDescLabel.textContent = "开始提取描述";
      pasteLabel.textContent = "开始转换";
      correctApplyBtn.disabled = !canApplyCorrect;
    }
  }

  async function api(path, options) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (data && data.stopped) {
      const err = new Error("已停止");
      err.stopped = true;
      throw err;
    }
    if (!res.ok) {
      throw new Error(data.error || `请求失败（${res.status}）`);
    }
    return data;
  }

  async function pick(kind) {
    const dialogKind =
      kind === "prep_template"
        ? "template"
        : kind === "desc_keynote"
          ? "keynote"
          : kind === "correct_desc"
            ? "desc"
            : kind === "paste_source"
              ? "paste_source"
              : kind === "paste_target"
                ? "paste_target"
                : kind;
    setStatus(`正在打开「${pickLabels[kind] || kind}」选择器…`);
    try {
      const data = await api("/api/pick", {
        method: "POST",
        body: JSON.stringify({ kind: dialogKind }),
      });
      if (data.path) {
        fields[kind].value = data.path;
        if (kind === "correct_desc") {
          clearCorrectResult();
          filledFor = "";
          lookupOrganizeLabel();
        }
        persist();
        setStatus(`已选择：${data.path}`);
      } else {
        setStatus("已取消选择。");
      }
    } catch (err) {
      setStatus(err.message);
    }
  }

  async function loadDefaults() {
    try {
      const data = await api("/api/defaults");
      if (!fields.prep_template.value && data.prep_template) {
        fields.prep_template.value = data.prep_template;
      }
      if (!fields.template.value && data.template) fields.template.value = data.template;
      if (!fields.png.value && data.png) fields.png.value = data.png;
      if (!fields.desc.value && data.desc) fields.desc.value = data.desc;
      if (data.organize_desc && !localStorage.getItem(organizeTemplateFlag)) {
        fields.correct_desc.value = data.organize_desc;
        localStorage.setItem(organizeTemplateFlag, "1");
        persist();
      } else if (!fields.correct_desc.value && data.correct_desc) {
        fields.correct_desc.value = data.correct_desc;
      }
      if (!fields.keynote.value && data.keynote) fields.keynote.value = data.keynote;
      if (!fields.output.value && data.output) fields.output.value = data.output;
      if (!fields.desc_keynote.value && data.desc_keynote) {
        fields.desc_keynote.value = data.desc_keynote;
      }
      if (!fields.paste_source.value && data.paste_source) {
        fields.paste_source.value = data.paste_source;
      }
      if (!fields.paste_target.value && data.paste_target) {
        fields.paste_target.value = data.paste_target;
      }
      persist();
      const any =
        fields.prep_template.value ||
        fields.template.value ||
        fields.png.value ||
        fields.desc.value ||
        fields.correct_desc.value ||
        fields.keynote.value ||
        fields.output.value ||
        fields.desc_keynote.value ||
        fields.paste_source.value ||
        fields.paste_target.value;
      if (any) {
        setStatus("已载入默认路径，可点击「选择」修改。");
      }
    } catch (_) {
      /* ignore */
    }
  }

  async function runPrepare() {
    const template = fields.prep_template.value.trim();
    const count = Number.parseInt(shotCountEl.value, 10);
    if (!template) {
      setStatus("请先选择要预备的模版文件。");
      return;
    }
    if (!Number.isInteger(count) || count < 1) {
      setStatus("请输入有效的分镜图片数量（≥ 1 的整数）。");
      return;
    }

    setBusy(true, "prepare");
    const myToken = busyToken;
    clearLog();
    setStatus("正在预备模版，请稍候（不要关闭 Keynote）…");
    appendLog("开始预备模版");
    appendLog(`模版：${template}`);
    appendLog(`图片数量：${count}`);

    try {
      const data = await api("/api/prepare", {
        method: "POST",
        body: JSON.stringify({ template, count }),
      });
      appendLog(data.message || "完成");
      setStatus(data.message || "完成");
    } catch (err) {
      if (err.stopped) {
        appendLog("已停止");
        setStatus("已停止。");
      } else {
        appendLog(`失败：${err.message}`);
        setStatus(`预备失败：${err.message}`);
      }
    } finally {
      if (myToken === busyToken) setBusy(false);
    }
  }

  async function runCorrectCheck() {
    const path = fields.correct_desc.value.trim();
    if (!path) {
      setStatus("请先选择分镜描述文件。");
      return;
    }

    setBusy(true, "correct_check");
    const myToken = busyToken;
    clearLog();
    clearCorrectResult();
    setStatus("正在检查文件里的每一条，请稍候…");
    appendLog("开始检查分镜描述文件");
    appendLog(`文件：${path}`);
    const progressTimer = window.setInterval(async () => {
      try {
        const res = await fetch("/api/correct-desc/progress");
        const data = await res.json();
        if (!data || !data.total) return;
        if (data.done >= data.total) {
          setStatus("正在整理检查结果…");
          return;
        }
        const labelBit = data.label ? `（镜头 ${data.label}）` : "";
        setStatus(`正在检查文件，第 ${data.done + 1}/${data.total} 条${labelBit}…`);
      } catch (_err) {
        /* 进度读不到时，保持上一句状态 */
      }
    }, 1000);

    try {
      const data = await api("/api/correct-desc/preview", {
        method: "POST",
        body: JSON.stringify({ path }),
      });
      renderCorrectResult(data);
      const n = data.change_count || 0;
      appendLog(`共 ${data.total || 0} 条，需修改 ${n} 处`);
      for (const row of data.changes || []) {
        appendLog(`#${row.index}`);
        appendLog(`  原：${row.original}`);
        appendLog(`  改：${row.corrected}`);
        appendLog(`  原因：${row.reason || "语法/错别字修正"}`);
      }
      setStatus(
        n
          ? `检查完成：文件里有 ${n} 处要改，请核对后确认更新。`
          : "检查完成：文件里没有需要改的地方。"
      );
    } catch (err) {
      if (err.stopped) {
        appendLog("已停止");
        setStatus("已停止。");
      } else {
        appendLog(`失败：${err.message}`);
        setStatus(`检查失败：${err.message}`);
      }
    } finally {
      window.clearInterval(progressTimer);
      if (myToken === busyToken) setBusy(false);
    }
  }

  async function runCorrectApply() {
    if (!pendingCorrect || !pendingCorrect.path || !pendingCorrect.items.length) {
      setStatus("请先完成检查并确认有可更新的结果。");
      return;
    }
    if (!correctChangesEl.children.length) {
      setStatus("没有需要写入的修改。");
      return;
    }

    setBusy(true, "correct_apply");
    const myToken = busyToken;
    clearLog();
    setStatus("正在更新分镜描述文件…");
    appendLog("确认更新分镜描述");
    appendLog(`文件：${pendingCorrect.path}`);

    try {
      const data = await api("/api/correct-desc/apply", {
        method: "POST",
        body: JSON.stringify({
          path: pendingCorrect.path,
          items: pendingCorrect.items,
        }),
      });
      appendLog(data.message || "完成");
      setStatus(data.message || "完成");
      clearCorrectResult();
    } catch (err) {
      if (err.stopped) {
        appendLog("已停止");
        setStatus("已停止。");
      } else {
        appendLog(`失败：${err.message}`);
        setStatus(`更新失败：${err.message}`);
      }
    } finally {
      if (myToken === busyToken) setBusy(false);
    }
  }

  async function runReplace() {
    const template = fields.template.value.trim();
    const png = fields.png.value.trim();
    const desc = fields.desc.value.trim();
    if (!template) {
      setStatus("请先选择模版文件。");
      return;
    }
    if (!png && !desc) {
      setStatus("请至少选择 PNG 文件夹或分镜描述文件之一（留空的部分会跳过替换）。");
      return;
    }

    setBusy(true, "replace");
    const myToken = busyToken;
    clearLog();
    setStatus("正在替换，请稍候（不要关闭 Keynote）…");
    appendLog("开始替换");
    appendLog(`模版：${template}`);
    appendLog(png ? `PNG：${png}` : "PNG：跳过");
    appendLog(desc ? `描述：${desc}` : "描述：跳过");

    try {
      const data = await api("/api/run", {
        method: "POST",
        body: JSON.stringify({ template, png, desc }),
      });
      appendLog(data.message || "完成");
      setStatus(data.message || "完成");
    } catch (err) {
      if (err.stopped) {
        appendLog("已停止");
        setStatus("已停止。");
      } else {
        appendLog(`失败：${err.message}`);
        setStatus(`替换失败：${err.message}`);
      }
    } finally {
      if (myToken === busyToken) setBusy(false);
    }
  }

  async function runSequentialInsert() {
    const template = fields.template.value.trim();
    const png = fields.png.value.trim();
    if (!template) {
      setStatus("请先选择模版文件。");
      return;
    }
    const desc = fields.desc.value.trim();
    if (!png && !desc) {
      setStatus("顺序插入请选择 PNG 文件夹，或把 PNG 留空并选择分镜描述。");
      return;
    }

    const textOnly = !png;
    setBusy(true, "sequential");
    const myToken = busyToken;
    clearLog();
    setStatus(
      textOnly
        ? "正在按描述顺序插入文案，请稍候（不要关闭 Keynote）…"
        : "正在按文件顺序插入图片，请稍候（不要关闭 Keynote）…"
    );
    appendLog(textOnly ? "开始顺序插入文案" : "开始顺序插入图片");
    appendLog(`模版：${template}`);
    if (textOnly) {
      appendLog("PNG：留空");
      appendLog(`描述：${desc}`);
      appendLog("顺序：描述文件从上到下 → 模版文字从左到右、从上到下");
      appendLog("Shot 编号：改成对应描述的编号");
      appendLog("图片：不改");
    } else {
      appendLog(`PNG：${png}`);
      appendLog("顺序：文件名 1、2、10… → 模版从左到右、从上到下");
      appendLog("文案：不改");
    }

    try {
      const data = await api("/api/run", {
        method: "POST",
        body: JSON.stringify({
          template,
          png,
          desc: textOnly ? desc : "",
          mode: "sequential",
        }),
      });
      appendLog(data.message || "完成");
      setStatus(data.message || "完成");
    } catch (err) {
      if (err.stopped) {
        appendLog("已停止");
        setStatus("已停止。");
      } else {
        appendLog(`失败：${err.message}`);
        setStatus(`顺序插入失败：${err.message}`);
      }
    } finally {
      if (myToken === busyToken) setBusy(false);
    }
  }

  async function runExtract() {
    const keynote = fields.keynote.value.trim();
    const output = fields.output.value.trim();
    const crop = $("crop-toggle").checked;
    const scope = extractScope();
    const indices = extractIndicesEl.value.trim();
    if (!keynote || !output) {
      setStatus("请先选择要提取的分镜文件，以及保存图片的文件夹。");
      return;
    }
    if (scope === "range" && !indices) {
      setStatus("请填写要提取的序号（如 3，或 1,3,5，或 12-38）。");
      return;
    }

    setBusy(true, "extract");
    const myToken = busyToken;
    clearLog();
    if (crop) {
      setStatus("正在裁切提取，请稍候（需临时导出辅助文件，不要关闭 Keynote）…");
      appendLog("开始提取画稿（裁切模式）");
    } else {
      setStatus("正在提取，请稍候（不要关闭 Keynote）…");
      appendLog("开始提取画稿（完整原图）");
    }
    appendLog(`分镜：${keynote}`);
    appendLog(`保存到：${output}`);
    appendLog(`范围：${scope === "all" ? "全部" : `按序号 ${indices}`}`);
    appendLog(`裁切画稿：${crop ? "是" : "否"}`);

    try {
      const data = await api("/api/extract", {
        method: "POST",
        body: JSON.stringify({ keynote, output, crop, scope, indices }),
      });
      appendLog(data.message || "完成");
      setStatus(data.message || "完成");
    } catch (err) {
      if (err.stopped) {
        appendLog("已停止");
        setStatus("已停止。");
      } else {
        appendLog(`失败：${err.message}`);
        setStatus(`提取失败：${err.message}`);
      }
    } finally {
      if (myToken === busyToken) setBusy(false);
    }
  }

  async function runExtractDesc() {
    const keynote = fields.desc_keynote.value.trim();
    if (!keynote) {
      setStatus("请先选择要提取描述的分镜文件。");
      return;
    }

    setBusy(true, "extract_desc");
    const myToken = busyToken;
    clearLog();
    setStatus("正在提取分镜描述，请稍候（不要关闭 Keynote）…");
    appendLog("开始提取分镜描述");
    appendLog(`分镜：${keynote}`);
    const slash = keynote.lastIndexOf("/");
    const outPath = `${slash >= 0 ? keynote.slice(0, slash) : "."}/提取分镜描述.rtf`;
    appendLog(`输出：${outPath}`);

    try {
      const data = await api("/api/extract-desc", {
        method: "POST",
        body: JSON.stringify({ keynote }),
      });
      appendLog(data.message || "完成");
      setStatus(data.message || "完成");
    } catch (err) {
      if (err.stopped) {
        appendLog("已停止");
        setStatus("已停止。");
      } else {
        appendLog(`失败：${err.message}`);
        setStatus(`提取描述失败：${err.message}`);
      }
    } finally {
      if (myToken === busyToken) setBusy(false);
    }
  }

  async function runPaste() {
    const source = fields.paste_source.value.trim();
    const target = fields.paste_target.value.trim();
    if (!source || !target) {
      setStatus("请先选择源文件和目标文件。");
      return;
    }

    setBusy(true, "paste");
    const myToken = busyToken;
    clearLog();
    setStatus("正在转换分镜排版，请稍候（不要关闭 Keynote）…");
    appendLog("开始转换分镜排版（含边框，含合成群组）");
    appendLog(`源：${source}`);
    appendLog(`目标：${target}`);

    try {
      const data = await api("/api/paste-images", {
        method: "POST",
        body: JSON.stringify({ source, target }),
      });
      appendLog(data.message || "完成");
      setStatus(data.message || "完成");
    } catch (err) {
      if (err.stopped) {
        appendLog("已停止");
        setStatus("已停止。");
      } else {
        appendLog(`失败：${err.message}`);
        setStatus(`转换失败：${err.message}`);
      }
    } finally {
      if (myToken === busyToken) setBusy(false);
    }
  }

  async function requestStop() {
    try {
      await api("/api/stop", { method: "POST", body: "{}" });
    } catch (_) {
      /* stop 接口本身应总是 200；若无 stopped 字段则不会进 stopped 分支 */
    }
    busyToken += 1;
    setBusy(false);
    setStatus("已停止。");
  }

  Object.values(stopButtons).forEach((btn) => {
    if (btn) btn.addEventListener("click", () => requestStop());
  });

  $("btn-prep-template").addEventListener("click", () => pick("prep_template"));

  function resetCaretToEnd() {
    caretPlacedByUser = false;
    userSelected = false;
    savedCaret = organizeTextEl.value.length;
    organizeTextEl.setSelectionRange(savedCaret, savedCaret);
  }

  function insertVoiceAtPoint(text) {
    const value = organizeTextEl.value;
    const pos = caretPlacedByUser
      ? Math.max(0, Math.min(savedCaret, value.length))
      : value.length;
    organizeTextEl.value = value.slice(0, pos) + text + value.slice(pos);
    savedCaret = pos + text.length;
    caretPlacedByUser = true;
    userSelected = false;
    organizeTextEl.setSelectionRange(savedCaret, savedCaret);
  }

  function rememberCaretFromPointer() {
    caretPlacedByUser = true;
    savedCaret = organizeTextEl.selectionStart;
    userSelected = organizeTextEl.selectionEnd > organizeTextEl.selectionStart;
  }

  async function lookupOrganizeLabel() {
    const path = fields.correct_desc.value.trim();
    const label = organizeLabelEl.value.trim();
    const token = ++organizeLookupToken;
    if (!path || !label || !shotLabelPattern.test(label)) {
      if (!label) {
        organizeExistingEl.textContent = "先填镜头号，这里会显示文件里现在的描述。";
        organizeTextEl.value = "";
        filledFor = "";
        resetCaretToEnd();
      }
      return;
    }
    try {
      const data = await api("/api/organize-desc/lookup", {
        method: "POST",
        body: JSON.stringify({ path, label }),
      });
      if (token !== organizeLookupToken) return;
      const key = `${path}\n${data.label}`;
      if (data.found) {
        organizeExistingEl.textContent = `现有 ${data.label}：${data.text}`;
        if (filledFor !== key) {
          organizeTextEl.value = data.text || "";
          resetCaretToEnd();
        }
      } else {
        organizeExistingEl.textContent = `文件里还没有镜头 ${data.label}。更新时会按顺序新加一条。`;
        if (filledFor !== key) {
          organizeTextEl.value = "";
          resetCaretToEnd();
        }
      }
      filledFor = key;
    } catch (err) {
      if (token !== organizeLookupToken) return;
      organizeExistingEl.textContent = err.message;
    }
  }

  async function saveOrganize() {
    const path = fields.correct_desc.value.trim();
    const label = organizeLabelEl.value.trim();
    const text = organizeTextEl.value.trim();
    if (!path) {
      setStatus("请先选择分镜描述文件。");
      return;
    }
    if (!shotLabelPattern.test(label)) {
      setStatus("镜头号请写成 32、32A 或 32_1 这种形式。");
      return;
    }
    if (!text) {
      setStatus("请先听写或填写这一镜的描述。");
      return;
    }
    organizeLookupToken += 1;
    organizeSaveBtn.disabled = true;
    setStatus("正在写入这一条描述…");
    try {
      const data = await api("/api/organize-desc/update", {
        method: "POST",
        body: JSON.stringify({ path, label, text }),
      });
      organizeExistingEl.textContent = `现有 ${data.label}：${data.text}`;
      organizeTextEl.value = data.text || text;
      appendLog(data.message || "已更新描述");
      appendLog(`文件：${path}`);
      setStatus(data.message || "已更新描述");
    } catch (err) {
      setStatus(`更新失败：${err.message}`);
    } finally {
      organizeSaveBtn.disabled = false;
    }
  }

  $("btn-correct-desc").addEventListener("click", () => pick("correct_desc"));
  $("btn-template").addEventListener("click", () => pick("template"));
  $("btn-png").addEventListener("click", () => pick("png"));
  $("btn-desc").addEventListener("click", () => pick("desc"));
  $("btn-keynote").addEventListener("click", () => pick("keynote"));
  $("btn-output").addEventListener("click", () => pick("output"));
  $("btn-desc-keynote").addEventListener("click", () => pick("desc_keynote"));
  $("btn-paste-source").addEventListener("click", () => pick("paste_source"));
  $("btn-paste-target").addEventListener("click", () => pick("paste_target"));
  prepareBtn.addEventListener("click", runPrepare);
  organizeTextEl.addEventListener("pointerdown", () => {
    caretPlacedByUser = true;
  });
  organizeTextEl.addEventListener("mouseup", () => {
    window.setTimeout(rememberCaretFromPointer, 0);
  });
  organizeTextEl.addEventListener("keyup", (event) => {
    if (
      event.key === "ArrowLeft" ||
      event.key === "ArrowRight" ||
      event.key === "ArrowUp" ||
      event.key === "ArrowDown" ||
      event.key === "Home" ||
      event.key === "End"
    ) {
      rememberCaretFromPointer();
    }
  });
  organizeTextEl.addEventListener("beforeinput", (event) => {
    if (!event.data) return;
    const start = organizeTextEl.selectionStart;
    const end = organizeTextEl.selectionEnd;
    if (end > start && !userSelected) {
      event.preventDefault();
      insertVoiceAtPoint(event.data);
    }
  });
  organizeTextEl.addEventListener("focus", () => {
    if (!caretPlacedByUser) {
      window.setTimeout(() => {
        if (!caretPlacedByUser) resetCaretToEnd();
      }, 0);
    }
    if (dictationHintShown) return;
    dictationHintShown = true;
    setStatus("没点过文字时，听写会加在原文最后。点在中间，就插在那个位置。按两次 Fn 开始说。");
  });
  organizeSaveBtn.addEventListener("click", saveOrganize);
  organizeLabelEl.addEventListener("change", () => lookupOrganizeLabel());
  organizeLabelEl.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      lookupOrganizeLabel();
    }
  });
  organizeLabelEl.addEventListener("input", () => {
    window.clearTimeout(organizeLabelEl._lookupTimer);
    organizeLabelEl._lookupTimer = window.setTimeout(lookupOrganizeLabel, 300);
  });
  correctCheckBtn.addEventListener("click", runCorrectCheck);
  correctApplyBtn.addEventListener("click", runCorrectApply);
  runBtn.addEventListener("click", runReplace);
  insertBtn.addEventListener("click", runSequentialInsert);
  extractBtn.addEventListener("click", runExtract);
  extractDescBtn.addEventListener("click", runExtractDesc);
  pasteBtn.addEventListener("click", runPaste);
  extractScopeAll.addEventListener("change", () => {
    syncExtractScopeUI();
    persist();
  });
  extractScopeRange.addEventListener("change", () => {
    syncExtractScopeUI();
    persist();
  });
  extractIndicesEl.addEventListener("change", persist);
  extractIndicesEl.addEventListener("input", persist);
  shotCountEl.addEventListener("change", persist);
  shotCountEl.addEventListener("input", persist);
  fields.png.addEventListener("change", persist);
  fields.png.addEventListener("input", persist);
  fields.desc.addEventListener("change", persist);
  fields.desc.addEventListener("input", persist);

  restore();
  loadDefaults();
  syncExtractScopeUI();
})();
