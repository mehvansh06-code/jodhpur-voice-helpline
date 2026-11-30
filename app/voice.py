import logging
from typing import Optional, Dict, Any
import httpx
from app.config import settings

logger = logging.getLogger("voice")

class VoiceEngine:
    async def transcribe_audio(self, audio_bytes: bytes, filename: str = "audio.wav") -> Dict[str, Any]:
        """Transcribes speech. Uses Sarvam AI if key configured; otherwise signals browser fallback."""
        if not settings.sarvam_api_key:
            return {
                "text": "",
                "provider": "browser_speech_fallback",
                "status": "key_not_set",
                "message": "Sarvam API key not set. Using Chrome Web Speech API in browser."
            }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                files = {"file": (filename, audio_bytes, "audio/wav")}
                data = {"model": "saaras:v1", "language_code": "hi-IN"}
                headers = {"api-subscription-key": settings.sarvam_api_key}

                resp = await client.post(
                    "https://api.sarvam.ai/speech-to-text",
                    files=files,
                    data=data,
                    headers=headers
                )
                if resp.status_code == 200:
                    res_data = resp.json()
                    transcript = res_data.get("transcript", "")
                    return {
                        "text": transcript,
                        "provider": "sarvam_ai",
                        "status": "success",
                        "language": "hi-IN"
                    }
                else:
                    logger.warning(f"Sarvam STT returned status {resp.status_code}: {resp.text}")
                    return {
                        "text": "",
                        "provider": "browser_speech_fallback",
                        "status": "provider_error",
                        "message": f"Sarvam error {resp.status_code}"
                    }
        except Exception as e:
            logger.error(f"Sarvam STT request failed: {e}")
            return {
                "text": "",
                "provider": "browser_speech_fallback",
                "status": "provider_error",
                "message": str(e)
            }

    async def text_to_speech(self, text: str, target_language: str = "hi-IN") -> Dict[str, Any]:
        """Synthesizes text to speech. Uses Sarvam AI if key configured; otherwise signals browser fallback."""
        if not settings.sarvam_api_key:
            return {
                "audio_base64": None,
                "provider": "browser_speech_fallback",
                "status": "key_not_set",
                "message": "Using browser speechSynthesis API."
            }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                payload = {
                    "inputs": [text],
                    "target_language_code": target_language,
                    "speaker": "meera",
                    "model": "bulbul:v1"
                }
                headers = {
                    "Content-Type": "application/json",
                    "api-subscription-key": settings.sarvam_api_key
                }
                resp = await client.post(
                    "https://api.sarvam.ai/text-to-speech",
                    json=payload,
                    headers=headers
                )
                if resp.status_code == 200:
                    data = resp.json()
                    audios = data.get("audios", [])
                    return {
                        "audio_base64": audios[0] if audios else None,
                        "provider": "sarvam_ai",
                        "status": "success"
                    }
                else:
                    return {
                        "audio_base64": None,
                        "provider": "browser_speech_fallback",
                        "status": "provider_error"
                    }
        except Exception as e:
            return {
                "audio_base64": None,
                "provider": "browser_speech_fallback",
                "status": "provider_error",
                "message": str(e)
            }

voice_engine = VoiceEngine()
