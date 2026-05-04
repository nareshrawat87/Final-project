import os
import tempfile
import warnings
import shutil
from backend.config import DEMO_MODE

warnings.filterwarnings("ignore")

# Ensure ffmpeg is in PATH using imageio_ffmpeg if available
try:
    import imageio_ffmpeg
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    ffmpeg_dir = os.path.dirname(exe)
    ffmpeg_exe = os.path.join(ffmpeg_dir, 'ffmpeg.exe')
    if not os.path.exists(ffmpeg_exe):
        shutil.copy(exe, ffmpeg_exe)
    if ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] += os.pathsep + ffmpeg_dir
except ImportError:
    pass

try:
    import cv2
    import numpy as np
    import whisper
    HAS_CV2_WHISPER = True
except ImportError as e:
    HAS_CV2_WHISPER = False
    print(f"Warning: Missing video dependencies: {e}")

whisper_model = None

def detect_face_in_frame(frame_bytes: bytes) -> bool:
    if DEMO_MODE or not HAS_CV2_WHISPER:
        return True # Mock for environments without OpenCV
    try:
        np_arr = np.frombuffer(frame_bytes, np.uint8)
        img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if img is None:
            return False

        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        
        return len(faces) > 0
    except Exception as e:
        return False

def transcribe_audio(audio_bytes: bytes) -> dict:
    if not audio_bytes or len(audio_bytes) < 20000:
        return {
            "text": "No audio detected",
            "status": "FAILED"
        }
        
    print(f"[TRANSCRIPTION] Received audio: {len(audio_bytes)} bytes")
    
    if not HAS_CV2_WHISPER:
        return {"text": "Audio captured but transcription failed", "status": "FAILED"}
        
    global whisper_model
    if whisper_model is None:
        try:
            whisper_model = whisper.load_model("base")
        except Exception as e:
            print(f"[TRANSCRIPTION] Model load failed: {e}")
            return {"text": "Transcription failed due to processing error", "status": "FAILED"}
            
    try:
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name
        
        for attempt in range(1, 3):
            try:
                result = whisper_model.transcribe(tmp_path)
                text = result.get("text", "").strip()
                if not text:
                    print(f"[TRANSCRIPTION] Attempt {attempt} failed: No text extracted")
                    if attempt == 2:
                        print("[TRANSCRIPTION] FINAL STATUS: FAILED")
                        return {"text": "Audio captured but no speech detected", "status": "FAILED"}
                    print("[TRANSCRIPTION] Retrying...")
                    continue
                
                os.remove(tmp_path)
                print("[TRANSCRIPTION] FINAL STATUS: SUCCESS")
                return {"text": text, "status": "SUCCESS"}
            except Exception as e:
                print(f"[TRANSCRIPTION] Attempt {attempt} failed: {e}")
                if attempt == 2:
                    print("[TRANSCRIPTION] FINAL STATUS: FAILED")
                    return {"text": "Transcription failed due to processing error", "status": "FAILED"}
                print("[TRANSCRIPTION] Retrying...")
                
    except Exception as e:
        print(f"[TRANSCRIPTION] Unexpected error: {e}")
    finally:
        try:
            if 'tmp_path' in locals() and os.path.exists(tmp_path):
                os.remove(tmp_path)
        except:
            pass
            
    return {"text": "Transcription failed due to processing error", "status": "FAILED"}
