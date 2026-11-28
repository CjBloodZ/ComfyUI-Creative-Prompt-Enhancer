# ✨ Creative Prompt Enhancer for ComfyUI

<p align="center">
  <a href="#english">English</a> • <a href="#русский">Русский</a>
</p>

![Creative Prompt Enhancer Preview](preview.jpg)

---

## English

A custom node for **ComfyUI** that transforms simple short prompts (in Russian or English) into creative, cinematic, deep, and visually rich prompts — complete with interactive ON/OFF pill switches, live token progress, model switching, and optional hardware DiT latent enhancement.

### ✨ Key Features

1. **One-Click Bypass (`Enable Prompt Enhancer`) + External `prompt_in` Socket** — Wire any prompt node into `prompt_in` (or type directly into `input_prompt`). When **OFF** (red), your raw prompt passes straight through with zero LLM overhead; when **ON** (green), it enhances your prompt automatically or uses the result from **✨ Enhance**.
2. **In-Node `✨ Enhance` Button & Live Progress** — Creatively expands your idea right inside the node before or during generation, describing hero subjects, framing/angles, micro-details, cinematic lighting, color palette, and composition with a real-time token progress bar.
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

1. **Тумблер обхода (`Enable Prompt Enhancer`) + вход `prompt_in`** — подключите любую текстовую ноду промпта во вход `prompt_in` (или пишите прямо в `input_prompt`). Когда **OFF** (красный) — промпт проходит напрямую мимо LLM без изменений; когда **ON** (зелёный) — промпт улучшается автоматически или берётся результат из **✨ Enhance**.
2. **Кнопка `✨ Enhance` прямо в ноде и живой прогресс** — креативно раскрывает вашу идею прямо внутри ноды (главный объект, ракурс, микродетали, кинематографичный свет, цвет и композиция) с отображением прогресса генерации токенов в реальном времени.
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
