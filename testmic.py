import sounddevice as sd
import numpy as np

print("Habla por el micrófono. Deberías ver barras moviéndose...")

def callback(indata, frames, time, status):
    volumen = np.linalg.norm(indata) * 10
    print("|" * int(volumen))

with sd.InputStream(callback=callback):
    sd.sleep(10000) # Escuchará por 10 segundos