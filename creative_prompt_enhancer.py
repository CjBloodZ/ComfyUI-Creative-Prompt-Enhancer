"""
Creative Prompt Enhancer for ComfyUI by CjBloodZ
- Dual Prompt Enhancement: Phi-4 (14B, 4-bit) with ComfyUI VRAM swap OR connected Model Text Encoder (CLIP)
- Hardware DiT Generation Enhancement for Krea 2, Qwen 2.1 / Qwen-Image, and MOSS-Image
- Interactive UI with ON/OFF pill switches, live WebSocket token progress, and Instant Generation
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import gc
import os
import re
import threading
import time
import uuid
import weakref
import zlib
from typing import Any, Callable

import torch
import torch.nn as nn
import torch.nn.functional as F
from aiohttp import web

import comfy.model_management
import folder_paths
from server import PromptServer

# =========================================================================
# CONSTANTS & MODEL DISCOVERY
# =========================================================================

MODEL_HF_REPO = "unsloth/phi-4-bnb-4bit"
MODEL_SUBDIR_NAME = "Phi-4-bnb-4bit"
DEFAULT_PHI4_OPTION = "Phi-4 (14B, 4-bit) [Auto-Download]"

MAX_NEW_TOKENS_DEFAULT = 1024
_MODEL_LOCK = threading.Lock()
_LAST_NODE_CLIPS: dict[str, weakref.ref] = {}


def _candidate_phi4_dirs() -> list[str]:
    models_dir = folder_paths.models_dir
    return [
        os.path.join(models_dir, "text_encoders", MODEL_SUBDIR_NAME),
        os.path.join(models_dir, "text_encoders", "text_encoder", MODEL_SUBDIR_NAME),
        os.path.join(models_dir, "LLM", MODEL_SUBDIR_NAME),
        os.path.join(models_dir, "text_encoder", MODEL_SUBDIR_NAME),
    ]


def _has_hf_model_weights(directory: str) -> bool:
    if not directory or not os.path.isdir(directory):
        return False
    if not os.path.isfile(os.path.join(directory, "config.json")):
        return False
    for fname in os.listdir(directory):
        if fname.endswith(".safetensors") or fname == "model.safetensors.index.json":
            return True
    return False


def get_local_phi4_dir() -> str:
    for d in _candidate_phi4_dirs():
        if _has_hf_model_weights(d):
            return d
    return os.path.join(folder_paths.models_dir, "text_encoders", MODEL_SUBDIR_NAME)


def list_enhancer_models() -> list[str]:
    """Lists Phi-4 default plus any additional local HuggingFace causal LM folders in text_encoders / LLM."""
    options = [DEFAULT_PHI4_OPTION]
    seen_names = {MODEL_SUBDIR_NAME.lower()}
    models_dir = folder_paths.models_dir
    search_roots = [
        os.path.join(models_dir, "text_encoders"),
        os.path.join(models_dir, "text_encoders", "text_encoder"),
        os.path.join(models_dir, "LLM"),
    ]
    for root in search_roots:
        if not os.path.isdir(root):
            continue
        try:
            for entry in sorted(os.listdir(root)):
                full = os.path.join(root, entry)
                if entry.lower() in seen_names:
                    continue
                if _has_hf_model_weights(full):
                    seen_names.add(entry.lower())
                    options.append(entry)
        except OSError:
            continue
    return options


def resolve_enhancer_model_dir(selected_model: str) -> str:
    if not selected_model or selected_model == DEFAULT_PHI4_OPTION:
        return get_local_phi4_dir()

    models_dir = folder_paths.models_dir
    safe_name = os.path.basename(selected_model)
    for root in (
        os.path.join(models_dir, "text_encoders"),
        os.path.join(models_dir, "text_encoders", "text_encoder"),
        os.path.join(models_dir, "LLM"),
    ):
        cand = os.path.join(root, safe_name)
        if _has_hf_model_weights(cand):
            return cand
    return get_local_phi4_dir()


def clean_generated_text(raw_output: str) -> str:
    """Cleans up special tokens, reasoning tags, and common LLM prefixes."""
    if "</think>" in raw_output:
        raw_output = raw_output.rpartition("</think>")[-1].strip()
    elif "<think>" in raw_output:
        raw_output = raw_output.replace("<think>", "").strip()

    if (raw_output.startswith('"') and raw_output.endswith('"')) or (
        raw_output.startswith("'") and raw_output.endswith("'")
    ):
        raw_output = raw_output[1:-1].strip()

    raw_output = re.sub(r"[\U00010000-\U0010ffff]", "", raw_output).strip()

    for prefix in (
        "Enhanced prompt:",
        "Prompt:",
        "Here is the enhanced prompt:",
        "Here's the enhanced prompt:",
        "Here is an enhanced prompt:",
        "Here's an enhanced prompt:",
        "Image prompt:",
    ):
        if raw_output.lower().startswith(prefix.lower()):
            raw_output = raw_output[len(prefix):].strip()

    if (raw_output.startswith('"') and raw_output.endswith('"')) or (
        raw_output.startswith("'") and raw_output.endswith("'")
    ):
        raw_output = raw_output[1:-1].strip()

    return raw_output.strip()


# =========================================================================
# SYSTEM PROMPT BUFFER (EXACT ORIGINAL CREATIVE PROMPT ENHANCER PROMPT)
# =========================================================================

_INTERNAL_BLOB = (
    b"eNpVVcty20YQvPMr5qRHFQgldiK7eEgVLVGJqmRJJcpOKS4flsAA2HCxi+wuSMEn/0Pyhf6S9CxIU76wiH32dPf0PrmelGdSltjo"
    b"yHTvXdtFmvuiwWcRMVPShWcV9Ybpow69MnSpPaaczydPrvcUVViTDhQdRa9sqJxvKTZMfWB/HEjbro90kuYMDrK1LF3Y2ujQkK5o"
    b"63WMbLEQ1zns9GSUrXtV8ykGsVjRypkyI92qWtsEJqPOu7IvonZ2WntVcpplqtmyVzIsK6SarY4NBV1jYy/FcsAdURcoPeoQ/ZBP"
    b"Jhd3Dwt6+HCzWM4mP+d0pX2I00e3Bqw/2DsQox1gDjNaRmxL9VWyiAJbgC+YykSLGcb7ZEGrUFLoV39jHOBjIH7uPIcgZCrAce1w"
    b"JnRliWeVisnpljegAOxRy1FNXccWpAU6OZ5T1zjw4arjjI7noMyYHhWM5Y6jj82eidC4bTg+zSev8oOG73Xh3XQJ+YbIxuDgGc3b"
    b"zuhq+EG0ktVYyEZvdEkhCvN1RuVgVQvuUHPApSPyolEe6NlXvaESoLUBXM7rPEPJqq5FES6p7UPRG+UPu9faJil02ykh6QVBnQui"
    b"V0bOC4nRMLHdaO9sC8rhw/CiiFPaNhorgHMQh1UK2AWNuBJlFc7LD3TqYj55nUNGr+Hv91zqvqV5qbo4snhy8XD9eH0xvzmd0SWn"
    b"JpADoHrNEYqk9RWc9ZKundOEC9Ht7vbmiVSPBTYmrnyrrTOuHghyY6PanzSbENGUriu6F2Vh5K4Z6IwuwEsLQMWMQseFqGPAGbYX"
    b"qBx/69iA+469cHR2eXeVkdF1k9or+SFkaWei2ztjpq6qMATCwSw4HpWrtGnPYOEAWLhc2/w7oFeXyIEoWBwED/izXHMsGvy5x8KY"
    b"rHO7+Lh4IBFEuCtUC6UT0nTBDl6ScIVmanK6tiGyKrNDWaiUtizYM0r1SxDBpCFMwROCSGyn7Zq2KqDmTk6FrE6ajJ/H81e+Dw0a"
    b"AXckK8EaB6viJnhP7gkJSSH14BzLZu/rQ9WvL6Xi369T3ckuwsJBhdAgajxaG6JqhdAcMnFn6H2lEAKhUFFmBPPGmR4dDJ+RZ1vu"
    b"RoV16YIOyCGltH8++SWH14xepT7BxQYwjwQAejtEMWIlNCng9Xo9RqjF7lSNLG40tiK1B/r29T/0AqcYrSVZB2qddUUDi/ILgndn"
    b"Zylad5yks6Yr44p1wiqdh2iIU9wGCou9Kb9bLZ/8mtNfEpDv+i9fts6XtDSum+3aC2G4wtsCkxmgkWlJsZRhyCPkP86SzGoGaPrD"
    b"SG+AbhclXMrI27X8toDMvtNcsHyukOX0T590SN8Sc01UAl++kSDW7v7L24HmQSDSHK5CyO53oiG96+smBYRHzyP00ksnWu2VBphQ"
    b"eN2J0UM+Oc/pg0VM+YCpd6bnDvJCqT+9sAu6cFjDY5AhHBPvdHL+07ev/745fztycQqCYQswq8KMPqWHZjk+F1B/cYjCeXoZPtP0"
    b"N/r0KM8Eku5yF7NYeEjFccnNTp2zJcwqZjmix2SXvaHGZWP2TZfJ2RB18Yy4SH18RFcerWPrz/nkTU53fZQn/ApWVShx95lCbnwH"
    b"5ez9gz5GIV4xB7MxC46Qct3IiyfkZeDdxV0ztsqvS7e1+f9figoj"
)


def get_system_prompt() -> str:
    try:
        return zlib.decompress(base64.b64decode(_INTERNAL_BLOB)).decode("utf-8")
    except Exception:
        return "Enhance the user's prompt for aesthetic visual generation."


# =========================================================================
# PROGRESS & WEBSOCKET NOTIFICATIONS
# =========================================================================

def _format_progress_bar(current: int, total: int, width: int = 20) -> str:
    total = max(1, total)
    current = min(current, total)
    pct = min(100.0, (current / total) * 100.0)
    filled = int(width * pct / 100.0)
    bar = "#" * filled + "-" * (width - filled)
    return f"[{bar}] {pct:.0f}% ({current}/{total} tokens)"


def _send_ui_progress(node_id: str | None, stage: str, pct: float = 0.0, text: str = "") -> None:
    try:
        server = getattr(PromptServer, "instance", None)
        if server is not None:
            server.send_sync(
                "cpe_progress",
                {
                    "node_id": str(node_id) if node_id is not None else "",
                    "stage": stage,
                    "pct": round(float(pct), 1),
                    "text": text,
                },
            )
    except Exception:
        pass


# =========================================================================
# COMFYUI VRAM SWAP & PHI-4 ON-DEMAND PIPELINE
# =========================================================================

@contextlib.contextmanager
def _silence_hf_loading():
    try:
        from transformers.utils import logging as tf_logging
        tf_logging.set_verbosity_error()
        tf_logging.disable_progress_bar()
    except Exception:
        pass
    try:
        from huggingface_hub.utils import disable_progress_bars
        disable_progress_bars()
    except Exception:
        pass
    yield


def _ensure_phi4_downloaded(target_dir: str, node_id: str | None = None) -> str:
    if _has_hf_model_weights(target_dir):
        return target_dir

    print(f"\n[Creative Prompt Enhancer] Model not found locally. Downloading '{MODEL_HF_REPO}'...")
    print(f"[Creative Prompt Enhancer] Target path: {target_dir}")
    _send_ui_progress(node_id, "downloading", 0.0, "Downloading Phi-4 (14B, 4-bit)...")
    os.makedirs(target_dir, exist_ok=True)

    try:
        from huggingface_hub import snapshot_download
        from huggingface_hub.utils import enable_progress_bars
        import tqdm.auto

        enable_progress_bars()

        class _DownloadBar(tqdm.auto.tqdm):
            def __init__(self, *args, **kwargs):
                desc = kwargs.get("desc", "") or "Downloading"
                clean = os.path.basename(desc) if desc else "Downloading"
                if not clean.startswith("[Creative Prompt Enhancer]"):
                    kwargs["desc"] = f"[Creative Prompt Enhancer] {clean}".strip()
                kwargs["ncols"] = 95
                kwargs["leave"] = True
                super().__init__(*args, **kwargs)

            def update(self, n=1):
                super().update(n)
                if self.total and self.total > 0:
                    pct = min(100.0, (self.n / self.total) * 100.0)
                    _send_ui_progress(node_id, "downloading", pct, f"Downloading Phi-4: {pct:.1f}%")

        snapshot_download(
            repo_id=MODEL_HF_REPO,
            local_dir=target_dir,
            tqdm_class=_DownloadBar,
        )
        print("\n[Creative Prompt Enhancer] Phi-4 download completed!")
    except Exception as e:
        raise RuntimeError(f"Failed to download {MODEL_HF_REPO}: {e}") from e

    return target_dir


def _temporarily_unload_comfy_encoders() -> list:
    """Temporarily offloads ComfyUI loaded text encoders from VRAM to make room for Phi-4."""
    unloaded = []
    loaded_list = getattr(comfy.model_management, "current_loaded_models", None)
    if not loaded_list:
        return unloaded

    for i in range(len(loaded_list) - 1, -1, -1):
        cur = loaded_list[i]
        if cur.is_dead() or cur.model is None:
            continue
        inner = getattr(cur.model, "model", None)
        if inner is None:
            continue
        cname = inner.__class__.__name__.lower()
        is_encoder = any(
            k in cname for k in ("text", "clip", "t5", "umt5", "qwen", "gemma", "ministral", "llama", "encoder")
        ) and not any(skip in cname for skip in ("unet", "dit", "diffusion", "vae"))
        if is_encoder:
            patcher = cur.model
            loaded_mb = cur.model_loaded_memory() / (1024 ** 2)
            print(f"[Creative Prompt Enhancer] Offloading ComfyUI text encoder '{inner.__class__.__name__}' (~{loaded_mb:.1f} MB VRAM)...")
            try:
                cur.model_unload()
                loaded_list.pop(i)
                unloaded.append(patcher)
            except Exception as e:
                print(f"[Creative Prompt Enhancer] Notice offloading encoder: {e}")

    if unloaded:
        comfy.model_management.soft_empty_cache()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    return unloaded


def _restore_comfy_encoders(unloaded: list) -> None:
    if not unloaded:
        return
    try:
        print(f"[Creative Prompt Enhancer] Restoring {len(unloaded)} ComfyUI text encoder(s)...")
        comfy.model_management.load_models_gpu(unloaded)
    except Exception as e:
        print(f"[Creative Prompt Enhancer] Notice restoring encoder: {e}")


class _TokenProgressCriteria:
    def __init__(self, prompt_len: int, max_new_tokens: int, node_id: str | None = None, label: str = "Phi-4"):
        self.prompt_len = prompt_len
        self.max_new_tokens = max(1, max_new_tokens)
        self.node_id = node_id
        self.label = label
        self.last_count = 0
        self.last_ws_time = 0.0
        print(f"[Creative Prompt Enhancer] {self.label}: {_format_progress_bar(0, self.max_new_tokens)}", end="", flush=True)

    def __call__(self, input_ids: torch.LongTensor, scores: torch.FloatTensor, **kwargs) -> bool:
        tokens = max(0, int(input_ids.shape[-1]) - self.prompt_len)
        if tokens != self.last_count:
            self.last_count = tokens
            print(
                f"\r[Creative Prompt Enhancer] {self.label}: {_format_progress_bar(tokens, self.max_new_tokens)}",
                end="",
                flush=True,
            )
            now = time.monotonic()
            if now - self.last_ws_time >= 0.15:
                self.last_ws_time = now
                pct = min(100.0, (tokens / self.max_new_tokens) * 100.0)
                _send_ui_progress(
                    self.node_id,
                    "generating",
                    pct,
                    f"{self.label}: {pct:.0f}% ({tokens}/{self.max_new_tokens} tok)",
                )
        return False

    def finish(self):
        bar = _format_progress_bar(self.last_count, self.max_new_tokens)
        print(f"\r[Creative Prompt Enhancer] {self.label}: {bar}. Completed!\n", flush=True)


def run_hf_llm_enhancement(
    user_prompt: str,
    selected_model: str = DEFAULT_PHI4_OPTION,
    max_new_tokens: int = MAX_NEW_TOKENS_DEFAULT,
    temperature: float = 0.7,
    top_p: float = 0.9,
    node_id: str | None = None,
) -> str:
    """Runs prompt enhancement using Phi-4 (14B, 4-bit) or another local HF causal LM with smart VRAM swap."""
    try:
        import bitsandbytes  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "Package 'bitsandbytes' is required for Phi-4 (4-bit). "
            "Install dependencies via: pip install -r custom_nodes/ComfyUI-Creative-Prompt-Enhancer/requirements.txt"
        ) from exc

    try:
        import accelerate  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "Package 'accelerate' is required for Phi-4 loading. "
            "Install dependencies via: pip install -r custom_nodes/ComfyUI-Creative-Prompt-Enhancer/requirements.txt"
        ) from exc

    from transformers import AutoModelForCausalLM, AutoTokenizer, StoppingCriteriaList

    with _MODEL_LOCK:
        model_dir = resolve_enhancer_model_dir(selected_model)
        if selected_model == DEFAULT_PHI4_OPTION or not _has_hf_model_weights(model_dir):
            model_dir = _ensure_phi4_downloaded(model_dir, node_id=node_id)

        unloaded = _temporarily_unload_comfy_encoders()
        model = None
        tokenizer = None
        inputs = None
        outputs = None
        try:
            device = "cuda" if torch.cuda.is_available() else "cpu"
            label = "Phi-4" if MODEL_SUBDIR_NAME.lower() in model_dir.lower() else os.path.basename(model_dir)
            _send_ui_progress(node_id, "loading", 5.0, f"Loading {label}...")
            t_start = time.time()

            with _silence_hf_loading():
                tokenizer = AutoTokenizer.from_pretrained(model_dir)
                load_kwargs: dict[str, Any] = {
                    "low_cpu_mem_usage": True,
                }
                if device == "cuda":
                    load_kwargs["device_map"] = "cuda"
                    load_kwargs["dtype"] = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
                else:
                    load_kwargs["dtype"] = torch.float32
                model = AutoModelForCausalLM.from_pretrained(model_dir, **load_kwargs)

            load_time = time.time() - t_start
            print(f"[Creative Prompt Enhancer] {label} loaded in {load_time:.2f}s. Enhancing prompt...")

            messages = [
                {"role": "system", "content": get_system_prompt()},
                {"role": "user", "content": user_prompt.strip()},
            ]
            if hasattr(tokenizer, "apply_chat_template") and getattr(tokenizer, "chat_template", None):
                formatted = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            else:
                formatted = f"{get_system_prompt()}\n\nUser request: {user_prompt.strip()}\n\nEnhanced prompt:"

            inputs = tokenizer(formatted, return_tensors="pt").to(device)
            prompt_len = int(inputs.input_ids.shape[1])
            max_tok = max(32, min(int(max_new_tokens), 4096))

            progress = _TokenProgressCriteria(prompt_len, max_tok, node_id=node_id, label=label)
            t_gen = time.time()
            with torch.inference_mode():
                outputs = model.generate(
                    **inputs,
                    max_new_tokens=max_tok,
                    do_sample=temperature > 0.0,
                    temperature=max(0.01, float(temperature)) if temperature > 0.0 else None,
                    top_p=float(top_p) if temperature > 0.0 else None,
                    stopping_criteria=StoppingCriteriaList([progress]),
                )
            progress.finish()
            gen_time = time.time() - t_gen
            raw = tokenizer.decode(outputs[0][prompt_len:], skip_special_tokens=True).strip()
            final_text = clean_generated_text(raw)
            print(f"[Creative Prompt Enhancer] Completed in {gen_time:.2f}s.")
            _send_ui_progress(node_id, "done", 100.0, f"Done in {gen_time:.1f}s ({label})")
            return final_text
        finally:
            del model, inputs, outputs, tokenizer
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            _restore_comfy_encoders(unloaded)


# =========================================================================
# COMFYUI NATIVE MODEL TEXT ENCODER (CLIP) GENERATION
# =========================================================================

def _clip_supports_generation(clip: Any) -> bool:
    if clip is None:
        return False
    if not (hasattr(clip, "generate") and hasattr(clip, "tokenize") and hasattr(clip, "decode")):
        return False
    csm = getattr(clip, "cond_stage_model", None)
    if csm is None:
        return False
    cname = csm.__class__.__name__.lower()
    if any(k in cname for k in ("t5", "umt5", "sd1clip", "sdxlclip", "clip_l", "clip_g")):
        return False
    return True


def run_clip_encoder_enhancement(
    clip: Any,
    user_prompt: str,
    max_new_tokens: int = MAX_NEW_TOKENS_DEFAULT,
    temperature: float = 0.7,
    top_p: float = 0.9,
    seed: int | None = None,
    node_id: str | None = None,
) -> str:
    """Uses ComfyUI's native LLM-backed CLIP text encoder (Krea 2, Qwen 2.1, MOSS, Gemma, Ministral, etc.)."""
    if not _clip_supports_generation(clip):
        raise ValueError("Connected CLIP encoder does not support autoregressive text generation.")

    sys_prompt = get_system_prompt()
    max_tok = max(32, min(int(max_new_tokens), 4096))
    _send_ui_progress(node_id, "generating", 10.0, "Enhancing with Model Text Encoder...")

    t_start = time.time()
    try:
        tokens = clip.tokenize(
            user_prompt.strip(),
            skip_template=False,
            min_length=1,
            thinking=False,
            system_prompt=sys_prompt,
        )
    except TypeError:
        tokens = clip.tokenize(f"{sys_prompt}\n\nUser request: {user_prompt.strip()}")

    gen_seed = int(seed) if seed is not None and int(seed) > 0 else int(time.time() * 1000) % (2**31 - 1)
    generated_ids = clip.generate(
        tokens,
        do_sample=temperature > 0.0,
        max_length=max_tok,
        temperature=max(0.01, float(temperature)),
        top_k=50,
        top_p=float(top_p),
        min_p=0.0,
        repetition_penalty=1.05,
        seed=gen_seed,
    )
    raw = clip.decode(generated_ids, skip_special_tokens=True)
    result = clean_generated_text(raw)
    elapsed = time.time() - t_start
    print(f"[Creative Prompt Enhancer] Model Text Encoder completed in {elapsed:.2f}s.")
    _send_ui_progress(node_id, "done", 100.0, f"Done in {elapsed:.1f}s (Model Encoder)")
    return result


def enhance_prompt(
    user_prompt: str,
    *,
    use_model_encoder: bool = False,
    enhancer_model: str = DEFAULT_PHI4_OPTION,
    clip: Any = None,
    max_new_tokens: int = MAX_NEW_TOKENS_DEFAULT,
    temperature: float = 0.7,
    top_p: float = 0.9,
    seed: int | None = None,
    node_id: str | None = None,
) -> tuple[str, str]:
    """
    Main enhancement router:
      - If use_model_encoder is True and a generative CLIP is available, runs native CLIP generation.
      - Otherwise (or on embedding-only fallback), runs Phi-4 (14B, 4-bit) / selected HF LLM.
    Returns: (enhanced_text, backend_used_label)
    """
    clean_input = (user_prompt or "").strip()
    if not clean_input:
        return "", "empty"

    if use_model_encoder:
        active_clip = clip
        if active_clip is None and node_id and str(node_id) in _LAST_NODE_CLIPS:
            active_clip = _LAST_NODE_CLIPS[str(node_id)]()

        if _clip_supports_generation(active_clip):
            try:
                res = run_clip_encoder_enhancement(
                    active_clip,
                    clean_input,
                    max_new_tokens=max_new_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    seed=seed,
                    node_id=node_id,
                )
                if res and len(res.strip()) > 5:
                    return res, "Model Text Encoder"
            except Exception as e:
                print(f"[Creative Prompt Enhancer] Model Text Encoder fallback to Phi-4 ({e})")
                _send_ui_progress(node_id, "fallback", 15.0, "Encoder unsupported — switching to Phi-4...")
        else:
            print("[Creative Prompt Enhancer] No generative CLIP available for this node. Falling back to Phi-4.")
            _send_ui_progress(node_id, "fallback", 15.0, "No generative CLIP — using Phi-4...")

    res = run_hf_llm_enhancement(
        clean_input,
        selected_model=enhancer_model,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        top_p=top_p,
        node_id=node_id,
    )
    return res, enhancer_model


# =========================================================================
# OMNI DiT GENERATION ENHANCER (KREA 2 / MOSS-IMAGE / QWEN 2.1 / QWEN-IMAGE)
# =========================================================================

TOP_TIER_PROFILE = (0.4, 0.5, 0.7, 0.95, 1.6, 2.4, 3.2, 3.9, 4.6, 5.0, 4.5, 3.5)
DEFAULT_DIT_STRENGTH = 1.15
DEFAULT_DIT_FOCUS = 1.15


def detect_dit_model_type(diffusion_model: nn.Module | None) -> tuple[str | None, nn.Module | None]:
    if diffusion_model is None:
        return None, None

    if hasattr(diffusion_model, "txtfusion"):
        target = getattr(diffusion_model, "txtfusion", None)
        if target is not None:
            return "krea2", target

    if hasattr(diffusion_model, "text_embedder"):
        target = getattr(diffusion_model, "text_embedder", None)
        if target is not None:
            return "moss", target

    cls_name = diffusion_model.__class__.__name__.lower()
    if hasattr(diffusion_model, "txt_in") and ("qwenimage21" in cls_name or hasattr(diffusion_model, "build_sequence")):
        target = getattr(diffusion_model, "txt_in", None)
        if target is not None:
            return "qwen21", target

    if hasattr(diffusion_model, "txt_in") and (hasattr(diffusion_model, "txt_norm") or "qwenimage" in cls_name):
        target = getattr(diffusion_model, "txt_in", None)
        if target is not None:
            return "qwen_image", target

    for name, module in diffusion_model.named_modules():
        if "txtfusion" in name.lower() or hasattr(module, "layerwise_blocks"):
            return "krea2", module
        if "text_embedder" in name.lower():
            return "moss", module
        if name == "txt_in":
            return "qwen21", module

    return None, None


def _soft_knee_clamp(ref_out: torch.Tensor, cand_out: torch.Tensor, out_dtype: torch.dtype, cap: float = 2.0) -> torch.Tensor:
    if not torch.isfinite(cand_out).all():
        return ref_out
    ref_fp32 = ref_out.detach().float()
    cand_fp32 = cand_out.detach().float()
    delta = cand_fp32 - ref_fp32

    ref_rms = torch.sqrt(torch.mean(ref_fp32 ** 2, dim=-1, keepdim=True)).clamp_min(1e-7)
    delta_rms = torch.sqrt(torch.mean(delta ** 2, dim=-1, keepdim=True)).clamp_min(1e-7)
    rel_ratio = delta_rms / ref_rms

    damping = torch.where(
        rel_ratio <= cap,
        torch.ones_like(rel_ratio),
        torch.sqrt(cap / rel_ratio),
    ).clamp(max=1.0)
    return (ref_fp32 + delta * damping).to(dtype=out_dtype)


def _run_krea2_parts(txtfusion: nn.Module, x_in: torch.Tensor, tap_weights: torch.Tensor, mask=None, transformer_options=None):
    transformer_options = transformer_options or {}
    b, seq, taps, dim = x_in.shape
    y = x_in.clone().reshape(b * seq, taps, dim)

    for block in getattr(txtfusion, "layerwise_blocks", []):
        y = block(y.contiguous(), mask=None, transformer_options=transformer_options)

    tap_mix = y.reshape(b, seq, taps, dim).permute(0, 1, 3, 2).contiguous()
    tap_mix = tap_mix * tap_weights.view(1, 1, 1, taps).to(dtype=tap_mix.dtype)

    projector = getattr(txtfusion, "projector", None)
    projected = projector(tap_mix).squeeze(-1) if projector is not None else tap_mix.squeeze(-1)

    for block in getattr(txtfusion, "refiner_blocks", []):
        projected = block(projected, mask=mask, transformer_options=transformer_options)
    return projected


def _make_cache_key(x: torch.Tensor, cond_flag: tuple | None) -> tuple:
    flat = x.flatten()
    first_v = round(float(flat[0].item()), 4) if flat.numel() > 0 else 0.0
    last_v = round(float(flat[-1].item()), 4) if flat.numel() > 0 else 0.0
    return (tuple(x.shape), str(x.dtype), str(x.device), first_v, last_v, cond_flag)


def _apply_dit_enhancer_patch(model, strength: float = DEFAULT_DIT_STRENGTH, object_focus: float = DEFAULT_DIT_FOCUS):
    """Returns a cloned ModelPatcher with DiT latent enhancement wrapped cleanly for Krea 2 / MOSS / Qwen."""
    m = model.clone()
    diffusion_model = m.get_model_object("diffusion_model")
    model_type, target_module = detect_dit_model_type(diffusion_model)
    if model_type is None or target_module is None:
        return m, None

    previous_wrapper = m.model_options.get("model_function_wrapper", None)
    step_cache: dict[tuple, torch.Tensor] = {}

    def _enhance_krea2(orig_fwd, args, kw, cond_or_uncond):
        x = args[0]
        mask = kw.get("mask", args[1] if len(args) > 1 else None)
        t_opts = kw.get("transformer_options", args[2] if len(args) > 2 else {})
        if cond_or_uncond is not None and all(f == 1 for f in cond_or_uncond):
            return orig_fwd(x, mask=mask, transformer_options=t_opts)

        key = _make_cache_key(x, tuple(cond_or_uncond) if cond_or_uncond is not None else None)
        if key in step_cache and step_cache[key].device == x.device and step_cache[key].dtype == x.dtype:
            return step_cache[key].clone()

        def _proc(t_in: torch.Tensor) -> torch.Tensor:
            _, _, taps, _ = t_in.shape
            w_tensor = torch.tensor(TOP_TIER_PROFILE, device=t_in.device, dtype=t_in.dtype)
            if len(w_tensor) != taps:
                w_tensor = F.interpolate(w_tensor.view(1, 1, -1), size=taps, mode="linear", align_corners=True).view(taps)
            gains = (1.0 + float(strength) * (w_tensor - 1.0)).to(dtype=t_in.dtype)

            t_float = t_in.float()
            if float(object_focus) > 0.0:
                mean_tok = t_float.mean(dim=1, keepdim=True)
                delta_tok = t_float - mean_tok
                norms = torch.norm(delta_tok, dim=-1, keepdim=True).clamp_min(1e-6)
                rel = (norms / norms.mean(dim=1, keepdim=True)).clamp(0.5, 3.0)
                t_cand = (mean_tok + delta_tok * (1.0 + 1.2 * float(object_focus) * float(strength) * rel)).to(dtype=t_in.dtype)
            else:
                t_cand = t_in

            ref_out = orig_fwd(t_in.clone(), mask=mask, transformer_options=t_opts)
            cand_out = _run_krea2_parts(target_module, t_cand, gains, mask=mask, transformer_options=t_opts)
            return _soft_knee_clamp(ref_out, cand_out, t_in.dtype)

        if cond_or_uncond is not None and any(f == 1 for f in cond_or_uncond):
            c_idx = [i for i, f in enumerate(cond_or_uncond) if f == 0]
            u_idx = [i for i, f in enumerate(cond_or_uncond) if f == 1]
            out_c = _proc(x[c_idx]) if c_idx else None
            out_u = orig_fwd(x[u_idx], mask=mask, transformer_options=t_opts) if u_idx else None
            sample_out = out_c if out_c is not None else out_u
            res = torch.empty((x.shape[0],) + tuple(sample_out.shape[1:]), dtype=sample_out.dtype, device=sample_out.device)
            if out_c is not None:
                res[c_idx] = out_c.to(dtype=sample_out.dtype)
            if out_u is not None:
                res[u_idx] = out_u.to(dtype=sample_out.dtype)
        else:
            res = _proc(x)

        if len(step_cache) > 8:
            step_cache.clear()
        step_cache[key] = res.detach()
        return res

    def _enhance_moss(orig_fwd, args, kw, cond_or_uncond):
        x = args[0]
        pe = kw.get("pe", args[1] if len(args) > 1 else None)
        t_opts = kw.get("transformer_options", args[2] if len(args) > 2 else {})
        mask = kw.get("mask", args[3] if len(args) > 3 else None)
        if cond_or_uncond is not None and all(f == 1 for f in cond_or_uncond):
            return orig_fwd(x, pe, t_opts, mask)

        key = _make_cache_key(x, tuple(cond_or_uncond) if cond_or_uncond is not None else None)
        if key in step_cache and step_cache[key].device == x.device and step_cache[key].dtype == x.dtype:
            return step_cache[key].clone()

        def _proc(t_in: torch.Tensor) -> torch.Tensor:
            _, _, dim_sub = t_in.shape
            t_float = t_in.float()
            mean_tok = t_float.mean(dim=1, keepdim=True)
            delta_tok = t_float - mean_tok
            norms = torch.norm(delta_tok, dim=-1, keepdim=True).clamp_min(1e-6)
            rel = (norms / norms.mean(dim=1, keepdim=True)).clamp(0.5, 3.0)
            boosted = mean_tok + delta_tok * (1.0 + 1.2 * float(object_focus) * float(strength) * rel)

            band_w = F.interpolate(
                torch.tensor(TOP_TIER_PROFILE, device=t_in.device, dtype=torch.float32).view(1, 1, -1),
                size=dim_sub,
                mode="linear",
                align_corners=True,
            ).view(1, 1, dim_sub)
            x_cand = (boosted * (1.0 + 0.6 * float(strength) * (band_w - 1.0))).to(dtype=t_in.dtype)

            ref_out = orig_fwd(t_in.clone(), pe, t_opts, mask)
            cand_out = orig_fwd(x_cand, pe, t_opts, mask)
            return _soft_knee_clamp(ref_out, cand_out, t_in.dtype)

        if cond_or_uncond is not None and any(f == 1 for f in cond_or_uncond):
            c_idx = [i for i, f in enumerate(cond_or_uncond) if f == 0]
            u_idx = [i for i, f in enumerate(cond_or_uncond) if f == 1]
            out_c = _proc(x[c_idx]) if c_idx else None
            out_u = orig_fwd(x[u_idx], pe, t_opts, mask) if u_idx else None
            sample_out = out_c if out_c is not None else out_u
            res = torch.empty((x.shape[0],) + tuple(sample_out.shape[1:]), dtype=sample_out.dtype, device=sample_out.device)
            if out_c is not None:
                res[c_idx] = out_c.to(dtype=sample_out.dtype)
            if out_u is not None:
                res[u_idx] = out_u.to(dtype=sample_out.dtype)
        else:
            res = _proc(x)

        if len(step_cache) > 8:
            step_cache.clear()
        step_cache[key] = res.detach()
        return res

    def _enhance_qwen(orig_fwd, args, kw, cond_or_uncond):
        x = args[0]
        if cond_or_uncond is not None and all(f == 1 for f in cond_or_uncond):
            return orig_fwd(x)

        key = _make_cache_key(x, tuple(cond_or_uncond) if cond_or_uncond is not None else None)
        if key in step_cache and step_cache[key].device == x.device and step_cache[key].dtype == x.dtype:
            return step_cache[key].clone()

        def _proc(t_in: torch.Tensor) -> torch.Tensor:
            _, _, dim_sub = t_in.shape
            t_float = t_in.float()
            mean_tok = t_float.mean(dim=1, keepdim=True)
            delta_tok = t_float - mean_tok
            norms = torch.norm(delta_tok, dim=-1, keepdim=True).clamp_min(1e-6)
            rel = (norms / norms.mean(dim=1, keepdim=True)).clamp(0.5, 3.0)
            boosted = mean_tok + delta_tok * (1.0 + 1.2 * float(object_focus) * float(strength) * rel)

            band_w = F.interpolate(
                torch.tensor(TOP_TIER_PROFILE, device=t_in.device, dtype=torch.float32).view(1, 1, -1),
                size=dim_sub,
                mode="linear",
                align_corners=True,
            ).view(1, 1, dim_sub)
            x_cand = (boosted * (1.0 + 0.6 * float(strength) * (band_w - 1.0))).to(dtype=t_in.dtype)

            ref_out = orig_fwd(t_in.clone())
            cand_out = orig_fwd(x_cand)
            return _soft_knee_clamp(ref_out, cand_out, t_in.dtype)

        if cond_or_uncond is not None and any(f == 1 for f in cond_or_uncond):
            c_idx = [i for i, f in enumerate(cond_or_uncond) if f == 0]
            u_idx = [i for i, f in enumerate(cond_or_uncond) if f == 1]
            out_c = _proc(x[c_idx]) if c_idx else None
            out_u = orig_fwd(x[u_idx]) if u_idx else None
            sample_out = out_c if out_c is not None else out_u
            res = torch.empty((x.shape[0],) + tuple(sample_out.shape[1:]), dtype=sample_out.dtype, device=sample_out.device)
            if out_c is not None:
                res[c_idx] = out_c.to(dtype=sample_out.dtype)
            if out_u is not None:
                res[u_idx] = out_u.to(dtype=sample_out.dtype)
        else:
            res = _proc(x)

        if len(step_cache) > 8:
            step_cache.clear()
        step_cache[key] = res.detach()
        return res

    def dit_wrapper(model_function, kwargs):
        cond_or_uncond = kwargs.get("cond_or_uncond", None)
        orig_fwd = target_module.forward

        def enhanced_fwd(*args, **kw):
            try:
                if model_type == "krea2":
                    return _enhance_krea2(orig_fwd, args, kw, cond_or_uncond)
                if model_type == "moss":
                    return _enhance_moss(orig_fwd, args, kw, cond_or_uncond)
                if model_type in ("qwen21", "qwen_image"):
                    return _enhance_qwen(orig_fwd, args, kw, cond_or_uncond)
                return orig_fwd(*args, **kw)
            except Exception:
                return orig_fwd(*args, **kw)

        try:
            target_module.forward = enhanced_fwd
            if previous_wrapper is not None:
                return previous_wrapper(model_function, kwargs)
            return model_function(kwargs["input"], kwargs["timestep"], **kwargs["c"])
        finally:
            target_module.forward = orig_fwd

    m.set_model_unet_function_wrapper(dit_wrapper)
    return m, model_type


# =========================================================================
# SERVER API ROUTES (FOR IN-NODE ✨ ENHANCE BUTTON)
# =========================================================================

_ROUTES_REGISTERED = False


def register_api_routes() -> None:
    global _ROUTES_REGISTERED
    if _ROUTES_REGISTERED:
        return
    server = getattr(PromptServer, "instance", None)
    if server is None or not hasattr(server, "routes"):
        return

    @server.routes.get("/cpe/models")
    async def cpe_get_models(request):
        return web.json_response({"models": list_enhancer_models()})

    @server.routes.post("/cpe/enhance")
    async def cpe_enhance(request):
        try:
            data = await request.json()
        except Exception:
            return web.json_response({"error": "Invalid JSON body"}, status=400)

        prompt = str(data.get("prompt", "") or "").strip()
        if not prompt:
            return web.json_response({"error": "Input prompt is empty"}, status=400)

        use_model_encoder = bool(data.get("use_model_encoder", False))
        enhancer_model = str(data.get("enhancer_model", DEFAULT_PHI4_OPTION) or DEFAULT_PHI4_OPTION)
        max_new_tokens = int(data.get("max_new_tokens", MAX_NEW_TOKENS_DEFAULT) or MAX_NEW_TOKENS_DEFAULT)
        temperature = float(data.get("temperature", 0.7))
        top_p = float(data.get("top_p", 0.9))
        node_id = data.get("node_id", None)

        loop = asyncio.get_running_loop()
        try:
            result, backend_used = await loop.run_in_executor(
                None,
                lambda: enhance_prompt(
                    prompt,
                    use_model_encoder=use_model_encoder,
                    enhancer_model=enhancer_model,
                    clip=None,
                    max_new_tokens=max_new_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    node_id=node_id,
                ),
            )
            return web.json_response({"enhanced_prompt": result, "backend": backend_used})
        except Exception as e:
            _send_ui_progress(node_id, "error", 0.0, str(e))
            return web.json_response({"error": str(e)}, status=500)

    _ROUTES_REGISTERED = True


# =========================================================================
# COMFYUI NODE DEFINITION
# =========================================================================

class CreativePromptEnhancer:
    """Interactive Creative Prompt Enhancer & DiT Generation Enhancer node for ComfyUI."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "input_prompt": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "",
                        "placeholder": "Write a short prompt (RU or EN)...",
                        "tooltip": "Your short prompt idea (Russian or English) to creatively expand.",
                    },
                ),
                "enhanced_prompt": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "",
                        "placeholder": "Enhanced prompt appears here (or leave empty to auto-enhance on Run)...",
                        "tooltip": "Expanded cinematic prompt. Click ✨ Enhance in the node or leave empty to auto-enhance during Run.",
                    },
                ),
                "enhancer_model": (
                    list_enhancer_models(),
                    {
                        "default": DEFAULT_PHI4_OPTION,
                        "tooltip": "Standalone LLM used when 'Use Model Text Encoder' is OFF (or as automatic fallback). Phi-4 downloads on-demand on first use.",
                    },
                ),
                "enable_prompt_enhancer": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "OFF (Bypass): Pass your prompt straight through without LLM enhancement. ON: Use/generate the enhanced prompt.",
                    },
                ),
                "use_model_encoder": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "ON: Enhance using the connected CLIP Text Encoder (Krea 2, Qwen 2.1, MOSS, etc., with auto-fallback to Phi-4). OFF: Use Phi-4 (14B, 4-bit) with smart VRAM swap.",
                    },
                ),
                "enable_generation_enhancement": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "Experimental hardware DiT latent enhancement for Krea 2, Qwen 2.1 / Qwen-Image, and MOSS-Image (requires connecting the 'model' input).",
                    },
                ),
                "instant_generation": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "When clicking ✨ Enhance in the node, automatically queues ComfyUI generation right after the prompt is enhanced.",
                    },
                ),
                "max_new_tokens": (
                    "INT",
                    {
                        "default": MAX_NEW_TOKENS_DEFAULT,
                        "min": 64,
                        "max": 4096,
                        "step": 32,
                        "tooltip": "Maximum number of new tokens generated during prompt enhancement.",
                    },
                ),
                "temperature": (
                    "FLOAT",
                    {
                        "default": 0.7,
                        "min": 0.0,
                        "max": 2.0,
                        "step": 0.05,
                        "tooltip": "Sampling creativity temperature (0.7 recommended).",
                    },
                ),
                "top_p": (
                    "FLOAT",
                    {
                        "default": 0.9,
                        "min": 0.1,
                        "max": 1.0,
                        "step": 0.05,
                        "tooltip": "Nucleus sampling top-p.",
                    },
                ),
            },
            "optional": {
                "prompt_in": (
                    "STRING",
                    {
                        "forceInput": True,
                        "tooltip": "Optional external prompt input from another node. When connected, overrides the internal Input Prompt box (and passes through untouched when Enable Prompt Enhancer is OFF).",
                    },
                ),
                "model": (
                    "MODEL",
                    {
                        "tooltip": "Optional diffusion model (Krea 2, Qwen 2.1, MOSS-Image) for DiT Generation Enhancement.",
                    },
                ),
                "clip": (
                    "CLIP",
                    {
                        "tooltip": "Optional CLIP / LLM Text Encoder for 'Use Model Text Encoder' mode and direct CONDITIONING output.",
                    },
                ),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
            },
        }

    RETURN_TYPES = ("STRING", "MODEL", "CONDITIONING")
    RETURN_NAMES = ("prompt", "model", "conditioning")
    OUTPUT_TOOLTIPS = (
        "Final prompt string (raw prompt when Enable Prompt Enhancer is OFF, or enhanced prompt when ON).",
        "Diffusion model passthrough (with DiT Generation Enhancement applied when enabled).",
        "Encoded positive conditioning (computed automatically when 'clip' is connected).",
    )
    FUNCTION = "execute"
    CATEGORY = "text/prompt"
    DESCRIPTION = "Transforms short RU/EN prompts into rich cinematic prompts using Phi-4 (14B, 4-bit) with VRAM swap or your connected Model Text Encoder, plus hardware DiT Generation Enhancement for Krea 2, Qwen 2.1, and MOSS-Image."

    def execute(
        self,
        input_prompt: str,
        enhanced_prompt: str,
        enhancer_model: str,
        enable_prompt_enhancer: bool,
        use_model_encoder: bool,
        enable_generation_enhancement: bool,
        instant_generation: bool,
        max_new_tokens: int = MAX_NEW_TOKENS_DEFAULT,
        temperature: float = 0.7,
        top_p: float = 0.9,
        prompt_in: str | None = None,
        model=None,
        clip=None,
        unique_id=None,
    ):
        if clip is not None and unique_id is not None:
            try:
                _LAST_NODE_CLIPS[str(unique_id)] = weakref.ref(clip)
            except TypeError:
                pass

        has_external = prompt_in is not None and bool(str(prompt_in).strip())
        source_prompt = str(prompt_in).strip() if has_external else (input_prompt or "").strip()
        existing_enhanced = (enhanced_prompt or "").strip()

        did_enhance = False
        if not enable_prompt_enhancer:
            # Pure bypass: pass raw prompt straight through without touching any LLM
            final_prompt = source_prompt
        elif has_external:
            # External prompt_in connected + Enhancer ON: always enhance the incoming external prompt
            final_prompt, _ = enhance_prompt(
                source_prompt,
                use_model_encoder=use_model_encoder,
                enhancer_model=enhancer_model,
                clip=clip,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                top_p=top_p,
                node_id=unique_id,
            )
            did_enhance = True
        elif existing_enhanced:
            # Enhancer ON and user already generated/edited enhanced_prompt via ✨ Enhance
            final_prompt = existing_enhanced
        elif source_prompt:
            # Enhancer ON and enhanced_prompt is empty: auto-enhance input_prompt on Run
            final_prompt, _ = enhance_prompt(
                source_prompt,
                use_model_encoder=use_model_encoder,
                enhancer_model=enhancer_model,
                clip=clip,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                top_p=top_p,
                node_id=unique_id,
            )
            did_enhance = True
        else:
            final_prompt = ""

        out_model = model
        if model is not None and enable_generation_enhancement:
            out_model, detected = _apply_dit_enhancer_patch(
                model,
                strength=DEFAULT_DIT_STRENGTH,
                object_focus=DEFAULT_DIT_FOCUS,
            )
            if detected:
                print(f"[Creative Prompt Enhancer] DiT Generation Enhancement active for {detected.upper()}")

        out_cond = None
        if clip is not None:
            tokens = clip.tokenize(final_prompt)
            out_cond = clip.encode_from_tokens_scheduled(tokens)

        ui_payload = {"enhanced_prompt": [final_prompt]} if did_enhance else {}
        return {
            "ui": ui_payload,
            "result": (final_prompt, out_model, out_cond),
        }
