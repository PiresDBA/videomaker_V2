# -*- coding: utf-8 -*-
"""Regera os comentarios do musical no VOICE STUDIO (Frida/Luninha), sem narrador masculino."""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import FFMPEG_EXE

root = Path("E:/videos/videomaker_v2").resolve()
proj = root / "projects/frida-luna-astronautas-v2"
au = proj / "assets/audio/wav"; au.mkdir(parents=True, exist_ok=True)
vo = Path("E:/videos/videomaker_v2/projects/frida-luna-astronautas-v2/work/vo_comentarios"); vo.mkdir(parents=True, exist_ok=True)

# VOZES DO VOICE STUDIO (Regra 21) + --instruct emocional (Regra 33)
VOZ = {"frida": ("Frida", "voz infantil alegre, sorridente e brincalhona, falando com entusiasmo"),
       "luna": ("Luninha", "voz infantil muito animada, risonha e saltitante, falando depressa e sorrindo")}
# So comentarios pontuais: Frida/Luna. Narrador = sem fala (musica manda).
# APENAS 1/3 das falas (3 comentarios pontuais). Avatar aparece junto com a voz (ver marcacao no script).
FALAS = {
 "sc_02": ("luna", "Olha, Frida! O foguete está chamando a gente!"),
 "sc_13": ("frida", "Olha... tem um pontinho azul na janela. É a nossa casa!"),
 "sc_19": ("luna", "Até a próxima, estrelinha! Volta pra brincar!"),
}
timings = []
for sid, (spk, texto) in sorted(FALAS.items()):
    voice, instruct = VOZ[spk]
    mp3 = vo / f"{sid}_{spk}.mp3"
    wav = vo / f"{sid}_{spk}.wav"
    cmd = ["C:/Users/Pires/AppData/Local/Programs/VoiceStudio/resources/cli/voicestudio.exe", "speak", texto,
           "--voice", voice, "--instruct", instruct, "-o", str(mp3), "--overwrite"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not mp3.exists():
        print(f"ERRO {sid} {voice}: {(r.stderr or r.stdout)[:150]}", flush=True); continue
    subprocess.run([FFMPEG_EXE, "-y", "-v", "error", "-i", str(mp3), "-ar", "44100", "-ac", "2", str(wav)], check=True)
    timings.append({"scene_id": sid, "speaker": spk, "voice": f"voice_studio:{voice}",
                    "wav_path": str(wav), "duration": round(
                        float(subprocess.run([str(Path(FFMPEG_EXE).with_name('ffprobe.exe')), "-v", "error",
                            "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
                            capture_output=True, text=True).stdout.strip() or 0), 2)})
    print(f"OK {sid} {voice}: {timings[-1]['duration']}s", flush=True)

(proj / "artifacts/tts_timings_v2.json").write_text(json.dumps(timings, ensure_ascii=False, indent=2), encoding="utf-8")
print("comentarios Voice Studio:", len(timings), "| total s:", round(sum(t['duration'] for t in timings), 2), flush=True)
