<div align="center">

<img src="docs/banner.png" alt="short-video — skill de Claude que convierte un tema en un vídeo vertical para TikTok, Reels y Shorts" width="100%">

# 🎬 short-video — generador de vídeos cortos con IA para Claude

**Entra un tema → sale un vídeo vertical terminado.** TikTok · Instagram Reels · YouTube Shorts  
Guion con gancho · voz en off natural en 25+ idiomas · personajes animados · subtítulos karaoke · MP4 + descripción + hashtags

[![CI](https://github.com/AstroSoftwareMoon/short-video-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/AstroSoftwareMoon/short-video-skill/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-green.svg)](LICENSE)
[![Claude Skill](https://img.shields.io/badge/Claude-Agent%20Skill-D97757?logo=anthropic&logoColor=white)](skills/short-video/SKILL.md)
![1080x1920](https://img.shields.io/badge/salida-1080×1920%20·%2030fps-blueviolet)
![Idiomas](https://img.shields.io/badge/idiomas-ES%20·%20EN%20·%2025%2B-orange)
![Nunca publica](https://img.shields.io/badge/publica-nunca-red)

[English](README.md) · **Español**

</div>

---

## ✨ Qué hace

Pídele a Claude *«hazme un TikTok explicando por qué llueve»* y obtienes un **MP4 listo para subir** y todo lo necesario para que lo publiques tú:

<div align="center">
<table>
<tr>
<td align="center"><img src="docs/demo-es-por-que-llueve.gif" width="240" alt="Vídeo explicativo en español: por qué llueve, con personaje animado"><br><b>🇪🇸 ¿Por qué llueve?</b><br><sub>cartoon · bold-pop · es-ES</sub></td>
<td align="center"><img src="docs/demo-en-why-does-it-rain.gif" width="240" alt="Versión en inglés: evaporación"><br><b>🇺🇸 Why does it rain?</b><br><sub>cartoon · boxed · en-US</sub></td>
<td align="center"><img src="docs/demo-es-mx-neon.gif" width="240" alt="Consejo de productividad con subtítulos neón"><br><b>🇲🇽 La regla de 2 minutos</b><br><sub>degradado + emoji · neon · es-MX</sub></td>
</tr>
</table>
<sub>Vistas previas en GIF (sin sonido). Renderizadas sin conexión con la voz de borrador <code>espeak</code> (robótica); con el motor por defecto <code>edge</code> o con ElevenLabs/OpenAI la voz es natural.</sub>
</div>

| | Función |
|---|---|
| 🪝 | **Gancho en los 2 primeros segundos**: primera frase de ≤ 6 palabras, la voz empieza en el fotograma 1 y hay título en pantalla. Se valida automáticamente. |
| 🗣️ | **Guion para ser escuchado**: 130-150 palabras por minuto, frases cortas, una idea por frase. El render *mide* el ritmo real y lo corrige. |
| 🌍 | **25+ idiomas, adaptados**: es-ES, es-MX, es-AR, en-US, en-GB, pt-BR, fr, de, it, ca, ja, zh, ko, ar, hi… Expresiones y llamadas a la acción reescritas como las diría un nativo, nunca traducidas palabra por palabra. |
| 🎙️ | **7 motores de voz**: voces neuronales de Edge (gratis), ElevenLabs, OpenAI (con instrucciones de tono), Piper (local), `say` de macOS, espeak-ng (sin conexión) o **tu propia grabación**, alineada automáticamente. |
| 🧒 | **Personajes animados**: motor 2D incluido con una personita que **mueve la boca al ritmo de la voz**, señala, saluda y celebra, más sol, nubes, lluvia, mar, vapor, flechas y etiquetas. 100 % offline, sin recursos externos. |
| 🖼️ | **Visuales con IA**: escenas `ai-image` con «biblia de personajes» para un estilo coherente de película animada 3D / plastilina / anime (OpenAI o Gemini), además de fotos y b-roll con movimiento Ken Burns. |
| 💬 | **Subtítulos grandes tipo karaoke**: palabra activa resaltada en sincronía, **máximo 5-6 palabras por línea** (límite duro), máximo 2 líneas, cortes medidos en píxeles y siempre dentro de la **zona segura**. 4 estilos. |
| 🎚️ | **Audio limpio**: recorte de silencios, música que se agacha bajo la voz, «whoosh» libres de derechos en los cortes y normalización a **-14 LUFS** en dos pasadas. |
| ✅ | **Control de calidad**: resolución, fps, códecs, sonoridad, tiempo del gancho, palabras por línea y hoja de contactos para revisar. |
| 📦 | **Entrega completa**: MP4 + guion con tiempos + descripción propuesta + **3-5 hashtags** + SRT/VTT + portada. |
| ⛔ | **Nunca sube ni publica nada.** Te entrega el archivo y punto. |

## 🧭 Cómo funciona

```mermaid
flowchart LR
    A["💡 Tema<br/>+ idioma"] --> B["✍️ Guion<br/>gancho ≤ 2 s<br/>130-150 ppm"]
    B --> C["🌍 Adaptación<br/>por idioma"]
    C --> D["🧾 video.json"]
    D --> E{"validate_script.py"}
    E -->|corregir| B
    E -->|ok| F["🎙️ Voz por escena<br/>tiempos por palabra"]
    F --> G["🧒 Visuales<br/>cartoon · IA · b-roll"]
    F --> H["💬 Subtítulos karaoke<br/>zona segura"]
    G --> I["🎬 Render ffmpeg<br/>1080×1920 · -14 LUFS"]
    H --> I
    I --> J["✅ QA + hoja de contactos"]
    J --> K["📦 MP4 + guion +<br/>descripción + hashtags"]
    K -.->|nunca| L["🚫 publicar"]
```

<div align="center">
<img src="docs/storyboard-es.jpg" alt="Storyboard del ejemplo en español: gancho, sol, evaporación, nube, lluvia" width="100%">
</div>

## 🚀 Instalación

### Opción 1 — Plugin de Claude Code (recomendada)

```text
/plugin marketplace add AstroSoftwareMoon/short-video-skill
/plugin install short-video@short-video-skill
```

### Opción 2 — Copiar la carpeta de la skill

```bash
git clone https://github.com/AstroSoftwareMoon/short-video-skill.git
# para ti (todos los proyectos)
mkdir -p ~/.claude/skills && cp -r short-video-skill/skills/short-video ~/.claude/skills/
# o solo para un proyecto
mkdir -p .claude/skills && cp -r short-video-skill/skills/short-video .claude/skills/
```

### Opción 3 — Claude.ai / Claude Desktop

Comprime la carpeta `skills/short-video` en un .zip y súbela en **Configuración → Capacidades → Skills** (necesita ejecución de código; para renderizar hace falta `ffmpeg` en ese entorno — Claude Code en tu ordenador es la opción más cómoda).

### Dependencias

```bash
# ffmpeg con libass (subtítulos) y libx264
sudo apt install ffmpeg            # macOS: brew install ffmpeg · Windows: winget install ffmpeg
pip install pillow edge-tts        # edge-tts = voces naturales gratis
# opcional
pip install faster-whisper         # alineación exacta por palabra con cualquier voz
sudo apt install espeak-ng         # voz de borrador sin conexión
export ELEVENLABS_API_KEY=...      # voces premium
export OPENAI_API_KEY=...          # voces de OpenAI + imágenes IA
export GEMINI_API_KEY=...          # imágenes IA con Gemini

python3 ~/.claude/skills/short-video/scripts/check_env.py
```

## 💬 Uso

Solo pídeselo a Claude. La skill se activa con *vídeo corto, reel, TikTok, Short, vídeo vertical, vídeo explicativo…*

### 🇪🇸 En español

> Hazme un vídeo corto para TikTok explicando por qué llueve, con un personajito animado, unos 35 segundos, voz de España.

> Crea un reel de 30 segundos con 3 trucos para dormir mejor, estilo neón, voz mexicana, y dame también la versión en inglés.

> Usa mi grabación `voz.m4a` y hazme un Short con subtítulos grandes y música de fondo `musica.mp3`.

### 🇺🇸 In English

> Make a 40-second YouTube Short explaining how vaccines train your immune system, with a cute animated character. Also give me a Brazilian Portuguese version.

> Turn this blog post into three TikToks of ~30 s each, boxed subtitle style, US male voice.

### Lo que entrega Claude

```text
✅ Vídeo listo: out/por-que-llueve/por-que-llueve.mp4  (1080x1920 · 40 s · es-ES)

📝 Guion
¿Sabes por qué llueve? Te lo explico en 30 segundos.
Todo empieza con el sol. Calienta el agua del mar, de los ríos y hasta de los charcos.
…

📣 Descripción propuesta
¿Sabías que la lluvia de hoy pudo ser un charco hace una semana? 🌧️ Así funciona el ciclo
del agua en 30 segundos. ¿Qué otro fenómeno quieres que explique?

#️⃣ Hashtags
#ciencia #cicloDelAgua #lluvia #aprendeConTikTok

📁 En la carpeta también: script.md, caption.txt, subtitles.srt/.vtt, cover.jpg
⚠️ No se ha subido a ningún sitio: súbelo tú cuando te guste.
```

Mira las salidas reales en [`examples/`](examples/): [script.md](examples/es-por-que-llueve/output/script.md) · [caption.txt](examples/es-por-que-llueve/output/caption.txt) · [subtitles.srt](examples/es-por-que-llueve/output/subtitles.srt) · [report.json](examples/es-por-que-llueve/output/report.json).

## 🌍 Adaptación, no traducción

<div align="center">
<img src="docs/es-vs-en.jpg" alt="Versiones en español e inglés del mismo vídeo" width="620">
</div>

| | 🇪🇸 es-ES | 🇺🇸 en-US |
|---|---|---|
| Gancho | ¿Sabes por qué llueve? Te lo explico en 30 segundos. | Ever wondered why it rains? Here's the 30-second version. |
| Imagen | …y hasta de los charcos. | …even puddles. |
| Llamada a la acción | Sígueme para más ciencia en 30 segundos. | Follow for more science in 30 seconds. |
| Etiquetas | CALOR · EVAPORACIÓN · CONDENSACIÓN | HEAT · EVAPORATION · CONDENSATION |
| Voz | es-ES-AlvaroNeural | en-US-AndrewNeural |

## 💬 Subtítulos y zonas seguras

<div align="center">
<img src="docs/styles.jpg" alt="Cuatro estilos de subtítulos: bold-pop, boxed, neon, clean" width="100%">
<br><br>
<img src="docs/safe-zones.jpg" alt="Zona segura universal para TikTok, Reels y Shorts" width="560">
</div>

El preset `universal` mantiene el texto lejos de la interfaz de **las tres** apps a la vez (arriba 220 px, abajo 480 px, derecha 160 px). También hay presets `tiktok`, `reels` y `shorts`.

## 🧒 Personajes animados (incluidos, sin conexión)

Las escenas se describen en JSON; la personita **habla justo cuando suena la voz**:

```json
"background": {"type": "cartoon", "actors": [
  {"kind": "sea", "y": 1540},
  {"kind": "sun", "x": 760, "y": 560, "r": 110},
  {"kind": "vapor", "area": [560, 960], "y0": 1590, "y1": 680},
  {"kind": "arrow", "from": [990, 1470], "to": [930, 760]},
  {"kind": "label", "text": "EVAPORACIÓN", "x": 610, "y": 760},
  {"kind": "buddy", "pose": "explain", "talk": true, "hair_style": "curly", "shirt": "#F97316"}
]}
```

Actores: `buddy` (poses idle/explain/point/wave/cheer, 5 peinados, cualquier color), personaje `drop` (gotita), `sun`, `cloud`, `rain`, `vapor`, `sea`, `hill`, `tree`, `arrow`, `label`, `emoji`, con entradas pop/fade/slide/fall, balanceo, trayectorias por fotogramas clave y un zoom de cámara suave. ¿Prefieres estilo película 3D? Usa escenas `ai-image` con una biblia de personajes. → [visuals.md](skills/short-video/references/visuals.md)

## 🧾 Línea de comandos (lo que Claude ejecuta por ti)

```bash
S=skills/short-video/scripts
python3 $S/validate_script.py examples/es-por-que-llueve/video.json        # revisa gancho, ritmo, hashtags…
python3 $S/make_video.py examples/es-por-que-llueve/video.json --preview    # borrador rápido 540×960
python3 $S/make_video.py examples/*/video.json --out out                   # lote, calidad final
python3 $S/make_video.py video.json --engine espeak                        # borrador 100 % sin conexión
python3 $S/qa_check.py out/por-que-llueve/por-que-llueve.mp4 --platform tiktok
```

## ⛔ Regla: nunca publicar

Esta skill **nunca** sube, publica, programa ni comparte nada en TikTok, Instagram, YouTube ni ningún otro servicio, nunca pide credenciales de redes sociales y nunca automatiza un navegador en ellas. Termina en el archivo de tu disco. El validador rechaza especificaciones con claves como `upload`, `publish` o `access_token`.

## ❓ Preguntas frecuentes

**¿Es gratis?** Sí (MIT). Con `edge-tts` y el motor de dibujos puedes crear vídeos sin coste. Las voces/imágenes premium usan tus propias claves.  
**¿Necesita GPU?** No. Todo es ffmpeg + Pillow en CPU (~4 min para un vídeo animado de 40 s con 4 núcleos; los vídeos con degradados o imágenes son mucho más rápidos).  
**¿Puedo usar mi voz?** Sí: `"voice": {"engine": "file", "path": "voz.m4a"}`; el guion se alinea con tu grabación.  
**¿Música?** Usa una pista con licencia: `"music": {"path": "cancion.mp3", "volume": 0.15}`; baja sola cuando habla la voz.

## 📄 Licencia

[MIT](LICENSE). Las fuentes incluidas (Poppins, Anton) están bajo la [SIL Open Font License](skills/short-video/assets/fonts/).

<sub>Palabras clave: generador de vídeos TikTok · crear Reels · automatizar YouTube Shorts · vídeos sin cara · generador de vídeo con IA · texto a vídeo · texto a voz · subtítulos karaoke · subtítulos quemados · vídeo explicativo · personajes animados · skill de Claude Code · agent skills · ffmpeg · Python</sub>
