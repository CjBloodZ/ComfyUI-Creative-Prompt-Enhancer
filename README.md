# ✨ Creative Prompt Enhancer for ComfyUI

<p align="center">
  <a href="#english">English</a> • <a href="#русский">Русский</a>
</p>

![Creative Prompt Enhancer Preview](preview.jpg)

---

## English

A custom node for **ComfyUI** that transforms simple short prompts (in Russian or English) into creative, cinematic, deep, and visually rich prompts — complete with interactive ON/OFF pill switches, live token progress, model switching, and optional hardware DiT latent enhancement.

### ✨ Key Features

1. **`Enable Prompt Enhancer` (ON/OFF Toggle) & Manual `✨ Enhance` Only**:
   - Pressing **Run** never triggers LLM prompt generation automatically — new enhanced prompts are generated **only** when you click **`✨ Enhance`** inside the node.
   - **`Enable Prompt Enhancer = ON`** *(green)* — generates directly from the **`enhanced_prompt`** box (without re-running the LLM).
   - **`Enable Prompt Enhancer = OFF`** *(red)* — instant bypass: passes your raw prompt straight through from **`prompt_in`** (if connected) or the top **`input_prompt`** box, without clearing your enhanced prompt.
2. **Collapsible Drawer (`Enhancer Controls`) & Custom Accent Color Bar**:
   - All 4 Forge-style Red/Green ON/OFF pill switches, `✨ Enhance` / `📋 Copy` / `🧹 Clear` buttons, and the live token progress bar tuck cleanly behind a collapsible accordion drawer (leaving a compact `ON`/`OFF` badge and mini `✨ Enhance` button when collapsed).
   - Built-in **Accent Color Palette Bar** right on the node header with **8 preset themes** (`Amber`, `Neon Cyan`, `Emerald`, `Violet`, `Rose`, `Gold`, `Cobalt`, `Silver`) plus a **custom color picker** for any hex color, saved in `localStorage` and synced across all `CreativePromptEnhancer` nodes.
3. **Dual Text Enhancement Modes + Model Selector**:
   - **Phi-4 (14B, 4-bit) (Default)** — Compact 14B reasoning model with smart ComfyUI VRAM swap: temporarily offloads loaded ComfyUI text encoders from VRAM during text generation, unloads Phi-4 completely when done, and restores your encoders. You can also place any other local HuggingFace causal LM folder in `ComfyUI/models/text_encoders/` or `ComfyUI/models/LLM/` and select it via `enhancer_model`.
     > 💡 **On-Demand Auto-Download**:
     > Nothing is downloaded when ComfyUI starts. Phi-4 downloads automatically only on the first **Enhance** click into `ComfyUI/models/text_encoders/Phi-4-bnb-4bit` (if you already have it in `text_encoders/text_encoder/Phi-4-bnb-4bit` or `models/LLM/Phi-4-bnb-4bit`, it is detected automatically with zero re-download).
   - **Use Model Text Encoder** *(ON/OFF pill toggle)* — Enhances prompts directly using your connected `CLIP` text encoder (**Krea 2**, **Qwen 2.1**, **MOSS-Image**, **Gemma 2**, **Ministral**, etc.) via ComfyUI's native LLM generation.
     > ⚠️ **Auto-Fallback**: If no `CLIP` is connected or the active encoder does not support text generation (e.g., CLIP-L, T5, UMT5, or embedding-only encoders), the node automatically falls back to **Phi-4**.
3. **Enable Generation Enhancement** *(ON/OFF pill toggle)*:
   - Built-in hardware DiT latent enhancement for **Krea 2** (`txtfusion`), **Qwen 2.1 / Qwen-Image** (`txt_in`), and **MOSS-Image** (`text_embedder`) with Soft-Knee Adaptive RMS Delta Clamping.
   - Connect your diffusion `MODEL` through the node's optional `model` input/output to boost micro-contrast, sharpness, and prompt adherence on complex scenes.
4. **Instant Generation** *(ON/OFF pill toggle)*:
   - Automatically triggers ComfyUI generation (`Queue Prompt`) immediately after **✨ Enhance** finishes populating `enhanced_prompt`.
5. **Flexible Node Outputs**:
   - `prompt` (`STRING`) — final prompt string (raw when bypassed, enhanced when active); wire into `CLIPTextEncode` or any text input.
   - `model` (`MODEL`) — passthrough with DiT Generation Enhancement applied when enabled.
   - `conditioning` (`CONDITIONING`) — automatically encoded when `clip` is connected!

### 🚀 Installation

#### Option 1: ComfyUI Manager
1. Open **Manager → Install via Git URL** in ComfyUI.
2. Paste `https://github.com/CjBloodZ/ComfyUI-Creative-Prompt-Enhancer` and click **OK**.
3. Restart ComfyUI.

#### Option 2: Manual (`git clone`)
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/CjBloodZ/ComfyUI-Creative-Prompt-Enhancer.git
cd ComfyUI-Creative-Prompt-Enhancer
pip install -r requirements.txt
```
Restart ComfyUI and add the **✨ Creative Prompt Enhancer** node (category: `text/prompt`).

---

## Русский

Кастомная нода для **ComfyUI**, преобразующая простые короткие запросы (на русском или английском) в креативные, кинематографичные, глубокие и визуально богатые промпты — с фирменными тумблерами ON/OFF, живой полосой прогресса токенов, переключением моделей и аппаратным DiT-улучшением генерации.

### ✨ Основные функции

1. **Кнопка-тумблер `Enable Prompt Enhancer` (ON/OFF) и запуск LLM только по `✨ Enhance`**:
   - Нажатие **Run** никогда не запускает LLM автоматически — новый улучшенный промпт генерируется **только** по нажатию кнопки **`✨ Enhance`** внутри ноды.
   - **`Enable Prompt Enhancer = ON`** *(зелёный)* — генерация изображения идёт сразу по тексту из окна **`enhanced_prompt`** (без перезапуска LLM).
   - **`Enable Prompt Enhancer = OFF`** *(красный)* — мгновенный обход (bypass): промпт идёт напрямую из входа **`prompt_in`** (если подключён) или из верхнего окна **`input_prompt`**, не стирая уже сгенерированный улучшенный промпт.
2. **Сворачиваемая шторка (`Enhancer Controls`) и цветовой бар кастомизации подсветки**:
   - Все 4 фирменных красно-зелёных тумблера ON/OFF, кнопки `✨ Enhance` / `📋 Copy` / `🧹 Clear` и полоса прогресса токенов спрятаны за сворачиваемой шторкой (в закрытом виде остаётся компактный бейдж `ON`/`OFF` и мини-кнопка `✨ Enhance`).
   - Встроенный **цветовой бар (палитра подсветки)** прямо в заголовке ноды: **8 готовых тем** (`Amber`, `Neon Cyan`, `Emerald`, `Violet`, `Rose`, `Gold`, `Cobalt`, `Silver`) + **произвольный выбор любого цвета** (color picker), сохраняется в `localStorage` и синхронизируется между всеми нодами `CreativePromptEnhancer`.
3. **Два режима улучшения текста + выбор модели**:
   - **Phi-4 (14B, 4-bit) (по умолчанию)** — мощная компактная модель на 14B параметров с умным VRAM-свопом: на время генерации текста активные текстовые энкодеры ComfyUI временно выгружаются из видеопамяти, а после завершения возвращаются обратно. Также можно положить любую другую локальную HuggingFace LLM-модель в `ComfyUI/models/text_encoders/` или `ComfyUI/models/LLM/` и выбрать её в поле `enhancer_model`.
     > 💡 **Загрузка по требованию (On-Demand)**:
     > При запуске ComfyUI ничего заранее не скачивается. Phi-4 скачивается автоматически только при первом нажатии **✨ Enhance** в папку `ComfyUI/models/text_encoders/Phi-4-bnb-4bit` (если модель уже есть в `text_encoders/text_encoder/Phi-4-bnb-4bit` или `models/LLM/Phi-4-bnb-4bit`, она подхватится сразу без повторного скачивания).
   - **Use Model Text Encoder** *(тумблер ON/OFF)* — улучшение промпта силами подключённого к ноде `CLIP`-энкодера (**Krea 2**, **Qwen 2.1**, **MOSS-Image**, **Gemma 2**, **Ministral** и др.) через нативную генерацию ComfyUI.
     > ⚠️ **Авто-переключение (fallback)**: если `CLIP` не подключён или не поддерживает генерацию текста (например, CLIP-L, T5, UMT5 или Embedding-Only энкодеры), нода автоматически переключится на **Phi-4**.
3. **Enable Generation Enhancement** *(тумблер ON/OFF)*:
   - Встроенное аппаратное улучшение скрытых латентов DiT для **Krea 2** (`txtfusion`), **Qwen 2.1 / Qwen-Image** (`txt_in`) и **MOSS-Image** (`text_embedder`) с мягким RMS-ограничением.
   - Пропустите `MODEL` через вход/выход `model` ноды, чтобы повысить микроконтраст, детализацию и точность следования сложным промптам.
4. **Instant Generation** *(тумблер ON/OFF)*:
   - Автоматический запуск генерации (`Queue Prompt`) в ComfyUI сразу после того, как **✨ Enhance** закончит писать улучшенный промпт.
5. **Удобные выходы ноды**:
   - `prompt` (`STRING`) — итоговый промпт (исходный при выключенном тумблере или улучшенный при включённом) для подключения в `CLIPTextEncode` или любую текстовую ноду.
   - `model` (`MODEL`) — проброс модели с применённым DiT Generation Enhancement (если тумблер включён).
   - `conditioning` (`CONDITIONING`) — автоматическое кодирование промпта, если подключён `clip`.

### 🚀 Установка

#### Способ 1: Через ComfyUI Manager
1. Откройте **Manager → Install via Git URL** в ComfyUI.
2. Вставьте ссылку `https://github.com/CjBloodZ/ComfyUI-Creative-Prompt-Enhancer` и нажмите **OK**.
3. Перезапустите ComfyUI.

#### Способ 2: Вручную (`git clone`)
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/CjBloodZ/ComfyUI-Creative-Prompt-Enhancer.git
cd ComfyUI-Creative-Prompt-Enhancer
pip install -r requirements.txt
```
Перезапустите ComfyUI и добавьте ноду **✨ Creative Prompt Enhancer** (категория `text/prompt`).

---
**Author:** CjBloodZ
