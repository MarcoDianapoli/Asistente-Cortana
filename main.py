import os
import sys
import json
import logging
import threading
import time
import signal
from datetime import datetime
import tkinter as tk
from tkinter import scrolledtext

import torch

from voice_assistant.database import ReminderDatabase, ReminderScheduler
from voice_assistant.tools import (
    ToolCallingOllama,
    create_reminder_handler,
    get_reminders_handler,
    delete_reminder_handler,
    mark_completed_handler,
    get_current_time_handler
)
from voice_assistant.audio import AudioManager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('assistant.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class AssistantGUI:
    def __init__(self, assistant):
        self.assistant = assistant
        self.assistant.gui = self  # Conectamos el asistente con la interfaz
        
        self.root = tk.Tk()
        self.root.title("Halo Assistant - Terminal de Cortana")
        self.root.geometry("500x600")
        self.root.configure(bg="#1e1e1e") # Fondo oscuro tipo terminal
        
        # Área de chat
        self.chat_log = scrolledtext.ScrolledText(
            self.root, state='disabled', wrap='word', 
            bg="#252526", fg="#cccccc", font=("Consolas", 11)
        )
        self.chat_log.pack(padx=15, pady=15, fill=tk.BOTH, expand=True)
        
        # Marco para la entrada de texto
        self.input_frame = tk.Frame(self.root, bg="#1e1e1e")
        self.input_frame.pack(fill=tk.X, padx=15, pady=(0, 15))
        
        self.entry = tk.Entry(
            self.input_frame, font=("Consolas", 12), 
            bg="#3c3c3c", fg="#ffffff", insertbackground="white"
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10), ipady=5)
        self.entry.bind("<Return>", self.send_message)
        
        self.send_btn = tk.Button(
            self.input_frame, text="Enviar", command=self.send_message,
            bg="#007acc", fg="white", font=("Consolas", 10, "bold"),
            activebackground="#005999", activeforeground="white", relief=tk.FLAT
        )
        self.send_btn.pack(side=tk.RIGHT, ipadx=10, ipady=3)
        
        # Mensaje de bienvenida en la UI
        self.log_message("SISTEMA: Iniciando Halo Assistant...", color="#4CAF50")

    def send_message(self, event=None):
        text = self.entry.get().strip()
        if text:
            self.log_message(f"Tú: {text}", color="#569CD6")
            self.entry.delete(0, tk.END)
            
            # Ejecutamos el comando en un hilo separado para que no se congele la ventana
            threading.Thread(target=self.assistant._process_command, args=(text,), daemon=True).start()

    def log_message(self, msg, color="#cccccc"):
        self.chat_log.config(state='normal')
        
        # Insertar texto y aplicar color
        start_idx = self.chat_log.index(tk.END)
        self.chat_log.insert(tk.END, msg + "\n")
        end_idx = self.chat_log.index(tk.END)
        
        self.chat_log.tag_add(color, start_idx, end_idx)
        self.chat_log.tag_config(color, foreground=color)
        
        self.chat_log.see(tk.END)
        self.chat_log.config(state='disabled')

    def run(self):
        # Manejar el cierre de la ventana
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
        
    def on_closing(self):
        self.assistant.stop()
        self.root.destroy()


class HaloAssistant:
    VERSION = "1.1.0 (GUI Edition)"
    WAKE_WORDS = ["cortana", "arma", "alma"]
    
    def __init__(self, config_path: str = "config.json"):
        self.config_path = config_path
        self.config = self._load_config()
        
        self.running = False
        self.ollama = None
        self.db = None
        self.scheduler = None
        self.audio = None
        self.gui = None # Referencia a la interfaz gráfica
        
        self._setup_signal_handlers()
    
    def _load_config(self) -> dict:
        default_config = {
            "ollama": {
                "model": "llama3.2:3b",
                "base_url": "http://localhost:11434",
                "temperature": 0.7
            },
            "whisper": {
                "size": "base",
                "device": "cuda" if torch.cuda.is_available() else "cpu",
                "language": "es"
            },
            "audio": {
                "wakeword_path": "assets/wakeword",
                "wakeword_threshold": 0.1,
                "piper_model": "assets/piper/en_US-lessac-medium.onnx",
                "rvc_model": "assets/rvc/cortana.pth",
                "rvc_pitch": 0,
                "command_timeout": 5.0
            },
            "database": {
                "path": "reminders.db"
            },
            "scheduler": {
                "check_interval": 10
            },
            "gpu_memory_limit": 0.8
        }
        
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                default_config.update(user_config)
            except Exception as e:
                logger.warning(f"Error al cargar config: {e}")
        
        return default_config
    
    def _save_config(self):
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Error al guardar config: {e}")
    
    def _setup_signal_handlers(self):
        def signal_handler(sig, frame):
            logger.info("\n[Asistente] Señal de terminación recibida, apagando...")
            self.stop()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def _limit_gpu_memory(self):
        if not torch.cuda.is_available():
            return
        limit_gb = 4 * self.config.get("gpu_memory_limit", 0.8)
        try:
            torch.cuda.set_per_process_memory_fraction(
                self.config.get("gpu_memory_limit", 0.8),
                device=0
            )
        except Exception as e:
            logger.warning(f"[GPU] No se pudo limitar memoria: {e}")
    
    def initialize(self) -> bool:
        logger.info(f"=== Halo Assistant v{self.VERSION} ===")
        
        if torch.cuda.is_available():
            self._limit_gpu_memory()
        
        self.db = ReminderDatabase(self.config["database"]["path"])
        
        try:
            self.ollama = ToolCallingOllama(
                model=self.config["ollama"]["model"],
                base_url=self.config["ollama"]["base_url"]
            )
            self.ollama.register_handler("create_reminder", create_reminder_handler(self.db))
            self.ollama.register_handler("get_reminders", get_reminders_handler(self.db))
            self.ollama.register_handler("delete_reminder", delete_reminder_handler(self.db))
            self.ollama.register_handler("mark_completed", mark_completed_handler(self.db))
            self.ollama.register_handler("get_current_time", get_current_time_handler)
        except Exception as e:
            logger.error(f"[Ollama] Error: {e}")
            return False
        
        self.audio = AudioManager(self.config["audio"])
        if not self.audio.initialize():
            return False
        
        self.scheduler = ReminderScheduler(
            self.db,
            on_reminder_triggered=self._on_reminder_triggered
        )
        self.scheduler.check_interval = self.config["scheduler"]["check_interval"]
        
        return True
    
    def _on_reminder_triggered(self, reminder: dict):
        msg = f"Señor, tiene un recordatorio: {reminder['task']}"
        logger.info(f"[Recordatorio] {msg}")
        if self.gui:
            self.gui.log_message(f"🔔 RECORDATORIO: {reminder['task']}", color="#FFD700")
            
        try:
            from win10toast import ToastNotifier
            toaster = ToastNotifier()
            toaster.show_toast(
                title="🔔 Recordatorio - Cortana",
                msg=reminder['task'],
                duration=10,
                threaded=True,
                icon_path="assets/icon.ico"
            )
        except:
            pass
        
        self.audio.speak(msg)
        self.db.mark_completed(reminder['id'])
    
    def _handle_wakeword(self, wakeword: str):
        if self.gui:
            self.gui.log_message(f"--- 🎤 Detectado: '{wakeword}' ---", color="#4CAF50")
            
        self.audio.stop_wakeword_listening()
        self.audio.speak("¿En qué puedo servirle?", use_rvc=False)
        time.sleep(0.3)
        
        command = self.audio.listen_command(timeout=self.config["audio"]["command_timeout"])
        
        if not command:
            self.audio.speak("No escuché su comando, señor", use_rvc=False)
            self.audio.start_wakeword_listening(self._handle_wakeword)
            return
        
        if self.gui:
            self.gui.log_message(f"Tú (Voz): {command}", color="#569CD6")
            
        self._process_command(command)
        self.audio.start_wakeword_listening(self._handle_wakeword)
    
    def _process_command(self, command: str):
        try:
            context = f"Hora actual: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            if self.gui:
                self.gui.log_message("Cortana está procesando...", color="#888888")
                
            response = self.ollama.generate(command, context=context)
            
            if response["status"] == "success":
                response_text = response["response"]
                
                # Mostrar en la GUI
                if self.gui:
                    self.gui.log_message(f"Cortana: {response_text}", color="#D4D4D4")
                    
                # Leer en voz alta
                self.audio.speak(response_text, use_rvc=True)
                
            else:
                error_msg = response.get("response", "Error desconocido")
                if self.gui:
                    self.gui.log_message(f"Error: {error_msg}", color="#F44336")
                self.audio.speak(f"Error: {error_msg}", use_rvc=False)
                
        except Exception as e:
            logger.error(f"[Comando] Error al procesar: {e}")
            if self.gui:
                self.gui.log_message("Ocurrió un error al procesar tu solicitud.", color="#F44336")
            self.audio.speak("Ocurrió un error al procesar su solicitud", use_rvc=False)
    
    def start(self):
        if not self.initialize():
            logger.error("[Inicio] Falló inicialización")
            return False
            
        self.running = True
        self.scheduler.start()
        self.audio.start_wakeword_listening(self._handle_wakeword)
        self.audio.speak("Hola, señor. Sistemas en línea. ¿En qué puedo servirle?", use_rvc=False)
        return True
    
    def stop(self):
        logger.info("[Deteniendo] Apagando sistemas...")
        self.running = False
        if self.audio:
            self.audio.stop_wakeword_listening()
        if self.scheduler:
            self.scheduler.stop()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("[Detenido] Adiós, señor")

def main():
    assistant = HaloAssistant()
    
    # Iniciamos el motor del asistente en segundo plano
    if assistant.start():
        # Iniciamos la Interfaz Gráfica (Bloquea la terminal hasta que cierras la ventana)
        gui = AssistantGUI(assistant)
        gui.run()

if __name__ == "__main__":
    main()