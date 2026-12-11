(() => {
    "use strict";

    const state = {
        currentResult: window.__INITIAL_RESULT__ || null,
        viewMode: "combined", // "combined" | "pages"
        wrapLines: true,
        isBusy: false,
    };

    const elements = {
        sidebar: document.getElementById("sidebar"),
        sidebarToggle: document.getElementById("sidebar-toggle"),
        sidebarBackdrop: document.getElementById("sidebar-backdrop"),
        fileList: document.getElementById("file-list"),
        fileFilter: document.getElementById("file-filter"),
        navFileCount: document.getElementById("nav-file-count"),
        scanAllBtn: document.getElementById("scan-all-btn"),
        scanSummary: document.getElementById("scan-summary"),
        uploadForm: document.getElementById("upload-form"),
        pdfInput: document.getElementById("pdf-input"),
        chooseFileBtn: document.getElementById("choose-file-btn"),
        statusBanner: document.getElementById("status-banner"),
        metaFilename: document.getElementById("meta-filename"),
        metaStatus: document.getElementById("meta-status"),
        metaPages: document.getElementById("meta-pages"),
        metaChars: document.getElementById("meta-chars"),
        viewerSubtitle: document.getElementById("viewer-subtitle"),
        viewerEmpty: document.getElementById("viewer-empty"),
        rawTextOutput: document.getElementById("raw-text-output"),
        pageListOutput: document.getElementById("page-list-output"),
        modeCombinedBtn: document.getElementById("mode-combined"),
        modePagesBtn: document.getElementById("mode-pages"),
        wrapToggleBtn: document.getElementById("wrap-toggle-btn"),
        copyTextBtn: document.getElementById("copy-text-btn"),
    };

    function formatBytes(bytes) {
        if (!Number.isFinite(bytes) || bytes <= 0) {
            return "0 B";
        }
        const units = ["B", "KB", "MB", "GB"];
        const idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
        const value = bytes / Math.pow(1024, idx);
        return `${value.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
    }

    function formatNumber(num) {
        return Number(num || 0).toLocaleString();
    }

    function showStatus(message, variant = "info") {
        elements.statusBanner.textContent = message;
        elements.statusBanner.className = `status-banner ${variant}`;
        elements.statusBanner.classList.remove("hidden");
    }

    function hideStatus() {
        elements.statusBanner.classList.add("hidden");
    }

    function setBusy(busy) {
        state.isBusy = busy;
        elements.chooseFileBtn.disabled = busy;
        elements.scanAllBtn.disabled = busy;
    }

    function closeMobileSidebar() {
        elements.sidebar.classList.remove("open");
        elements.sidebarBackdrop.classList.add("hidden");
        elements.sidebarToggle.setAttribute("aria-expanded", "false");
    }

    function openMobileSidebar() {
        elements.sidebar.classList.add("open");
        elements.sidebarBackdrop.classList.remove("hidden");
        elements.sidebarToggle.setAttribute("aria-expanded", "true");
    }

    function updateActiveFileHighlight(filename) {
        const buttons = elements.fileList.querySelectorAll(".file-item");
        buttons.forEach((btn) => {
            btn.classList.toggle("active", btn.dataset.filename === filename);
        });
    }

    function renderFileList(files) {
        elements.navFileCount.textContent = `${files.length} File${files.length === 1 ? "" : "s"} in data/`;
        elements.fileList.innerHTML = "";

        if (!files.length) {
            const emptyLi = document.createElement("li");
            emptyLi.className = "file-list-empty";
            emptyLi.textContent = "No supported files found in data/.";
            elements.fileList.appendChild(emptyLi);
            return;
        }

        const fragment = document.createDocumentFragment();
        const activeName = state.currentResult ? state.currentResult.filename : null;

        files.forEach((file) => {
            const li = document.createElement("li");
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "file-item";
            if (activeName && file.name === activeName) {
                btn.classList.add("active");
            }
            btn.dataset.filename = file.name;

            const nameSpan = document.createElement("span");
            nameSpan.className = "file-item-name";
            nameSpan.title = file.name;
            nameSpan.textContent = file.name;

            const sizeSpan = document.createElement("span");
            sizeSpan.className = "file-item-size";
            sizeSpan.textContent = formatBytes(file.size_bytes);

            btn.appendChild(nameSpan);
            btn.appendChild(sizeSpan);
            li.appendChild(btn);
            fragment.appendChild(li);
        });

        elements.fileList.appendChild(fragment);
        applyFileFilter();
    }

    function applyFileFilter() {
        const query = elements.fileFilter.value.trim().toLowerCase();
        const items = elements.fileList.querySelectorAll("li");
        items.forEach((li) => {
            const btn = li.querySelector(".file-item");
            if (!btn) {
                return;
            }
            const name = (btn.dataset.filename || "").toLowerCase();
            li.classList.toggle("hidden", Boolean(query) && !name.includes(query));
        });
    }

    function renderExtractionResult(result) {
        state.currentResult = result;
        if (!result) {
            elements.metaFilename.textContent = "—";
            elements.metaStatus.textContent = "Ready";
            elements.metaStatus.className = "stat-value";
            elements.metaPages.textContent = "0";
            elements.metaChars.textContent = "0";
            elements.viewerEmpty.classList.remove("hidden");
            elements.rawTextOutput.classList.add("hidden");
            elements.pageListOutput.classList.add("hidden");
            elements.copyTextBtn.disabled = true;
            return;
        }

        elements.metaFilename.textContent = result.filename;
        elements.metaFilename.title = result.filename;

        const statusLabelMap = {
            success: "Extracted",
            encrypted: "Encrypted",
            corrupted: "Corrupted",
            error: "Error",
        };
        elements.metaStatus.textContent = statusLabelMap[result.status] || result.status;
        elements.metaStatus.className = `stat-value status-${result.status}`;
        elements.metaPages.textContent = formatNumber(result.page_count);
        elements.metaChars.textContent = formatNumber(result.char_count);

        updateActiveFileHighlight(result.filename);

        if (result.status !== "success") {
            elements.viewerSubtitle.textContent =
                result.error_message || "Extraction did not succeed for this document.";
            elements.viewerEmpty.classList.remove("hidden");
            elements.viewerEmpty.querySelector("p").textContent =
                `Unable to extract text (${statusLabelMap[result.status] || "Error"})`;
            elements.viewerEmpty.querySelector("span").textContent =
                result.error_message || "The PDF could not be processed.";
            elements.rawTextOutput.classList.add("hidden");
            elements.pageListOutput.classList.add("hidden");
            elements.copyTextBtn.disabled = true;
            return;
        }

        elements.viewerSubtitle.textContent =
            `${result.filename} · ${formatBytes(result.file_size_bytes)} · Deduplicated extraction`;
        elements.viewerEmpty.classList.add("hidden");
        elements.copyTextBtn.disabled = !result.raw_text;

        if (state.viewMode === "combined") {
            elements.pageListOutput.classList.add("hidden");
            elements.rawTextOutput.classList.remove("hidden");
            elements.rawTextOutput.classList.toggle("wrap-enabled", state.wrapLines);
            elements.rawTextOutput.textContent =
                result.raw_text || "[File contains 0 extractable text characters]";
        } else {
            elements.rawTextOutput.classList.add("hidden");
            elements.pageListOutput.classList.remove("hidden");
            elements.pageListOutput.innerHTML = "";

            const fragment = document.createDocumentFragment();
            (result.pages || []).forEach((page) => {
                const block = document.createElement("article");
                block.className = "page-block";

                const header = document.createElement("div");
                header.className = "page-block-header";

                const pageLabel = document.createElement("span");
                pageLabel.textContent = `Section ${page.page_number}`;

                const charLabel = document.createElement("span");
                charLabel.textContent = `${formatNumber(page.char_count)} chars`;

                header.appendChild(pageLabel);
                header.appendChild(charLabel);

                const pre = document.createElement("pre");
                pre.className = `page-block-text${state.wrapLines ? " wrap-enabled" : ""}`;
                pre.dir = "auto";
                pre.textContent =
                    page.text || "[No extractable text in this section]";

                block.appendChild(header);
                block.appendChild(pre);
                fragment.appendChild(block);
            });
            elements.pageListOutput.appendChild(fragment);
        }
    }

    async function uploadPdfFile(file) {
        if (!file) {
            return;
        }

        setBusy(true);
        showStatus(`Uploading '${file.name}' to data/ and extracting content...`, "info");

        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await fetch("/upload", {
                method: "POST",
                body: formData,
            });
            const payload = await response.json();

            if (!response.ok) {
                showStatus(payload.error || "Upload failed.", "error");
                return;
            }

            if (Array.isArray(payload.files)) {
                renderFileList(payload.files);
            }

            const result = payload.result;
            renderExtractionResult(result);

            if (result.status === "success") {
                showStatus(
                    `Saved '${result.filename}' to data/ and extracted ${formatNumber(result.char_count)} characters across ${result.page_count} section(s).`,
                    "success"
                );
            } else if (result.status === "encrypted") {
                showStatus(result.error_message || "Uploaded file is encrypted.", "warning");
            } else {
                showStatus(result.error_message || "Uploaded file could not be parsed.", "error");
            }
        } catch (err) {
            showStatus(`Network or server error during upload: ${err.message}`, "error");
        } finally {
            elements.pdfInput.value = "";
            setBusy(false);
        }
    }

    async function loadExistingPdf(filename) {
        if (!filename || state.isBusy) {
            return;
        }
        setBusy(true);
        showStatus(`Extracting content from '${filename}'...`, "info");
        closeMobileSidebar();

        try {
            const response = await fetch(`/extract?file=${encodeURIComponent(filename)}`);
            const payload = await response.json();

            if (!response.ok) {
                showStatus(payload.error || "Failed to extract file.", "error");
                return;
            }

            const result = payload.result;
            renderExtractionResult(result);

            if (result.status === "success") {
                showStatus(
                    `Extracted ${formatNumber(result.char_count)} characters from '${result.filename}' (${result.page_count} section(s)).`,
                    "success"
                );
            } else if (result.status === "encrypted") {
                showStatus(result.error_message || "File is encrypted.", "warning");
            } else {
                showStatus(result.error_message || "File appears corrupted.", "error");
            }
        } catch (err) {
            showStatus(`Error loading file: ${err.message}`, "error");
        } finally {
            setBusy(false);
        }
    }

    async function runBatchScan() {
        if (state.isBusy) {
            return;
        }
        setBusy(true);
        elements.scanSummary.textContent = "Scanning all supported files in data/...";
        elements.scanSummary.classList.remove("hidden");

        try {
            const response = await fetch("/scan", { method: "POST" });
            const payload = await response.json();

            if (!response.ok) {
                elements.scanSummary.textContent = payload.error || "Batch scan failed.";
                return;
            }

            elements.scanSummary.textContent =
                `Scanned ${payload.total_files} file(s): ${payload.succeeded} succeeded, ${payload.failed} failed.`;
        } catch (err) {
            elements.scanSummary.textContent = `Scan error: ${err.message}`;
        } finally {
            setBusy(false);
        }
    }

    // Event bindings
    elements.chooseFileBtn.addEventListener("click", () => {
        elements.pdfInput.click();
    });

    elements.pdfInput.addEventListener("change", (event) => {
        const file = event.target.files && event.target.files[0];
        if (file) {
            uploadPdfFile(file);
        }
    });

    ["dragenter", "dragover"].forEach((evtName) => {
        elements.uploadForm.addEventListener(evtName, (event) => {
            event.preventDefault();
            event.stopPropagation();
            elements.uploadForm.classList.add("drag-over");
        });
    });

    ["dragleave", "drop"].forEach((evtName) => {
        elements.uploadForm.addEventListener(evtName, (event) => {
            event.preventDefault();
            event.stopPropagation();
            elements.uploadForm.classList.remove("drag-over");
        });
    });

    elements.uploadForm.addEventListener("drop", (event) => {
        const files = event.dataTransfer && event.dataTransfer.files;
        if (files && files.length > 0) {
            uploadPdfFile(files[0]);
        }
    });

    elements.fileList.addEventListener("click", (event) => {
        const btn = event.target.closest(".file-item");
        if (btn && btn.dataset.filename) {
            loadExistingPdf(btn.dataset.filename);
        }
    });

    elements.fileFilter.addEventListener("input", applyFileFilter);

    elements.scanAllBtn.addEventListener("click", runBatchScan);

    elements.modeCombinedBtn.addEventListener("click", () => {
        state.viewMode = "combined";
        elements.modeCombinedBtn.classList.add("active");
        elements.modePagesBtn.classList.remove("active");
        renderExtractionResult(state.currentResult);
    });

    elements.modePagesBtn.addEventListener("click", () => {
        state.viewMode = "pages";
        elements.modePagesBtn.classList.add("active");
        elements.modeCombinedBtn.classList.remove("active");
        renderExtractionResult(state.currentResult);
    });

    elements.wrapToggleBtn.addEventListener("click", () => {
        state.wrapLines = !state.wrapLines;
        elements.wrapToggleBtn.classList.toggle("active", state.wrapLines);
        elements.wrapToggleBtn.setAttribute("aria-pressed", String(state.wrapLines));
        renderExtractionResult(state.currentResult);
    });

    elements.copyTextBtn.addEventListener("click", async () => {
        if (!state.currentResult || !state.currentResult.raw_text) {
            return;
        }
        try {
            await navigator.clipboard.writeText(state.currentResult.raw_text);
            const original = elements.copyTextBtn.textContent;
            elements.copyTextBtn.textContent = "Copied!";
            setTimeout(() => {
                elements.copyTextBtn.textContent = original;
            }, 1500);
        } catch {
            showStatus("Clipboard permission denied by browser.", "warning");
        }
    });

    elements.sidebarToggle.addEventListener("click", () => {
        if (elements.sidebar.classList.contains("open")) {
            closeMobileSidebar();
        } else {
            openMobileSidebar();
        }
    });

    elements.sidebarBackdrop.addEventListener("click", closeMobileSidebar);

    if (state.currentResult) {
        renderExtractionResult(state.currentResult);
    }
})();
