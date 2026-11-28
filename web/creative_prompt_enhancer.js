// Creative Prompt Enhancer Interactive Node Extension for ComfyUI

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const ACCENT_STORAGE_KEY = "cpe_comfy_accent";
const THEME_EVENT = "cpe-comfy-theme-updated";

const ACCENT_THEMES = [
    { name: "Amber (Default)", hex: "#ff9900" },
    { name: "Neon Cyan", hex: "#38bdf8" },
    { name: "Emerald", hex: "#10b981" },
    { name: "Violet", hex: "#a855f7" },
    { name: "Rose", hex: "#f43f5e" },
    { name: "Gold", hex: "#eab308" },
    { name: "Cobalt", hex: "#3b82f6" },
    { name: "Silver", hex: "#e2e8f0" },
];

const SVG_CHEVRON = `<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" style="display:inline-block;flex-shrink:0;"><path d="M4 6L8 10L12 6" /></svg>`;

// +16px compensates for the 4 hidden boolean widgets (4 × -4px in LiteGraph layout)
const EXPANDED_DOM_H = 276;
const COLLAPSED_DOM_H = 50;
const MIN_PANEL_W = 360;

function ensureStylesheet() {
    if (document.getElementById("cpe-comfy-style-link")) return;
    const link = document.createElement("link");
    link.id = "cpe-comfy-style-link";
    link.rel = "stylesheet";
    link.href = new URL("./creative_prompt_enhancer.css", import.meta.url).href;
    document.head.appendChild(link);
}

function normalizeHex(hex) {
    if (typeof hex !== "string") return "#ff9900";
    const m = hex.trim().match(/^#?([0-9a-f]{6})$/i);
    return m ? `#${m[1].toLowerCase()}` : "#ff9900";
}

function hexToRgbTriplet(hex) {
    const clean = normalizeHex(hex).slice(1);
    const r = parseInt(clean.slice(0, 2), 16);
    const g = parseInt(clean.slice(2, 4), 16);
    const b = parseInt(clean.slice(4, 6), 16);
    return `${r}, ${g}, ${b}`;
}

function loadAccentHex() {
    try {
        return normalizeHex(localStorage.getItem(ACCENT_STORAGE_KEY) || "#ff9900");
    } catch (_) {
        return "#ff9900";
    }
}

function saveAccentHex(hex) {
    const norm = normalizeHex(hex);
    try {
        localStorage.setItem(ACCENT_STORAGE_KEY, norm);
    } catch (_) {}
    window.dispatchEvent(new CustomEvent(THEME_EVENT, { detail: norm }));
    return norm;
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

function readLinkedPromptIn(node) {
    try {
        const inp = node.inputs?.find((i) => i.name === "prompt_in");
        if (!inp || inp.link == null) return "";
        const graph = node.graph || app.graph;
        const link = graph?.links?.[inp.link];
        if (!link) return "";
        const origin = graph?.getNodeById?.(link.origin_id);
        if (!origin?.widgets?.length) return "";
        const preferred = ["text", "value", "string", "prompt", "input_prompt"];
        for (const name of preferred) {
            const w = origin.widgets.find((x) => x.name === name && typeof x.value === "string");
            if (w && w.value.trim()) return w.value.trim();
        }
        const firstStr = origin.widgets.find((x) => typeof x.value === "string" && x.value.trim());
        return firstStr ? firstStr.value.trim() : "";
    } catch (_) {
        return "";
    }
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

    let isExpanded = node.properties?.cpeExpanded !== false;
    let isBusy = false;

    const root = document.createElement("div");
    root.className = "cpe-comfy-root";

    // ---- Collapsible Accordion Header Bar ----
    const accBar = document.createElement("div");
    accBar.className = "cpe-acc-bar";
    accBar.title = "Click to collapse / expand Enhancer controls";
    stopCanvasDrag(accBar);

    const accLeft = document.createElement("div");
    accLeft.className = "cpe-acc-left";

    const accChevron = document.createElement("span");
    accChevron.className = "cpe-acc-chevron";
    accChevron.innerHTML = SVG_CHEVRON;

    const accTitle = document.createElement("span");
    accTitle.className = "cpe-acc-title";
    accTitle.textContent = "Enhancer Controls";

    const accBadge = document.createElement("span");
    accBadge.className = "cpe-acc-badge";

    const accAuthor = document.createElement("span");
    accAuthor.className = "cpe-acc-author";
    accAuthor.textContent = "by Cj";

    accLeft.append(accChevron, accTitle, accBadge, accAuthor);

    const accRight = document.createElement("div");
    accRight.className = "cpe-acc-right";

    const miniEnhanceBtn = document.createElement("button");
    miniEnhanceBtn.type = "button";
    miniEnhanceBtn.className = "cpe-mini-enhance";
    miniEnhanceBtn.textContent = "✨ Enhance";
    miniEnhanceBtn.title = "Quick Enhance prompt";
    stopCanvasDrag(miniEnhanceBtn);

    const themeBtn = document.createElement("button");
    themeBtn.type = "button";
    themeBtn.className = "cpe-theme-btn";
    themeBtn.title = "Change accent color theme";
    stopCanvasDrag(themeBtn);

    accRight.append(miniEnhanceBtn, themeBtn);
    accBar.append(accLeft, accRight);
    root.appendChild(accBar);

    // ---- Accent Color Palette Popover ----
    const palettePop = document.createElement("div");
    palettePop.className = "cpe-palette-pop";
    stopCanvasDrag(palettePop);

    const swatchMap = new Map();
    for (const t of ACCENT_THEMES) {
        const sw = document.createElement("button");
        sw.type = "button";
        sw.className = "cpe-swatch";
        sw.style.background = t.hex;
        sw.title = t.name;
        stopCanvasDrag(sw);
        sw.addEventListener("click", (e) => {
            e.stopPropagation();
            applyAccent(saveAccentHex(t.hex));
            palettePop.classList.remove("open");
        });
        swatchMap.set(t.hex, sw);
        palettePop.appendChild(sw);
    }

    const customWrap = document.createElement("label");
    customWrap.className = "cpe-swatch cpe-swatch-custom";
    customWrap.title = "Pick any custom color";
    stopCanvasDrag(customWrap);
    const customInput = document.createElement("input");
    customInput.type = "color";
    customInput.value = loadAccentHex();
    customInput.addEventListener("input", () => {
        applyAccent(saveAccentHex(customInput.value));
    });
    customWrap.appendChild(customInput);
    palettePop.appendChild(customWrap);
    root.appendChild(palettePop);

    function applyAccent(hex) {
        const norm = normalizeHex(hex);
        root.style.setProperty("--cpe-accent", norm);
        root.style.setProperty("--cpe-accent-rgb", hexToRgbTriplet(norm));
        themeBtn.style.background = norm;
        customInput.value = norm;
        for (const [k, btn] of swatchMap.entries()) {
            btn.classList.toggle("active", k === norm);
        }
    }

    themeBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (!isExpanded) {
            applyAccordionState(true, true);
        }
        palettePop.classList.toggle("open");
    });

    const onOutsideClick = (e) => {
        if (!palettePop.contains(e.target) && e.target !== themeBtn) {
            palettePop.classList.remove("open");
        }
    };
    document.addEventListener("pointerdown", onOutsideClick);
    cleanups.push(() => document.removeEventListener("pointerdown", onOutsideClick));

    const onSyncTheme = (e) => applyAccent(e.detail || loadAccentHex());
    const onStorage = (e) => {
        if (e.key === ACCENT_STORAGE_KEY && e.newValue) applyAccent(e.newValue);
    };
    window.addEventListener(THEME_EVENT, onSyncTheme);
    window.addEventListener("storage", onStorage);
    cleanups.push(() => {
        window.removeEventListener(THEME_EVENT, onSyncTheme);
        window.removeEventListener("storage", onStorage);
    });

    // ---- Collapsible Body ----
    const bodyEl = document.createElement("div");
    bodyEl.className = "cpe-body";
    root.appendChild(bodyEl);

    // ---- 1. Signature Forge Red/Green ON/OFF Pill Toggles ----
    const togglesList = document.createElement("div");
    togglesList.className = "cpe-toggles-list";

    function updateHeaderBadge() {
        const on = Boolean(wEnableEnhancer?.value);
        accBadge.textContent = on ? "ON" : "OFF";
        accBadge.classList.toggle("is-on", on);
    }

    function createPillToggle(widget, title, subtitle, onChangeExtra = null) {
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
            onChangeExtra?.();
            node.setDirtyCanvas(true, true);
        });

        row.append(cb, meta);
        togglesList.appendChild(row);
        return {
            cb,
            sync: () => {
                cb.checked = Boolean(widget?.value);
                onChangeExtra?.();
            },
        };
    }

    const tEnable = createPillToggle(
        wEnableEnhancer,
        "Enable Prompt Enhancer",
        "OFF: Bypass (use raw prompt) • ON: Use enhanced prompt",
        updateHeaderBadge
    );
    const tEncoder = createPillToggle(
        wUseEncoder,
        "Use Model Text Encoder",
        "OFF: Phi-4 (14B, 4-bit) • ON: Connected CLIP (auto-fallback)"
    );
    const tDit = createPillToggle(
        wGenEnhance,
        "Enable Generation Enhancement",
        "* Experimental DiT latent boost (Krea 2, Qwen 2.1, MOSS)"
    );
    const tInstant = createPillToggle(
        wInstantGen,
        "Instant Generation",
        "* Auto-queue ComfyUI generation right after Enhance"
    );

    bodyEl.appendChild(togglesList);

    // ---- 2. Action Buttons (Enhance / Copy / Clear) ----
    const actionsRow = document.createElement("div");
    actionsRow.className = "cpe-actions-row";

    const enhanceBtn = document.createElement("button");
    enhanceBtn.type = "button";
    enhanceBtn.className = "cpe-btn cpe-btn-primary";
    enhanceBtn.textContent = "✨ Enhance";
    enhanceBtn.title = "Generate a new enhanced prompt now";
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
    bodyEl.appendChild(actionsRow);

    // ---- 3. Live Status & Token Progress Bar ----
    const statusWrap = document.createElement("div");
    statusWrap.className = "cpe-status-wrap";

    const statusLine = document.createElement("div");
    statusLine.className = "cpe-status-line";
    const statusTxt = document.createElement("span");
    statusTxt.className = "cpe-status-text";
    statusTxt.textContent = "Ready • Click ✨ Enhance to expand";
    const pctTxt = document.createElement("span");
    pctTxt.textContent = "";
    statusLine.append(statusTxt, pctTxt);

    const progTrack = document.createElement("div");
    progTrack.className = "cpe-progress-track";
    const progFill = document.createElement("div");
    progFill.className = "cpe-progress-fill";
    progTrack.appendChild(progFill);

    statusWrap.append(statusLine, progTrack);
    bodyEl.appendChild(statusWrap);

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
        if (w.inputEl) {
            w.inputEl.value = val;
            w.inputEl.dispatchEvent(new Event("input", { bubbles: true }));
        }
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

    async function triggerEnhance() {
        if (isBusy) return;
        let prompt = String(getWidget("input_prompt")?.value || "").trim();
        if (!prompt) {
            prompt = readLinkedPromptIn(node);
        }
        if (!prompt) {
            setStatus("Enter an Input Prompt (or connect prompt_in) first", "err", 0);
            if (!isExpanded) applyAccordionState(true, true);
            return;
        }

        isBusy = true;
        enhanceBtn.disabled = true;
        miniEnhanceBtn.disabled = true;
        enhanceBtn.textContent = "⏳ Enhancing...";
        miniEnhanceBtn.textContent = "⏳...";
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
            miniEnhanceBtn.disabled = false;
            enhanceBtn.textContent = "✨ Enhance";
            miniEnhanceBtn.textContent = "✨ Enhance";
        }
    }

    enhanceBtn.addEventListener("click", triggerEnhance);
    miniEnhanceBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        triggerEnhance();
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

    // ---- Attach DOM Widget with Accordion Sizing ----
    const domWidget = node.addDOMWidget("cpe_panel", "cpe_panel", root, {
        serialize: false,
        hideOnZoom: false,
        getMinHeight: () => (isExpanded ? EXPANDED_DOM_H : COLLAPSED_DOM_H),
        getHeight: () => (isExpanded ? EXPANDED_DOM_H : COLLAPSED_DOM_H),
    });
    domWidget.serialize = false;
    domWidget.computeSize = (width) => [
        Math.max(width || 0, MIN_PANEL_W),
        isExpanded ? EXPANDED_DOM_H : COLLAPSED_DOM_H,
    ];
    domWidget.computeLayoutSize = () => ({
        minWidth: MIN_PANEL_W,
        minHeight: isExpanded ? EXPANDED_DOM_H : COLLAPSED_DOM_H,
    });

    function applyAccordionState(expanded, resizeNode = true) {
        const wasExpanded = isExpanded;
        isExpanded = !!expanded;
        if (!node.properties) node.properties = {};
        node.properties.cpeExpanded = isExpanded;

        if (!isExpanded) {
            palettePop.classList.remove("open");
        }

        const domH = isExpanded ? EXPANDED_DOM_H : COLLAPSED_DOM_H;
        root.style.setProperty("--comfy-widget-min-height", `${domH}px`);
        root.classList.toggle("cpe-collapsed", !isExpanded);

        if (resizeNode && node.size) {
            const delta = EXPANDED_DOM_H - COLLAPSED_DOM_H;
            let targetH = node.size[1];
            if (isExpanded && !wasExpanded) {
                targetH = node.size[1] + delta;
            } else if (!isExpanded && wasExpanded) {
                targetH = Math.max(260, node.size[1] - delta);
            } else if (node.computeSize) {
                targetH = Math.max(node.computeSize()[1], targetH);
            }
            const computed = node.computeSize ? node.computeSize() : [410, targetH];
            const finalW = Math.max(node.size[0] || 410, MIN_PANEL_W + 24);
            const finalH = isExpanded ? Math.max(computed[1], targetH) : Math.max(computed[1], targetH);
            node.setSize([finalW, finalH]);
        }
        node.setDirtyCanvas(true, true);
    }

    accBar.addEventListener("click", () => {
        applyAccordionState(!isExpanded, true);
    });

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
        const saved = node.properties?.cpeExpanded;
        applyAccordionState(saved !== false, false);
        if (node.computeSize && node.size) {
            const c = node.computeSize();
            if (node.size[1] < c[1]) {
                node.setSize([Math.max(node.size[0], c[0]), c[1]]);
            }
        }
        return ret;
    };

    // Subtle semi-transparent "by Cj" next to the node title on LiteGraph canvas
    // (hides DOM header fallback once canvas draws; Vue Nodes 2.0 keeps the DOM label)
    let canvasTitleTagDrawn = false;
    const origDrawForeground = node.onDrawForeground;
    node.onDrawForeground = function (ctx, canvas, ...rest) {
        const ret = origDrawForeground?.apply(this, [ctx, canvas, ...rest]);
        if (this.flags?.collapsed || !ctx) return ret;
        if (!canvasTitleTagDrawn) {
            canvasTitleTagDrawn = true;
            accAuthor.style.display = "none";
        }
        if (canvas?.ds?.scale && canvas.ds.scale < 0.4) return ret;

        const lg = globalThis.LiteGraph;
        const titleH = lg?.NODE_TITLE_HEIGHT ?? 30;
        const titleTextY = (lg?.NODE_TITLE_TEXT_Y ?? 20) - titleH;
        const titleText = String(this.getTitle ? this.getTitle() : this.title || "");

        ctx.save();
        try {
            ctx.font = canvas?.title_text_font || "bold 14px Arial";
            const titleW = ctx.measureText(titleText).width;
            const startX = 30 + titleW + 9;

            ctx.font = "500 10.5px system-ui, -apple-system, Segoe UI, sans-serif";
            const tag = "by Cj";
            const tagW = ctx.measureText(tag).width;
            const nodeW = this.size?.[0] || 0;

            if (startX + tagW + 20 <= nodeW) {
                ctx.globalAlpha *= 0.18;
                ctx.fillStyle = lg?.NODE_TEXT_COLOR || "#e2e8f0";
                ctx.textAlign = "left";
                ctx.textBaseline = "alphabetic";
                ctx.fillText(tag, startX, titleTextY);
            }
        } finally {
            ctx.restore();
        }
        return ret;
    };

    applyAccent(loadAccentHex());
    updateHeaderBadge();
    applyAccordionState(isExpanded, false);

    // Initial crisp sizing
    if (node.computeSize) {
        const c = node.computeSize();
        const w = Math.max(node.size?.[0] || 0, 410);
        const h = Math.max(node.size?.[1] || 0, c[1]);
        node.setSize([w, h]);
    }
}

app.registerExtension({
    name: "Cj.CreativePromptEnhancer",
    nodeCreated(node) {
        if (isCPENode(node)) {
            attachCPEUI(node);
        }
    },
});
