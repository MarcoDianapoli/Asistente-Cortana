import numpy as np
import torch
import threading
import time
import os
import logging
from typing import Optional, Callable
import sounddevice as sd
from faster_whisper import WhisperModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class WakeWordDetector:
    def __init__(self, threshold: float = 0.1): 
        self.threshold = threshold
        self.model = None
        self.running = False
        self.callback = None
        self.chunk_samples = 1280 

    def load(self):
        try:
            from openwakeword.model import Model
            
            model_file = os.path.join("assets", "wakeword", "cortana.onnx")
            
            if os.path.exists(model_file):
                logger.info(f"[WakeWord] Cargando modelo personalizado: {model_file}...")
                self.model = Model(wakeword_models=[model_file], inference_framework="onnx")
                return True
            else:
                logger.error(f"[WakeWord] ERROR: No se encontró el archivo en {model_file}")
                return False
                
        except Exception as e:
            logger.error(f"[WakeWord] Error al cargar: {e}")
            return False

    def start(self, callback: Callable):
        self.callback = callback
        self.running = True
        
        def _detection_loop():
            samplerate = 16000
            
            def audio_callback(indata, frames, time_info, status):
                if not self.running or self.model is None:
                    return
                    
                try:
                    audio_chunk = indata[:, 0]
                    self.model.predict(audio_chunk)
                    
                    for mdly, scores in self.model.prediction_buffer.items():
                        if scores[-1] > self.threshold:
                            if "cortana" in mdly.lower(): 
                                logger.info(f"[WakeWord] ¡Cortana detectada! Score: {scores[-1]:.2f}")
                                if self.callback:
                                    # LA SOLUCIÓN: Disparamos la respuesta en un hilo separado
                                    # Esto evita que el micrófono se congele
                                    threading.Thread(target=self.callback, args=("cortana",), daemon=True).start()
                                    self.model.reset()
                except Exception as e:
                    logger.error(f"[WakeWord] Error en callback de audio: {e}")

            try:
                with sd.InputStream(
                    channels=1,
                    samplerate=samplerate,
                    blocksize=self.chunk_samples,
                    callback=audio_callback,
                    dtype=np.int16
                ):
                    logger.info("[WakeWord] Escuchando... Di 'Cortana'")
                    while self.running:
                        time.sleep(0.1)
            except Exception as e:
                logger.error(f"[WakeWord] Error en stream de audio: {e}")

        self.thread = threading.Thread(target=_detection_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

class SpeechToText:
    def __init__(self, model_size: str = "base", device: str = "cuda"):
        self.model_size = model_size
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = None
    
    def load(self):
        try:
            # Forzamos CPU si los logs decían que GPU no estaba disponible realmente
            compute_type = "float16" if self.device == "cuda" else "int8"
            self.model = WhisperModel(self.model_size, device=self.device, compute_type=compute_type)
            logger.info(f"[STT] Whisper cargado en {self.device}")
            return True
        except Exception as e:
            logger.error(f"[STT] Error: {e}")
            return False

    def transcribe(self, audio_data: np.ndarray) -> str:
        if not self.model: return ""
        segments, _ = self.model.transcribe(audio_data, language="es", beam_size=5)
        return " ".join([s.text for s in segments]).strip()


class TextToSpeech:
    def __init__(self, model_path: str = "models/CortanaFinal.pth", index_path: str = "models/added_IVF200_Flat_nprobe_1_mi-test_v2.index"):
        self.model_path = model_path
        self.index_path = index_path
        self.rvc_model = None 

    def load(self):
        try:
            from rvc_python.infer import RVCInference 
            logger.info(f"[TTS] Cargando motor RVC...")
            self.rvc_model = RVCInference(device="cpu")
            
            # EL SECRETO: En tu versión se llama 'load_model'
            self.rvc_model.load_model(self.model_path)
            logger.info(f"[TTS] Modelo Cortana cargado con éxito.")
            return True
        except Exception as e:
            logger.error(f"[TTS] Error al cargar motor RVC: {e}")
            return False

    def speak(self, text: str, use_rvc: bool = True) -> Optional[np.ndarray]:
        import pyttsx3
        import wave
        
        # 1. Generar audio base con la voz de Windows
        engine = pyttsx3.init()
        temp_base = "temp_base.wav"
        temp_rvc = "temp_cortana.wav"
        
        engine.save_to_file(text, temp_base)
        engine.runAndWait()

        # 2. Convertir a voz de Cortana
        if use_rvc and self.rvc_model:
            try:
                # En tu versión, solo pasamos la entrada y la salida directamente.
                # El tono (pitch) asume 0 por defecto, lo cual es perfecto.
                self.rvc_model.infer_file(temp_base, temp_rvc)
                path_to_load = temp_rvc
            except Exception as e:
                logger.error(f"[RVC] Fallo en conversión: {e}")
                path_to_load = temp_base
        else:
            path_to_load = temp_base

        # 3. Cargar el audio resultante
        try:
            with wave.open(path_to_load, 'rb') as wf:
                frames = wf.readframes(wf.getnframes())
                audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
            return audio
        except Exception as e:
            logger.error(f"[TTS] Error cargando wave: {e}")
            return None
        finally:
            # Limpiar archivos temporales
            for f in [temp_base, temp_rvc]:
                if os.path.exists(f): 
                    try: os.remove(f)
                    except: pass


class AudioProcessor:
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.wakeword = WakeWordDetector(threshold=0.1)
        self.stt = SpeechToText()
        self.tts = TextToSpeech()
        self.is_listening = False

    def initialize(self) -> bool:
        logger.info("=== Iniciando Sistemas de Audio ===")
        # Intentamos cargar el WakeWord, pero capturamos el error para no detener el sistema
        try:
            self.wakeword.load()
        except:
            pass 
        
        self.stt.load()
        self.tts.load()
        # Siempre retornamos True para forzar el inicio del asistente
        return True

    def speak(self, text: str, **kwargs):
        use_rvc = kwargs.get("use_rvc", True)
        audio = self.tts.speak(text, use_rvc=use_rvc)
        
        if audio is not None:
            # SOLUCIÓN DE LA ARDILLA: RVC usa 40000Hz, pyttsx3 usa 22050Hz
            rate = 40000 if use_rvc else 22050
            sd.play(audio, rate)
            sd.wait()

    def listen_for_command(self, duration: float = 4.0) -> str:
        samplerate = 16000
        recording = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1)
        sd.wait()
        return self.stt.transcribe(recording.flatten())


class AudioManager:
    _instance = None
    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config: dict = None):
        if not hasattr(self, 'initialized'):
            self.processor = AudioProcessor(config)
            self.initialized = True

    def initialize(self): return self.processor.initialize()
    def start_wakeword_listening(self, callback): self.processor.wakeword.start(callback)
    def stop_wakeword_listening(self): self.processor.wakeword.stop()
    def speak(self, text, **kwargs): self.processor.speak(text, **kwargs)
    def listen_command(self, timeout: float = 5.0): 
        return self.processor.listen_for_command(duration=timeout)