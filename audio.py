import os
import time
import threading
import winsound
import pyttsx3
from logger import write_log

class VoiceEngine:
    def __init__(self):
        self.ar_voice = None
        self.en_voice = None
        self.has_gtts = False
        self.setup_engine()

    def setup_engine(self):
        try:
            eng = pyttsx3.init()
            voices = eng.getProperty('voices')
            for voice in voices:
                v_name = voice.name.lower()
                if 'arabic' in v_name or 'ar' in getattr(voice, 'languages', []):
                    self.ar_voice = voice.id
                elif 'zira' in v_name or 'hazel' in v_name or 'english' in v_name or 'en' in getattr(voice, 'languages', []):
                    if not self.en_voice: self.en_voice = voice.id
            write_log(f"✅ pyttsx3: تم العثور على {len(voices)} صوت | عربي: {self.ar_voice} | إنجليزي: {self.en_voice}")
        except Exception as e:
            write_log(f"❌ pyttsx3 فشل: {e}")
        try:
            from gtts import gTTS
            self.has_gtts = True
            write_log("✅ gTTS متاح (للنطق العربي عبر الإنترنت)")
        except ImportError:
            self.has_gtts = False
            write_log("⚠️ gTTS غير مثبت - لن يعمل النطق العربي عبر الإنترنت")

    def _say_gtts(self, text, lang_code):
        try:
            from gtts import gTTS
            import tempfile
            import subprocess
            tts = gTTS(text=text, lang=lang_code)
            temp_file = os.path.join(tempfile.gettempdir(), "eyevoice_tts.mp3")
            tts.save(temp_file)
            try:
                from playsound import playsound
                playsound(temp_file)
                write_log("✅ gTTS: تم النطق عبر playsound")
            except:
                try:
                    os.system(f'start /min /wait wmplayer "{temp_file}"')
                    write_log("✅ gTTS: تم النطق عبر Windows Media Player")
                except:
                    try:
                        subprocess.run(['powershell', '-Command', f'(New-Object Media.SoundPlayer "{temp_file}").PlaySync();'], timeout=10)
                        write_log("✅ gTTS: تم النطق عبر PowerShell SoundPlayer")
                    except Exception as e2:
                        write_log(f"❌ gTTS: فشل تشغيل الملف الصوتي: {e2}")
            try:
                os.remove(temp_file)
            except:
                pass
        except Exception as e:
            write_log(f"❌ gTTS: خطأ في التوليد: {e}")
            self._say_pyttsx3(text, "ar")

    def _say_pyttsx3(self, text, lang):
        try:
            eng = pyttsx3.init()
            eng.setProperty('rate', 145)
            if lang == "ar" and self.ar_voice:
                eng.setProperty('voice', self.ar_voice)
                write_log(f"🎤 pyttsx3: استخدام الصوت العربي ({self.ar_voice})")
            elif lang == "en" and self.en_voice:
                eng.setProperty('voice', self.en_voice)
            eng.say(text)
            eng.runAndWait()
            write_log("✅ pyttsx3: تم النطق بنجاح")
        except Exception as e:
            write_log(f"❌ pyttsx3 فشل: {e}")
            try:
                import win32com.client
                speaker = win32com.client.Dispatch("SAPI.SpVoice")
                speaker.Speak(text)
                write_log("✅ SAPI: تم النطق عبر محرك ويندوز الأصلي")
            except ImportError:
                write_log("❌ SAPI: مكتبة win32com غير مثبتة (pip install pywin32)")
            except Exception as e2:
                write_log(f"❌ SAPI فشل: {e2}")

    def _say_task(self, text, lang):
        if lang == "ar":
            if self.ar_voice:
                self._say_pyttsx3(text, lang)
            elif self.has_gtts:
                self._say_gtts(text, "ar")
            else:
                self._say_pyttsx3(text, lang)
        else:
            self._say_pyttsx3(text, lang)

    def speak(self, text, lang="ar"):
        if not text.strip():
            write_log("⚠️ محاولة نطق نص فارغ")
            return
        write_log(f"🔊 بدء النطق: {text[:100]}... (اللغة: {lang})")
        threading.Thread(target=self._say_task, args=(text, lang), daemon=True).start()

voice_sys = VoiceEngine()

def play_click():
    try: winsound.Beep(900, 60)
    except: pass

def play_back_sound():
    try: winsound.Beep(500, 80)
    except: pass

def play_delete_sound():
    try: winsound.Beep(1200, 70)
    except: pass

def play_undo_sound():
    try: winsound.Beep(700, 100)
    except: pass

def play_emergency_sound():
    for _ in range(5):
        winsound.Beep(1200, 400)
        time.sleep(0.2)
    winsound.Beep(800, 600)

def play_emergency_warning():
    winsound.Beep(1500, 200)
    time.sleep(0.1)
    winsound.Beep(1500, 200)

def play_loud_back():
    winsound.Beep(1300, 100)
    time.sleep(0.05)
    winsound.Beep(1000, 150)

def play_single_back():
    winsound.Beep(1000, 150)
