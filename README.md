# 🎙️ Halo Voice Assistant - Instalación y Uso

## Requisitos del Sistema

- **OS:** Windows 10/11
- **CPU:** Intel Core i5 (11va generación)
- **GPU:** NVIDIA RTX 2050 (4GB VRAM)
- **RAM:** Mínimo 8GB recomendado
- **Micrófono:** Conectado y configurado

## Pre-requisitos

### 1. Ollama (ya instalado según indicas)

Verifica que Ollama esté ejecutándose:
```bash
ollama serve
```

En otra terminal, descarga el modelo:
```bash
ollama pull llama3.2:3b
```

### 2. CUDA Toolkit
Asegúrate de tener CUDA 12.x instalado para la RTX 2050.

## Instalación

### 1. Crear entorno virtual (recomendado)

```bash
python -m venv venv
venv\Scripts\activate
```

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 3. Descargar modelos

#### Whisper (STT)
El modelo se descarga automáticamente con faster-whisper.

#### Piper TTS
```bash
# Descargar modelo de voz en_US-lessac-medium
# Guardar en: assets/piper/en_US-lessac-medium.onnx
```

#### RVC Voice Model
```bash
# Descargar modelo .pth de voz (Cortana/Halo)
# Guardar en: assets/rvc/cortana.pth
```

#### OpenWakeWord
```bash
# Los modelos se descargan automáticamente
```

## Estructura del Proyecto

```
assistant1/
├── main.py                    # Script principal
├── config.json                # Configuración
├── requirements.txt           # Dependencias
├── voice_assistant/
│   ├── __init__.py
│   ├── database.py           # SQLite + Scheduler
│   ├── tools.py              # Ollama Tool Calling
│   └── audio.py              # STT/TTS/RVC
├── assets/
│   ├── wakeword/             # Modelos openwakeword
│   ├── piper/                # Modelos Piper TTS
│   └── rvc/                  # Modelos RVC (.pth)
└── reminders.db              # Base de datos SQLite
```

## Ejecución

```bash
python main.py
```

## Uso

1. El asistente espera el wake word: **"Cortana"** o **"Arma"**
2. Cuando detecte la palabra de activación, escuchará tu comando
3. Habla naturalmente: "Recuérdame comprar leche en 30 minutos"
4. El asistente procesará tu solicitud y responderá por voz

## Comandos de Ejemplo

- "Recuérdame [tarea] en [tiempo]"
- "¿Qué recordatorios tengo?"
- "Marca la tarea 1 como completada"
- "¿Qué hora es?"

## Optimización GPU

El código incluye:
- Limitación de memoria GPU (80% por defecto)
- Use de float16 para Whisper
- Verificación de VRAM antes de cargar modelos

Si experimentas problemas, ajusta en `config.json`:
```json
{
  "gpu_memory_limit": 0.6,
  "whisper": {
    "size": "tiny"  // Usa "tiny" para menor consumo
  }
}
```

## Solución de Problemas

### "CUDA not available"
Verifica que CUDA esté instalado: `nvidia-smi`

### Ollama no responde
Ejecuta: `ollama list` para verificar modelos

### Wake word no detecta
Ajusta el threshold en `config.json`:
```json
"audio": {
  "wakeword_threshold": 0.3
}
```