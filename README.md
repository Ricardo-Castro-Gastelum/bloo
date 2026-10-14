# BLOO 🎙️ — asistente de voz de escritorio

**BLOO** es un asistente de voz para Linux (Omarchy + Hyprland) que controla tu
escritorio hablando en español. Mantenés una tecla, decís lo que querés y BLOO
aparece como un avatar minimalista, entiende la orden y la ejecuta: abre
aplicaciones, reproduce música, cierra ventanas, ajusta el volumen, etc.

> Trabajo final de *Sistemas Inteligentes*.

```
        ┌──────────────────────────────────────────────────────────┐
        │  SUPER + SHIFT + V  (mantener para hablar)               │
        └───────────────────────────┬──────────────────────────────┘
                                     │
        press ──► pw-record ──► [ audio.wav ] ◄── release
                                     │
                          ┌──────────▼───────────┐
                          │  whisper.cpp  (STT)  │  español → texto
                          └──────────┬───────────┘
                                     │  «bloo abre el navegador»
                          ┌──────────▼───────────┐
                          │   NLU híbrida        │  1) reglas (regex)
                          │  reglas + LLM local  │  2) respaldo Ollama
                          └──────────┬───────────┘
                                     │  intent = open_browser
                          ┌──────────▼───────────┐
                          │      acciones        │  hyprctl · omarchy
                          │  (hyprctl / omarchy) │  spotify (socket)
                          └──────────┬───────────┘
                                     │
                     overlay Quickshell (avatar) + notificación
```

---

## ✨ Características

- **Hold-to-talk**: mantené `SUPER + SHIFT + V`, hablá y soltá. Simple y sin
  falsos positivos.
- **Avatar con estados**: un círculo con dos ojos ovalados que reacciona
  (*escuchando*, *pensando*, *hablando*, *error*), dibujado con Quickshell.
- **NLU híbrida**: una capa de reglas rápida y explicable, con un modelo de
  lenguaje local (Ollama) como respaldo para frases libres.
- **Sin dependencias de Python**: usa sólo la librería estándar y binarios del
  sistema (`whisper.cpp`, `pw-record`, `hyprctl`, `omarchy`, `qs`).
- **Spotify integrado** mediante el plugin *Omarchy Spotify* (socket de control).

---

## 📦 Instalación

Requisitos (ya presentes en Omarchy): `whisper.cpp`, `pipewire` (`pw-record`),
`quickshell` (`qs`), `hyprland` (`hyprctl`) y `omarchy`.

```bash
cd ~/Projects/bloo
./install.sh
hyprctl reload      # o SUPER + SHIFT + R
```

El instalador:

1. enlaza el modelo de voz (`ggml-base.bin`) en `~/.local/share/bloo/models/`;
2. crea el enlace `~/.config/omarchy/bloo → <repo>`;
3. crea el comando `bloo` en `~/.local/bin/bloo` (debe estar en tu `PATH`);
4. habilita el plugin de Spotify;
5. añade el atajo `SUPER + SHIFT + V` a `~/.config/hypr/bindings.lua`.

> Si al escribir `bloo` te dice *«command not found»*, agregá `~/.local/bin` a
> tu `PATH` (por ejemplo en `~/.zshrc`: `export PATH="$HOME/.local/bin:$PATH"`),
> o usá la ruta completa `~/.config/omarchy/bloo/bin/bloo`.

Si no tenés el modelo:

```bash
curl -L -o ~/.local/share/bloo/models/ggml-base.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin
```

---

## 🗣️ Uso

| Acción | Cómo |
| --- | --- |
| Hablarle | Mantené `SUPER + SHIFT + V` y hablá, soltá para ejecutar |
| Probar sin micrófono | `bloo ask "abre el navegador"` |
| Ver sólo la intención | `bloo ask "cierra todo" --dry` |
| Demostración visual | `bloo demo` |
| **Ocultar el avatar** | `bloo hide` — queda oculto hasta que lo muestres |
| **Mostrar el avatar** | `bloo show` |
| **Apagar el avatar** | `bloo quit` |
| Estado | `bloo status` |

### Controlar el avatar por voz

El avatar se puede esconder y volver a mostrar hablando, sin tocar la terminal:

| Decís… | BLOO hace |
| --- | --- |
| «BLOO ocúltate» / «escóndete» / «desaparece» | oculta el avatar (queda oculto) |
| «oculta el avatar» / «apaga el avatar» | igual que arriba |
| «modo discreto» / «modo invisible» | igual que arriba |
| «BLOO aparece» / «muéstrate» / «vuelve» | vuelve a mostrar el avatar |
| «abre el avatar» / «activa el asistente» | igual que arriba |

Mientras el avatar esté oculto, BLOO **sigue escuchando y ejecutando** tus
comandos; simplemente no muestra la burbuja. Con `bloo show` o diciendo
«BLOO, aparece» vuelve a aparecer.

### Comandos que entiende (ejemplos)

| Decís… | BLOO hace |
| --- | --- |
| «BLOO abre el navegador» | abre Chromium |
| «abre una terminal» | abre Alacritty |
| «abre youtube» | abre YouTube en el navegador |
| «busca gatos en youtube» | busca en YouTube |
| «reproduce música en spotify» | activa Spotify y da play |
| «pon la canción despacito» | abre Spotify y busca «despacito» |
| «pausa la música» / «siguiente canción» | controla la reproducción |
| «cierra la ventana» | cierra la ventana activa |
| «cierra todo» | cierra todas las ventanas |
| «ve al escritorio 3» | cambia de escritorio |
| «mueve la ventana al escritorio 2» | mueve la ventana |
| «sube/baja el volumen», «pon mute» | ajusta el audio |
| «sube/baja el brillo» | ajusta el brillo |
| «bloquea la pantalla» | bloquea la sesión |
| «toma una captura» | captura de pantalla |
| cualquier otra frase | la interpreta el LLM local |

Para una frase que no matchea ninguna regla, BLOO consulta el LLM local
(Ollama, por defecto `qwen2.5:3b`) y traduce el pedido a una acción.

---

## 🧠 Cómo funciona (arquitectura)

```
bin/bloo                 ejecutable (press / release / ask / demo / hide / show / status)
bloo/
  config.py              rutas, binarios y constantes (todo configurable)
  util.py                logging, ejecución de procesos, notificaciones
  audio.py               grabación con pw-record (hold-to-talk, por sesión)
  stt.py                 transcripción con whisper.cpp (+ filtro de alucinaciones)
  nlu.py                 normalización + capa de reglas + respaldo LLM
  actions.py             ejecución de acciones (hyprctl / omarchy / spotify)
  spotify.py             cliente del socket del plugin de Spotify
  overlay.py             estado del avatar (escribe ~/.cache/bloo/overlay.json)
  pipeline.py            orquesta: audio → texto → intención → acción
  cli.py                 interfaz de línea de comandos
shell/
  shell.qml              overlay layer-shell en Quickshell (transparente, click-through)
  Bloo.qml               el avatar: círculo + dos ojos ovalados con animaciones
data/
  intents.json           intenciones y patrones (la "base de conocimiento")
tests/
  dataset.jsonl          frases etiquetadas para evaluación
  evaluate.py            mide la exactitud de la capa de intenciones
```

**Comunicación Python ↔ Quickshell.** Quickshell vigila
`~/.cache/bloo/overlay.json`; para mostrar el avatar en un estado, Python
escribe ese archivo. El overlay es una superficie de capa a pantalla completa,
transparente y *click-through* (no roba foco ni clics).

---

## 🎓 Parte académica (Sistemas Inteligentes)

El componente "inteligente" es una **arquitectura de comprensión en dos capas**:

1. **Capa simbólica (reglas).** Patrones regex definidos en `data/intents.json`.
   Rápida, determinista y **explicable** (se sabe *por qué* clasificó así).
2. **Capa sub-simbólica (LLM local).** Si ninguna regla coincide, un modelo de
   lenguaje local traduce la frase libre a una acción estructurada
   (`{action, command, description}`).

Esta combinación (*hibridación neuro-simbólica*) es un patrón común en
sistemas inteligentes: lo predecible se resuelve con reglas y lo abierto con el
modelo, optimizando latencia y confiabilidad.

### Evaluación

`tests/evaluate.py` mide la exactitud de la capa de intenciones contra un
conjunto de **90 frases etiquetadas a mano** (`tests/dataset.jsonl`), cubriendo
todas las intenciones, variantes con acentos, mayúsculas y la palabra de
activación («BLOO»).

```bash
python tests/evaluate.py            # sólo reglas (rápido)
python tests/evaluate.py --with-llm # incluye el respaldo del LLM
```

Resultado de referencia (capa de reglas):

| Métrica | Valor |
| --- | --- |
| Frases evaluadas | 90 |
| Exactitud | **100 %** (90/90) |

El script informa exactitud global, por intención y la lista de errores, lo que
permite iterar los patrones de forma dirigida.

---

## ⚠️ Limitaciones y trabajo futuro

- **Spotify requiere cuenta Premium.** El backend del plugin usa *librespot*,
  que no soporta cuentas gratuitas ("librespot does not support free accounts").
  Con una cuenta free, BLOO **abre Spotify Web** (fallback) en lugar de
  reproducir localmente. Con Premium, el control es nativo vía el socket del
  plugin. Recordá habilitar el plugin: `omarchy plugin enable quickshell.spotify`.
- La **búsqueda por nombre** en Spotify es *best-effort*: el plugin no expone una
  API de búsqueda remota, así que BLOO abre el reproductor y escribe la consulta.
  El control de reproducción (play/pause/siguiente/anterior) sí es nativo.
- La transcripción usa el modelo `base`; un modelo `small` mejora la precisión a
  costa de velocidad (configurable con `BLOO_MODEL`).
- No hay síntesis de voz (BLOO no habla todavía); el avatar y las notificaciones
  muestran las respuestas.
- El comando libre del LLM se ejecuta con moderación (lista negra de comandos
  destructivos).

## 📄 Licencia

MIT.
