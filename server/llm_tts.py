# server/llm_tts.py
import os, requests, base64, tempfile
def call_elevenlabs_tts(text, voice="alloy"):
    ELEVEN_KEY = os.environ.get("ELEVENLABS_API_KEY", "")
    if not ELEVEN_KEY:
        return {"mode":"not_configured"}
    try:
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice}"
        headers = {"xi-api-key": ELEVEN_KEY, "Content-Type":"application/json"}
        body = {"text": text}
        r = requests.post(url, headers=headers, json=body, timeout=20)
        if r.status_code == 200:
            return {"mode":"audio_b64", "audio_base64": base64.b64encode(r.content).decode('utf-8')}
        return {"mode":"error", "error": r.text}
    except Exception as e:
        return {"mode":"error", "error": str(e)}

def speak_text_local(text, gender_preference="male"):
    # Use pyttsx3 for offline TTS. Try to select a Spanish (es) male voice.
    try:
        import pyttsx3
        engine = pyttsx3.init()
        voices = engine.getProperty('voices')
        selected_id = None
        # prefer Spanish male voices
        for v in voices:
            name = (v.name or "").lower()
            desc = (getattr(v, 'id', '') or '').lower()
            lang = ""
            try:
                lang = getattr(v, "languages", [""])[0] or ""
            except Exception:
                lang = ""
            lang = (lang or "").lower()
            if "es" in name or "spanish" in name or "es_" in lang or "es-" in lang or "españ" in name:
                # prefer male if indicated
                if gender_preference == "male" and ("male" in name or "man" in name or "hombre" in name):
                    selected_id = v.id
                    break
                if selected_id is None:
                    selected_id = v.id
        if selected_id:
            try:
                engine.setProperty('voice', selected_id)
            except Exception:
                pass
        engine.say(text)
        engine.runAndWait()
        return {"mode":"spoken_local"}
    except Exception as e:
        return {"mode":"error_local", "error": str(e)}

def speak_hybrid(text, pilot_name=None):
    # Compose message including pilot name if provided
    if pilot_name:
        full = f"{pilot_name}, {text}"
    else:
        full = text
    # Try ElevenLabs first
    res = call_elevenlabs_tts(full, voice=os.environ.get("ELEVENLABS_VOICE", "alloy"))
    if res.get("mode") == "audio_b64":
        # Save to temp file and attempt local playback (clients should prefer to receive audio via API)
        try:
            b64 = res["audio_base64"]
            audio_bytes = base64.b64decode(b64)
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
            tmp.write(audio_bytes)
            tmp.close()
            # Try to play using platform default player if available
            try:
                import subprocess, sys
                if sys.platform.startswith("win"):
                    os.startfile(tmp.name)
                elif sys.platform.startswith("linux"):
                    subprocess.Popen(["xdg-open", tmp.name])
                elif sys.platform.startswith("darwin"):
                    subprocess.Popen(["open", tmp.name])
            except Exception:
                pass
            return {"mode":"played_remote_audio", "file": tmp.name}
        except Exception as e:
            # fallback to local
            return speak_text_local(full, gender_preference="male")
    else:
        # fallback to local TTS
        return speak_text_local(full, gender_preference="male")
