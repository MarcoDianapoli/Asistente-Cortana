<div align="center">

# 🎙️ Halo Voice Assistant

### Local AI voice assistant built with Python, Ollama, Faster-Whisper, Piper and OpenWakeWord

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-black?style=for-the-badge)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=for-the-badge&logo=windows&logoColor=white)
![Status](https://img.shields.io/badge/Status-In_Development-orange?style=for-the-badge)

</div>

---

## Overview

**Halo Voice Assistant** is a local, privacy-focused voice assistant for Windows.

It listens for a wake word, converts speech to text, processes requests with a locally hosted language model through Ollama, and responds using text-to-speech. It also includes reminder management with SQLite and optional voice conversion support.

The project was created to explore local artificial intelligence, speech processing, wake-word detection, task automation and GPU-assisted inference.

---

## Main Features

- Wake-word activation
- Speech-to-text with Faster-Whisper
- Local language-model processing through Ollama
- Text-to-speech with Piper
- Optional RVC-based voice conversion
- Reminder storage with SQLite
- Scheduled reminder notifications
- Voice commands for basic tasks
- GPU memory controls
- Configurable models and thresholds
- Local-first processing

---

## How It Works

```text
Microphone input
      │
      ▼
OpenWakeWord
      │
      ▼
Faster-Whisper
Speech-to-text
      │
      ▼
Ollama local model
Intent and response processing
      │
      ├── Reminder tools
      ├── Time and utility commands
      └── SQLite database
      │
      ▼
Piper text-to-speech
      │
      ▼
Optional RVC voice conversion
      │
      ▼
Audio response
```

---

## Technology Stack

### Artificial Intelligence

- Ollama
- Llama 3.2 3B
- Faster-Whisper
- OpenWakeWord

### Audio

- Piper TTS
- Optional RVC voice conversion
- Microphone input and audio playback

### Application

- Python
- SQLite
- JSON configuration
- Background scheduling

### Hardware Acceleration

- NVIDIA CUDA
- FP16 inference where supported
- Configurable GPU memory usage

---

## Requirements

### Software

- Windows 10 or Windows 11
- Python 3.10 or newer
- Git
- Ollama
- A configured microphone
- CUDA-compatible drivers for GPU acceleration

### Recommended Hardware

- 8 GB RAM or more
- Modern Intel or AMD processor
- NVIDIA GPU with at least 4 GB VRAM for accelerated inference

### Tested Environment

The project has been tested on:

```text
Operating system: Windows 10/11
Processor: Intel Core i5, 11th generation
Graphics card: NVIDIA RTX 2050, 4 GB VRAM
Memory: 8 GB RAM or more
```

> Hardware requirements may vary depending on the Whisper model, Ollama model and voice-conversion configuration.

---

## Installation

### 1. Clone the repository

```powershell
git clone https://github.com/MarcoDianapoli/Asistente-Cortana.git
cd Asistente-Cortana
```

### 2. Create a virtual environment

```powershell
python -m venv venv
venv\Scripts\activate
```

### 3. Install Python dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Install and configure Ollama

Install Ollama from its official distribution and verify that it is available:

```powershell
ollama --version
```

Start the Ollama service:

```powershell
ollama serve
```

In another terminal, download the language model:

```powershell
ollama pull llama3.2:3b
```

Verify the installed models:

```powershell
ollama list
```

### 5. Configure CUDA

GPU acceleration is optional but recommended.

Verify that the NVIDIA driver detects your GPU:

```powershell
nvidia-smi
```

Install the CUDA version compatible with your Python packages and NVIDIA driver when GPU execution is required.

---

## Voice Models

### Faster-Whisper

The configured Whisper model is downloaded automatically when it is first used.

The selected model can be changed in `config.json`.

### Piper TTS

Place the Piper model and its configuration file inside:

```text
assets/piper/
```

Example:

```text
assets/piper/en_US-lessac-medium.onnx
assets/piper/en_US-lessac-medium.onnx.json
```

### Optional RVC Model

Place a compatible RVC model inside:

```text
assets/rvc/
```

Example:

```text
assets/rvc/voice-model.pth
```

> Voice models are not included in this repository. Only use models that you created yourself or are legally authorized to use. Respect the licenses, privacy and voice rights associated with every model.

### OpenWakeWord

Wake-word models are loaded from the configured assets directory or downloaded by the relevant dependency, depending on the current project configuration.

---

## Project Structure

```text
Asistente-Cortana/
├── main.py
├── config.json
├── requirements.txt
├── voice_assistant/
│   ├── __init__.py
│   ├── database.py
│   ├── tools.py
│   └── audio.py
├── assets/
│   ├── wakeword/
│   ├── piper/
│   └── rvc/
├── reminders.db
└── README.md
```

### Main Components

- `main.py`: application entry point
- `config.json`: model, audio and GPU configuration
- `database.py`: SQLite reminder storage and scheduling
- `tools.py`: Ollama tools and command handling
- `audio.py`: speech recognition, text-to-speech and optional voice conversion
- `assets/`: local model files
- `reminders.db`: local reminder database generated during use

---

## Configuration

The main settings are stored in:

```text
config.json
```

Example:

```json
{
  "gpu_memory_limit": 0.8,
  "whisper": {
    "size": "small"
  },
  "audio": {
    "wakeword_threshold": 0.5
  }
}
```

### Lower-Memory Configuration

For systems with limited VRAM, reduce memory usage:

```json
{
  "gpu_memory_limit": 0.6,
  "whisper": {
    "size": "tiny"
  }
}
```

### Wake-Word Sensitivity

If the wake word is not detected reliably, adjust:

```json
{
  "audio": {
    "wakeword_threshold": 0.3
  }
}
```

A lower threshold can increase sensitivity, but it may also produce more false activations.

---

## Running the Assistant

Activate the virtual environment:

```powershell
venv\Scripts\activate
```

Start the application:

```powershell
python main.py
```

The assistant waits for the wake word configured in `config.json`.

After activation:

1. The microphone captures the command.
2. Faster-Whisper transcribes the audio.
3. Ollama processes the request.
4. Tools are executed when needed.
5. Piper generates the spoken response.
6. Optional voice conversion is applied.

---

## Example Commands

```text
Remind me to buy milk in 30 minutes.
What reminders do I have?
Mark reminder 1 as completed.
What time is it?
```

The exact supported commands depend on the tool definitions currently implemented in the project.

---

## Privacy

Halo Voice Assistant is designed around local processing.

Depending on the configuration:

- Speech recognition runs locally.
- The language model runs locally through Ollama.
- Reminders are stored locally in SQLite.
- Voice models remain on the local machine.
- No cloud API is required for the core workflow.

Users should still review every dependency and configuration before processing sensitive information.

---

## Troubleshooting

### CUDA is not available

Check GPU detection:

```powershell
nvidia-smi
```

Then verify that your installed PyTorch, CUDA and NVIDIA driver versions are compatible.

The assistant may still run on CPU, but performance can be slower depending on the selected models.

### Ollama does not respond

Verify the service and installed models:

```powershell
ollama list
```

Start the service if necessary:

```powershell
ollama serve
```

Confirm that the configured model name matches an installed model.

### Wake word is not detected

- Confirm that Windows can access the microphone.
- Check the selected input device.
- Reduce the wake-word threshold gradually.
- Test in a quiet environment.
- Verify that the wake-word model exists in the expected directory.

### The microphone is not detected

Review Windows privacy settings:

```text
Settings → Privacy & security → Microphone
```

Confirm that microphone access is enabled for desktop applications.

### High GPU memory usage

- Reduce `gpu_memory_limit`.
- Use the `tiny` Whisper model.
- Disable optional RVC processing.
- Use a smaller Ollama model.
- Close other GPU-intensive applications.

### Piper does not generate audio

Verify that both required files exist:

```text
model.onnx
model.onnx.json
```

Also confirm that the file paths in `config.json` match the actual model locations.

---

## What I Learned

Through this project, I strengthened my understanding of:

- Local language-model integration
- Speech-to-text pipelines
- Text-to-speech systems
- Wake-word detection
- SQLite data persistence
- Task scheduling
- Python modular architecture
- GPU memory management
- Configuration-driven applications
- Audio-device troubleshooting

---

## Future Improvements

- Add a graphical settings interface
- Add support for multiple wake words
- Improve intent validation
- Add automated tests
- Add encrypted local configuration
- Improve error handling and logs
- Add multilingual support
- Add plugin-based tools
- Add Docker support where practical
- Add a release package for easier installation

---

## Project Status

This project is currently under active development and is included in my professional software development portfolio.

---

## Author

Developed by **Axel Marco Antonio López Plascencia**.

- GitHub: [MarcoDianapoli](https://github.com/MarcoDianapoli)
- LinkedIn: [Axel Marco Antonio López Plascencia](https://www.linkedin.com/in/axellopez-130221-p)
- Email: [plzaxel13@gmail.com](mailto:plzaxel13@gmail.com)

---

## Disclaimer

This is an independent educational project and is not affiliated with or endorsed by Microsoft, Xbox Game Studios, 343 Industries or any other third party.

Third-party names, voices, models and trademarks belong to their respective owners.
