// Creative Prompt Enhancer Interactive Node Extension for ComfyUI

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

function ensureStylesheet() {
    if (document.getElementById("cpe-comfy-style-link")) return;
    const link = document.createElement("link");
    link.id = "cpe-comfy-style-link";
    link.rel = "stylesheet";
    link.href = new URL("./creative_prompt_enhancer.css", import.meta.url).href;
    document.head.appendChild(link);
}

function stopCanvasDrag(el) {
    el.addEventListener("pointerdown", (e) => e.stopPropagation());
    el.addEventListener("mousedown", (e) => e.stopPropagation());
}

function hideNativeToggleWidget(widget) {
    if (!widget || widget._cpeHidden) return;
    widget._cpeHidden = true;
    widget.origType = widget.type;
    widget.origComputeSize = widget.computeSize;
    widget.type = "converted-widget";
    widget.computeSize = () => [0, -4];
    widget.hidden = true;
}

function isCPENode(node) {
    if (!node) return false;
    return (
        node.comfyClass === "CreativePromptEnhancer" ||
        node.constructor?.comfyClass === "CreativePromptEnhancer" ||
        node.type === "CreativePromptEnhancer"
    );
}

function attachCPEUI(node) {
    if (node._cpeAttached) return;
    node._cpeAttached = true;

    ensureStylesheet();

    const cleanups = [];
    const getWidget = (name) => node.widgets?.find((w) => w.name === name);

    // Hide the 4 raw boolean widgets so our signature Forge ON/OFF pill switches drive them cleanly
    const wEnableEnhancer = getWidget("enable_prompt_enhancer");
    const wUseEncoder = getWidget("use_model_encoder");
    const wGenEnhance = getWidget("enable_generation_enhancement");
    const wInstantGen = getWidget("instant_generation");
    hideNativeToggleWidget(wEnableEnhancer);
    hideNativeToggleWidget(wUseEncoder);
    hideNativeToggleWidget(wGenEnhance);
    hideNativeToggleWidget(wInstantGen);

    const root = document.createElement("div");
    root.className = "cpe-comfy-root";

    // ---- 1. Signature Forge Red/Green ON/OFF Pill Toggles ----
    const togglesList = document.createElement("div");
    togglesList.className = "cpe-toggles-list";

    function createPillToggle(widget, title, subtitle) {
        const row = document.createElement("label");
        row.className = "cpe-toggle-row";
        stopCanvasDrag(row);

        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.className = "cpe-pill-checkbox";
        cb.checked = Boolean(widget?.value);
        stopCanvasDrag(cb);

        const meta = document.createElement("div");
        meta.className = "cpe-toggle-meta";
        const lbl = document.createElement("span");
        lbl.className = "cpe-toggle-label";
        lbl.textContent = title;
        meta.appendChild(lbl);

        if (subtitle) {
            const sub = document.createElement("span");
            sub.className = "cpe-toggle-sub";
            sub.textContent = subtitle;
            meta.appendChild(sub);
        }

        cb.addEventListener("change", () => {
            if (widget) {
                widget.value = cb.checked;
                widget.callback?.(cb.checked, app.canvas, node, undefined, undefined);
            }
            node.setDirtyCanvas(true, true);
        });

        row.append(cb, meta);
        togglesList.appendChild(row);
        return { cb, sync: () => { cb.checked = Boolean(widget?.value); } };
    }

    const tEnable = createPillToggle(
        wEnableEnhancer,
        "Enable Prompt Enhancer",
        "OFF: Bypass (pass raw prompt as-is) • ON: Use/generate enhanced prompt"
    );
    const tEncoder = createPillToggle(
        wUseEncoder,
        "Use Model Text Encoder",
        "OFF: Phi-4 (14B, 4-bit) • ON: Connected CLIP (auto-fallback to Phi-4)"
    );
    const tDit = createPillToggle(
        wGenEnhance,
        "Enable Generation Enhancement",
        "* Experimental DiT latent boost (Krea 2, Qwen 2.1, MOSS Image)"
    );
    const tInstant = createPillToggle(
        wInstantGen,
        "Instant Generation",
        "* Auto-queue ComfyUI generation right after Enhance finishes"
    );

    root.appendChild(togglesList);

    // ---- 2. Action Buttons (Enhance / Copy / Clear) ----
    const actionsRow = document.createElement("div");
    actionsRow.className = "cpe-actions-row";

    const enhanceBtn = document.createElement("button");
    enhanceBtn.type = "button";
    enhanceBtn.className = "cpe-btn cpe-btn-primary";
    enhanceBtn.textContent = "✨ Enhance";
    enhanceBtn.title = "Expand Input Prompt into Enhanced Prompt right now";
    stopCanvasDrag(enhanceBtn);

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "cpe-btn";
    copyBtn.textContent = "📋 Copy";
    copyBtn.title = "Copy Enhanced Prompt to clipboard";
    stopCanvasDrag(copyBtn);

    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.className = "cpe-btn";
    clearBtn.textContent = "🧹 Clear";
    clearBtn.title = "Clear Input Prompt and Enhanced Prompt";
    stopCanvasDrag(clearBtn);

    actionsRow.append(enhanceBtn, copyBtn, clearBtn);
    root.appendChild(actionsRow);

    // ---- 3. Live Status & Token Progress Bar ----
    const statusWrap = document.createElement("div");
    statusWrap.className = "cpe-status-wrap";

    const statusLine = document.createElement("div");
    statusLine.className = "cpe-status-line";
    const statusTxt = document.createElement("span");
    statusTxt.className = "cpe-status-text";
    statusTxt.textContent = "Ready • Phi-4 / Model Encoder";
    const pctTxt = document.createElement("span");
    pctTxt.textContent = "";
    statusLine.append(statusTxt, pctTxt);

    const progTrack = document.createElement("div");
    progTrack.className = "cpe-progress-track";
    const progFill = document.createElement("div");
    progFill.className = "cpe-progress-fill";
    progTrack.appendChild(progFill);

    statusWrap.append(statusLine, progTrack);
    root.appendChild(statusWrap);

    function setStatus(text, cls = "", pct = null) {
        statusTxt.textContent = text;
        statusTxt.className = `cpe-status-text ${cls}`.trim();
        if (pct !== null) {
            const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
            progFill.style.width = `${clamped}%`;
            pctTxt.textContent = clamped > 0 ? `${Math.round(clamped)}%` : "";
        }
    }

    function setWidgetText(name, val) {
        const w = getWidget(name);
        if (!w) return;
        w.value = val;
        if (w.inputEl) w.inputEl.value = val;
        w.callback?.(val, app.canvas, node, undefined, undefined);
    }

    // Listen to live backend WebSocket progress for this node
    const onProgress = (event) => {
        const d = event?.detail;
        if (!d) return;
        if (d.node_id && String(d.node_id) !== String(node.id)) return;
        if (d.stage === "error") {
            setStatus(`Error: ${d.text}`, "err", 0);
        } else if (d.stage === "done") {
            setStatus(d.text || "Completed!", "ok", 100);
        } else {
            setStatus(d.text || "Enhancing...", "busy", d.pct ?? 10);
        }
    };
    api.addEventListener("cpe_progress", onProgress);
    cleanups.push(() => api.removeEventListener("cpe_progress", onProgress));

    let isBusy = false;

    enhanceBtn.addEventListener("click", async () => {
        if (isBusy) return;
        const prompt = String(getWidget("input_prompt")?.value || "").trim();
        if (!prompt) {
            setStatus("Enter an Input Prompt first", "err", 0);
            return;
        }

        isBusy = true;
        enhanceBtn.disabled = true;
        enhanceBtn.textContent = "⏳ Enhancing...";
        setStatus("Starting enhancement...", "busy", 5);

        try {
            const payload = {
                node_id: String(node.id),
                prompt,
                use_model_encoder: Boolean(wUseEncoder?.value),
                enhancer_model: String(getWidget("enhancer_model")?.value || ""),
                max_new_tokens: Number(getWidget("max_new_tokens")?.value || 1024),
                temperature: Number(getWidget("temperature")?.value ?? 0.7),
                top_p: Number(getWidget("top_p")?.value ?? 0.9),
            };
            const resp = await api.fetchApi("/cpe/enhance", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || data.error) {
                throw new Error(data.error || `HTTP ${resp.status}`);
            }

            const enhanced = String(data.enhanced_prompt || "").trim();
            setWidgetText("enhanced_prompt", enhanced);
            if (enhanced && wEnableEnhancer && !wEnableEnhancer.value) {
                wEnableEnhancer.value = true;
                tEnable.sync();
                wEnableEnhancer.callback?.(true, app.canvas, node, undefined, undefined);
            }
            node.setDirtyCanvas(true, true);
            setStatus(`Done (${data.backend || "Phi-4"})`, "ok", 100);

            if (Boolean(wInstantGen?.value) && enhanced) {
                setStatus("Instant Generation: queuing...", "ok", 100);
                setTimeout(() => {
                    try {
                        app.queuePrompt(0);
                    } catch (_) {}
                }, 120);
            }
        } catch (err) {
            setStatus(`Failed: ${err.message}`, "err", 0);
        } finally {
            isBusy = false;
            enhanceBtn.disabled = false;
            enhanceBtn.textContent = "✨ Enhance";
        }
    });

    copyBtn.addEventListener("click", async () => {
        const text = String(getWidget("enhanced_prompt")?.value || "").trim();
        if (!text) {
            setStatus("Nothing to copy yet", "err");
            return;
        }
        try {
            await navigator.clipboard.writeText(text);
            const orig = copyBtn.textContent;
            copyBtn.textContent = "✅ Copied";
            setTimeout(() => { copyBtn.textContent = orig; }, 1400);
        } catch (_) {
            setStatus("Clipboard copy blocked by browser", "err");
        }
    });

    clearBtn.addEventListener("click", () => {
        setWidgetText("input_prompt", "");
        setWidgetText("enhanced_prompt", "");
        setStatus("Cleared", "", 0);
        node.setDirtyCanvas(true, true);
    });

    // Attach DOM widget
    const domWidget = node.addDOMWidget("cpe_panel", "cpe_panel", root, {
        serialize: false,
        hideOnZoom: false,
        getMinHeight: () => 258,
        getHeight: () => 258,
    });
    domWidget.serialize = false;
    domWidget.computeSize = (width) => [Math.max(width || 0, 380), 258];
    domWidget.computeLayoutSize = () => ({ minWidth: 380, minHeight: 258 });

    const runCleanups = () => {
        while (cleanups.length > 0) {
            try { cleanups.pop()(); } catch (_) {}
        }
    };

    const origDomRemove = domWidget.onRemove;
    domWidget.onRemove = function (...args) {
        runCleanups();
        return origDomRemove?.apply(this, args);
    };

    const origNodeRemoved = node.onRemoved;
    node.onRemoved = function (...args) {
        runCleanups();
        return origNodeRemoved?.apply(this, args);
    };

    const origConfigure = node.onConfigure;
    node.onConfigure = function (...args) {
        const ret = origConfigure?.apply(this, args);
        tEnable.sync();
        tEncoder.sync();
        tDit.sync();
        tInstant.sync();
        return ret;
    };

    const origExecuted = node.onExecuted;
    node.onExecuted = function (output, ...rest) {
        const ret = origExecuted?.apply(this, [output, ...rest]);
        const text = output?.enhanced_prompt?.[0];
        if (typeof text === "string" && text.trim()) {
            setWidgetText("enhanced_prompt", text);
        }
        return ret;
    };

    const minW = 410;
    const minH = 610;
    if (!node.size || node.size[0] < minW || node.size[1] < minH) {
        node.setSize([Math.max(node.size?.[0] || 0, minW), Math.max(node.size?.[1] || 0, minH)]);
    }
}

app.registerExtension({
    name: "CjBloodZ.CreativePromptEnhancer",
    nodeCreated(node) {
        if (isCPENode(node)) {
            attachCPEUI(node);
        }
    },
});
