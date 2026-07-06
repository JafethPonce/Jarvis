#!/usr/bin/env python3
"""
Double-clap welcome script para Windows.

Detecta activacion por aplausos o frase -> voz AI dice bienvenido -> abre YouTube -> VS Code + GitHub Desktop.

Dependencias:
    python -m pip install sounddevice numpy pyttsx3 SpeechRecognition

Uso:
    python bienvenido_jarvis.py
"""

import os
import sys
import time
import threading
import subprocess
import webbrowser
import platform
import glob

import numpy as np
import sounddevice as sd
import pyttsx3

try:
    import speech_recognition as sr
except Exception:
    sr = None

# ──────────────────────────────────────────────────────────────────────────────
#  Configuración
# ──────────────────────────────────────────────────────────────────────────────
SAMPLE_RATE    = 44100
BLOCK_SIZE     = int(SAMPLE_RATE * 0.05)   # 50 ms por bloque
THRESHOLD      = 0.1 #RMS mínimo para contar como aplauso  <- ajusta si falla
COOLDOWN       = 0.1    # segundos de pausa mínima entre aplausos
DOUBLE_WINDOW  = 2.0     # ventana de tiempo para el segundo aplauso
RUN_ONCE       = True    # True: ejecuta una sola vez y termina
REARM_DELAY    = 25.0    # segundos antes de aceptar otro doble ablauso
TRIGGER_MODE   = "voice"  # "voice" o "clap"
WAKE_PHRASE    = "Hola Jarvis"
WAKE_LANGUAGE  = "es-MX"

YOUTUBE_URL    = "https://www.youtube.com/watch?v=hEIexwwiKKU"
MENSAJE        = "Bienvenido a casa señor, enseguida le abro las aplicaciones para que pueda empezar a trabajar"
NEW_PROJECT    = os.path.expanduser("~/Desktop/nuevo_proyecto")
IS_WINDOWS     = platform.system() == "Windows"
# ──────────────────────────────────────────────────────────────────────────────
#  Estado global
# ──────────────────────────────────────────────────────────────────────────────
clap_times: list[float] = []
triggered = False
last_trigger_at = 0.0
lock = threading.Lock()


# ──────────────────────────────────────────────────────────────────────────────
#  Detección de aplausos
# ──────────────────────────────────────────────────────────────────────────────
def audio_callback(indata, frames, time_info, status):
    global triggered, clap_times, last_trigger_at

    if triggered:
        return

    rms = float(np.sqrt(np.mean(indata ** 2)))
    now = time.time()

    # Evita re-disparos por ruido/musica justo despues de abrir apps.
    if (now - last_trigger_at) < REARM_DELAY:
        return

    if rms > THRESHOLD:
        with lock:
            # Ignora si estamos en el cooldown del aplauso anterior
            if clap_times and (now - clap_times[-1]) < COOLDOWN:
                return

            clap_times.append(now)
            # Limpia aplausos fuera de la ventana
            clap_times = [t for t in clap_times if now - t <= DOUBLE_WINDOW]

            count = len(clap_times)
            print(f"  Aplauso {count}/2  (RMS={rms:.3f})")

            if count >= 2:
                triggered = True
                last_trigger_at = now
                clap_times = []
                threading.Thread(target=secuencia_bienvenida, daemon=True).start()


# ──────────────────────────────────────────────────────────────────────────────
#  Secuencia de bienvenida
# ──────────────────────────────────────────────────────────────────────────────
def secuencia_bienvenida():
    print("\n Iniciando secuencia de bienvenida…\n")

    hablar(MENSAJE)
    abrir_youtube()
    abrir_apps_lado_a_lado()

    print("\n Secuencia completada.\n")


def hablar(texto: str):
    """TTS con pyttsx3 (funciona en Windows, macOS y Linux)."""
    print(f" Diciendo: «{texto}»")

    try:
        engine = pyttsx3.init()
        voices = engine.getProperty("voices")

        # Busca voz en español
        esp = [v for v in voices if "es" in v.id.lower() or "spanish" in v.name.lower()]
        if esp:
            engine.setProperty("voice", esp[0].id)
            print(f"     Voz: {esp[0].name}")
        else:
            print("     Voz por defecto (no se encontró español)")

        engine.setProperty("rate", 148)
        engine.say(texto)
        engine.runAndWait()
    except Exception as e:
        print(f"     Error en TTS: {e}")


def abrir_youtube():
    print(f" Abriendo YouTube…")
    webbrowser.open(YOUTUBE_URL)
    time.sleep(1.2)  # deja que el navegador cargue antes de seguir


def abrir_apps_lado_a_lado():
    """Abre VS Code y GitHub Desktop. En Windows, lado a lado es manual."""

    # Asegura que existe la carpeta del nuevo proyecto
    os.makedirs(NEW_PROJECT, exist_ok=True)

    # Abre VS Code
    print(" Abriendo VS Code...")
    try:
        if IS_WINDOWS:
            subprocess.Popen(f'code "{NEW_PROJECT}"', shell=True)
        else:
            subprocess.Popen(["open", "-a", "Visual Studio Code", NEW_PROJECT])
    except Exception as e:
        print(f"     No se pudo abrir VS Code: {e}")
    time.sleep(1.5)

    # Abre GitHub Desktop
    print(" Abriendo GitHub Desktop...")
    try:
        if IS_WINDOWS:
            opened = False

            # Primero intenta el ejecutable real para evitar redireccion a Microsoft Store.
            candidates = [
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "GitHubDesktop", "GitHubDesktop.exe"),
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "GitHubDesktop", "app-*", "GitHubDesktop.exe"),
                os.path.join(os.environ.get("ProgramFiles", ""), "GitHub Desktop", "GitHubDesktop.exe"),
                os.path.join(os.environ.get("ProgramFiles(x86)", ""), "GitHub Desktop", "GitHubDesktop.exe")
            ]

            resolved = []
            for item in candidates:
                if "*" in item:
                    resolved.extend(glob.glob(item))
                else:
                    resolved.append(item)

            # Prioriza las versiones mas recientes en carpetas app-*.
            resolved = sorted(set(resolved), reverse=True)

            for exe in resolved:
                if os.path.isfile(exe):
                    subprocess.Popen([exe])
                    opened = True
                    break

            # Fallback final al protocolo, por si la instalacion usa otro registro.
            if not opened:
                try:
                    os.startfile("githubdesktop://")
                    opened = True
                except Exception:
                    pass

            if not opened:
                print("     No se encontro GitHub Desktop instalado.")
        else:
            subprocess.Popen(["open", "-a", "GitHub Desktop"])
    except Exception as e:
        print(f"     No se pudo abrir GitHub Desktop: {e}")
    time.sleep(1.5)

    print(" Consejo: usa Win + Flecha Izq/Der para acomodar ventanas")


def obtener_resolucion_pantalla() -> tuple[int, int]:
    """Obtiene resolución de pantalla (Windows, macOS, Linux)."""
    try:
        if IS_WINDOWS:
            import ctypes
            user32 = ctypes.windll.user32
            return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        else:
            out = subprocess.run(
                ["osascript", "-e",
                 "tell application \"Finder\" to get bounds of window of desktop"],
                capture_output=True, text=True
            ).stdout.strip()
            parts = [int(x.strip()) for x in out.split(",")]
            return parts[2], parts[3]
    except Exception:
        return 1920, 1080


def encontrar_cursor():
    """Busca la ruta de Cursor en el PATH (Windows / macOS / Linux)."""
    if IS_WINDOWS:
        result = subprocess.run(["where", "cursor"], capture_output=True, text=True)
    else:
        result = subprocess.run(["which", "cursor"], capture_output=True, text=True)
    
    if result.returncode == 0:
        return result.stdout.strip()
    return None


def escuchar_frase() -> bool:
    """Escucha una frase de activacion y ejecuta la secuencia."""
    global triggered, last_trigger_at

    if sr is None:
        print("Falta SpeechRecognition. Instala con: python -m pip install SpeechRecognition")
        return False

    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True

    try:
        with sr.Microphone() as source:
            print(f" Di la frase: '{WAKE_PHRASE}'")
            print("  Ajustando ruido ambiente...")
            recognizer.adjust_for_ambient_noise(source, duration=1)

            while True:
                try:
                    audio = recognizer.listen(source, timeout=None, phrase_time_limit=4)
                    text = recognizer.recognize_google(audio, language=WAKE_LANGUAGE).lower().strip()

                    if text:
                        print(f"  Escuchado: {text}")

                    if WAKE_PHRASE in text:
                        triggered = True
                        last_trigger_at = time.time()
                        print(" Frase detectada")
                        secuencia_bienvenida()

                        if RUN_ONCE:
                            print("\n Modo una sola ejecucion: finalizado.\n")
                            return True

                        triggered = False
                        print("\n Escuchando de nuevo…\n")

                except sr.UnknownValueError:
                    continue
                except sr.RequestError as e:
                    print(f"Error de reconocimiento de voz: {e}")
                    return False
    except Exception as e:
        print(f"Error de microfono para reconocimiento de voz: {e}")
        return False


# ──────────────────────────────────────────────────────────────────────────────
#  Main
# ──────────────────────────────────────────────────────────────────────────────
def main():
    global triggered

    print("=" * 55)
    if TRIGGER_MODE == "voice":
        print("  Modo voz activo (Ctrl+C para salir)")
        print(f"  Frase de activacion: {WAKE_PHRASE}")
    else:
        print(" Escuchando aplausos… (Ctrl+C para salir)")
        print(f"  Umbral actual: {THRESHOLD}  (ajusta THRESHOLD si falla)")
    print("=" * 55)

    if TRIGGER_MODE == "voice":
        ok = escuchar_frase()
        if not ok:
            sys.exit(1)
        return

    try:
        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            blocksize=BLOCK_SIZE,
            channels=1,
            dtype="float32",
            callback=audio_callback,
        ):
            while True:
                time.sleep(0.1)
                if triggered:
                    if RUN_ONCE:
                        # Da tiempo a la secuencia y termina para evitar bucles.
                        time.sleep(10)
                        print("\n Modo una sola ejecucion: finalizado.\n")
                        break

                    # Modo continuo: espera y rearma escucha.
                    time.sleep(8)
                    triggered = False
                    print("\n Escuchando de nuevo…\n")
    except Exception as e:
        print(f"\nError de audio: {e}")
        print("Verifica tu microfono predeterminado y permisos de entrada de audio.")
        try:
            print("\nDispositivos detectados:")
            print(sd.query_devices())
        except Exception:
            pass
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nHasta luego! ")
        sys.exit(0)


if __name__ == "__main__":
    main()
