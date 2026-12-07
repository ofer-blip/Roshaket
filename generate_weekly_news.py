import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

TWIN_DIR = Path(r"C:\Users\User\.config\twin")
TELEGRAM_ENV = Path(r"C:\Users\User\Desktop\D-Dialog\telegram_bot\.env")
INDEX_HTML_PATH = Path(r"C:\Users\User\Desktop\D-Dialog\roshaket\public\index.html")
AMBIENT_PATH = Path(r"C:\Users\User\Desktop\D-Dialog\roshaket\podcast-service\ambient_soft_bg.wav")
API_BASE = "https://roshaket-podcast-engine-914327372720.europe-west1.run.app"
OUT_DIR = Path(r"C:\Users\User\Desktop\D-Dialog\roshaket\סרטוני הדרכה")
SEMESTER_START = datetime.date(2026, 10, 18)


def load_env_file(path: Path) -> dict[str, str]:
    env = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def get_current_academic_week(today: datetime.date | None = None) -> int:
    today = today or datetime.date.today()
    diff_days = (today - SEMESTER_START).days
    if diff_days < 0:
        return 0
    return min(14, (diff_days // 7) + 1)


def extract_week_tasks_from_html(week_num: int) -> list[dict]:
    if not INDEX_HTML_PATH.exists():
        return []
    html_text = INDEX_HTML_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        rf"weekNum:\s*{week_num}\b.*?tasks:\s*\[(.*?)\]\s*\}}",
        re.DOTALL,
    )
    m = pattern.search(html_text)
    if not m:
        return []
    tasks_block = m.group(1)
    tasks = []
    for line in tasks_block.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        course_m = re.search(r'course:\s*"([^"]+)"', line)
        title_m = re.search(r'title:\s*"([^"]+)"', line)
        desc_m = re.search(r'desc:\s*"([^"]+)"', line)
        weight_m = re.search(r'weight:\s*"([^"]+)"', line)
        if title_m:
            clean_desc = re.sub(r"<[^>]+>", " ", desc_m.group(1) if desc_m else "")
            clean_desc = re.sub(r"\s+", " ", clean_desc).strip()
            tasks.append(
                {
                    "course": course_m.group(1) if course_m else "",
                    "title": title_m.group(1),
                    "desc": clean_desc[:260],
                    "weight": weight_m.group(1) if weight_m else "",
                }
            )
    return tasks


def strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def generate_scenes_with_gemini(
    week_num: int,
    week_summaries: list[dict],
    week_tasks: list[dict],
    gemini_key: str,
) -> list[dict]:
    summaries_digest = []
    for s in week_summaries:
        summaries_digest.append(
            {
                "courseKey": s.get("courseKey"),
                "title": s.get("title"),
                "teaser": s.get("teaser"),
                "rules": [strip_html(r)[:220] for r in (s.get("rules") or [])[:3]],
                "concepts": [strip_html(c)[:260] for c in (s.get("concepts") or [])[:3]],
            }
        )

    prompt = f"""אתה עורך וידאו חדשותי קצר (Reels / WhatsApp 9:16) עבור אפליקציית הסטודנטים "ראש-שקט" (תואר שני בחינוך).
צור תסריט ומבנה סצנות JSON עבור מהדורת החדשות של שבוע {week_num}.

נתוני השבוע מהאפליקציה:
סיכומים שעלו לשבוע {week_num}:
{json.dumps(summaries_digest, ensure_ascii=False, indent=2)}

משימות ודדליינים מהלו"ז לשבוע {week_num}:
{json.dumps(week_tasks, ensure_ascii=False, indent=2)}

חוקי ברזל חובה:
1. אורך כולל של כל הקריינות יחד: כ-50 עד 65 שניות (5 או 6 סצנות קצרות).
2. הגייה בקריינות (narration):
   - את שם האפליקציה כתוב בקריינות תמיד "רוֹ-שקט" (עם חיריק/חולם ומקף כדי שיבוטא RO-SHAKET). בטקסט על המסך כתוב "ראש-שקט".
   - את המרצים בטא בקריינות: "דוקטור ישי מור", "דוקטור חאנין וָאסֶל", "דוקטור עדי לוי-ורד".
   - שמות הקורסים המדויקים: "הערכת תוכניות" (mor), "פיתוח חדשנות" (wassel), "סוגיות בהערכה" (levy).
   - מספרים ותאריכים בקריינות כתוב במילים ברורות בעברית (למשל "שישי בדצמבר" ולא "06.12").
3. החזר **רק** מערך JSON תקין (ללא markdown) של סצנות במבנה הבא בדיוק:
[
  {{
    "id": "intro",
    "badge": "חדשות ראש-שקט",
    "bg": "radial-gradient(circle at 50% 25%, #31102f 0%, #070b19 72%)",
    "borderColor": "rgba(239, 35, 60, 0.6)",
    "giantNum": "{week_num}",
    "tagClass": "tag-news",
    "courseTag": "🚀 מהדורת שבוע {week_num}",
    "title": "כותרת קצרה עד 6 מילים",
    "cards": [
      {{"icon": "🟣", "numClass": "num-purple", "title": "שם קורס", "sub": "תקציר 4-6 מילים"}}
    ],
    "narration": "טקסט קריינות קצר בעברית טבעית...",
    "captions": [
      "כתובית קצרה 1 עם <span class=\\"hl\\">מילת מפתח</span>",
      "כתובית קצרה 2 עם <span class=\\"hl\\">הדגשה</span>"
    ]
  }}
]
עבור סצנות הקורסים:
- השתמש ב-tagClass: "tag-mor" (סגול, num-purple), "tag-wassel" (תכלת, num-cyan), או "tag-news" (אדום).
- שמור על כרטיסים קצרים (עד 3 כרטיסים בסצנה, עד 8 מילים בכותרת כרטיס).
- סיים בסצנת outro קצרה שמפנה ל-roshaket.web.app.
"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    raw_text = res["candidates"][0]["content"]["parts"][0]["text"].strip()
    raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.MULTILINE).strip()
    scenes = json.loads(raw_text)
    if not isinstance(scenes, list) or len(scenes) < 3:
        raise ValueError("Gemini returned invalid scenes structure")
    return scenes


def synthesize_elevenlabs(text: str, out_mp3: Path, api_key: str, voice_id: str, model_id: str) -> float:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload = json.dumps(
        {
            "text": text,
            "model_id": model_id,
            "voice_settings": {
                "stability": 0.45,
                "similarity_boost": 0.85,
                "style": 0.25,
                "use_speaker_boost": True,
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        out_mp3.write_bytes(resp.read())

    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(out_mp3),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(probe.stdout.strip())


def build_html(scenes: list[dict], week_num: int) -> str:
    scenes_json = json.dumps(scenes, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Heebo:wght@400;600;700;800;900&display=swap');
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 720px;
    height: 1280px;
    overflow: hidden;
    font-family: 'Heebo', system-ui, -apple-system, sans-serif;
    background: #070b19;
    color: #ffffff;
  }}
  .stage {{
    position: relative;
    width: 720px;
    height: 1280px;
    overflow: hidden;
    background: radial-gradient(circle at 50% 22%, #172554 0%, #070b19 72%);
  }}
  .halftone {{
    position: absolute;
    inset: 0;
    background-image: radial-gradient(rgba(255,255,255,0.06) 1.5px, transparent 1.5px);
    background-size: 22px 22px;
    pointer-events: none;
  }}
  .grid-floor {{
    position: absolute;
    left: -20%;
    right: -20%;
    bottom: -140px;
    height: 520px;
    background-image:
      linear-gradient(to right, rgba(56, 189, 248, 0.16) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(56, 189, 248, 0.16) 1px, transparent 1px);
    background-size: 48px 48px;
    transform: perspective(500px) rotateX(68deg);
    opacity: 0.45;
  }}
  .progress-bar-row {{
    position: absolute;
    top: 34px;
    left: 28px;
    right: 28px;
    display: flex;
    gap: 8px;
    z-index: 20;
  }}
  .seg {{
    flex: 1;
    height: 6px;
    background: rgba(255,255,255,0.22);
    border-radius: 999px;
    overflow: hidden;
  }}
  .seg-fill {{
    height: 100%;
    width: 0%;
    background: linear-gradient(90deg, #38bdf8, #a855f7);
    border-radius: 999px;
  }}
  .top-header {{
    position: absolute;
    top: 58px;
    left: 32px;
    right: 32px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    z-index: 20;
  }}
  .brand-pill {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(255,255,255,0.18);
    padding: 8px 16px;
    border-radius: 999px;
    font-weight: 800;
    font-size: 20px;
    letter-spacing: 0.2px;
  }}
  .live-badge {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: #ef233c;
    color: #fff;
    padding: 7px 16px;
    border-radius: 999px;
    font-weight: 900;
    font-size: 18px;
    box-shadow: 0 6px 20px rgba(239, 35, 60, 0.45);
  }}
  .scene-body {{
    position: absolute;
    top: 140px;
    left: 36px;
    right: 36px;
    bottom: 220px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    z-index: 10;
  }}
  .giant-num {{
    position: absolute;
    font-size: 300px;
    font-weight: 900;
    color: rgba(239, 35, 60, 0.22);
    top: 40px;
    line-height: 1;
    user-select: none;
  }}
  .hero-card {{
    width: 100%;
    background: rgba(15, 23, 42, 0.88);
    border: 2px solid rgba(255,255,255,0.22);
    border-radius: 28px;
    padding: 36px 30px;
    box-shadow: 0 22px 60px rgba(0,0,0,0.55), 10px 10px 0px rgba(239, 35, 60, 0.85);
    text-align: center;
  }}
  .course-tag {{
    display: inline-block;
    padding: 8px 20px;
    border-radius: 999px;
    font-size: 22px;
    font-weight: 800;
    margin-bottom: 20px;
  }}
  .tag-mor {{ background: #4338ca; color: #eef2ff; box-shadow: 0 6px 20px rgba(67,56,202,0.5); }}
  .tag-wassel {{ background: #0369a1; color: #e0f2fe; box-shadow: 0 6px 20px rgba(3,105,161,0.5); }}
  .tag-news {{ background: #ef233c; color: #fff; }}
  .scene-title {{
    font-size: 46px;
    font-weight: 900;
    line-height: 1.18;
    margin-bottom: 24px;
    color: #ffffff;
  }}
  .cards-stack {{
    width: 100%;
    display: flex;
    flex-direction: column;
    gap: 16px;
    margin-top: 8px;
  }}
  .item-card {{
    display: flex;
    align-items: center;
    gap: 16px;
    background: rgba(30, 41, 59, 0.9);
    border: 1.5px solid rgba(148, 163, 184, 0.28);
    border-radius: 20px;
    padding: 18px 22px;
    text-align: right;
  }}
  .item-num {{
    width: 46px;
    height: 46px;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 900;
    font-size: 24px;
    flex-shrink: 0;
  }}
  .num-purple {{ background: #6366f1; color: #fff; }}
  .num-cyan {{ background: #0ea5e9; color: #fff; }}
  .num-red {{ background: #ef233c; color: #fff; }}
  .num-green {{ background: #10b981; color: #fff; }}
  .item-text-main {{ font-size: 26px; font-weight: 800; color: #f8fafc; line-height: 1.25; }}
  .item-text-sub {{ font-size: 20px; font-weight: 600; color: #94a3b8; margin-top: 4px; }}
  .split-box {{
    width: 100%;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    margin-top: 16px;
  }}
  .split-col {{
    border-radius: 22px;
    padding: 22px 18px;
    text-align: center;
  }}
  .split-bad {{ background: rgba(239, 35, 60, 0.16); border: 2px solid #ef233c; }}
  .split-good {{ background: rgba(16, 185, 129, 0.16); border: 2px solid #10b981; }}
  .subtitle-wrap {{
    position: absolute;
    bottom: 68px;
    left: 36px;
    right: 36px;
    display: flex;
    justify-content: center;
    z-index: 30;
  }}
  .subtitle-pill {{
    background: #ffffff;
    color: #0b0f19;
    font-size: 32px;
    font-weight: 900;
    line-height: 1.3;
    padding: 16px 28px;
    border-radius: 22px;
    text-align: center;
    box-shadow: 0 14px 36px rgba(0,0,0,0.65);
    max-width: 640px;
  }}
  .subtitle-pill .hl {{
    color: #ef233c;
  }}
</style>
</head>
<body>
<div class="stage" id="stage">
  <div class="halftone"></div>
  <div class="grid-floor" id="gridFloor"></div>
  <div class="progress-bar-row" id="progressRow"></div>
  <div class="top-header">
    <div class="brand-pill">🎓 ראש-שקט • מהדורת שבוע {week_num}</div>
    <div class="live-badge" id="sceneTag">עדכון חי</div>
  </div>
  <div class="scene-body" id="sceneBody"></div>
  <div class="subtitle-wrap">
    <div class="subtitle-pill" id="subtitlePill"></div>
  </div>
</div>

<script>
const SCENES = {scenes_json};

function buildProgress() {{
  const row = document.getElementById('progressRow');
  row.innerHTML = SCENES.map((_, i) => `<div class="seg"><div class="seg-fill" id="seg_${{i}}"></div></div>`).join('');
}}
buildProgress();

function easeOutCubic(x) {{
  return 1 - Math.pow(1 - Math.max(0, Math.min(1, x)), 3);
}}

window.renderAt = function(t) {{
  let acc = 0;
  let activeIdx = SCENES.length - 1;
  let localT = 0;
  for (let i = 0; i < SCENES.length; i++) {{
    const d = SCENES[i].duration;
    const fill = document.getElementById('seg_' + i);
    if (t >= acc + d) {{
      fill.style.width = '100%';
    }} else if (t >= acc) {{
      activeIdx = i;
      localT = t - acc;
      fill.style.width = Math.min(100, (localT / d) * 100) + '%';
    }} else {{
      fill.style.width = '0%';
    }}
    acc += d;
  }}

  const scene = SCENES[activeIdx];
  document.getElementById('sceneTag').textContent = scene.badge || 'עדכון';
  document.getElementById('stage').style.background = scene.bg || 'radial-gradient(circle at 50% 22%, #172554 0%, #070b19 72%)';
  document.getElementById('gridFloor').style.backgroundPosition = `0px ${{(t * 45) % 48}}px`;

  const p = easeOutCubic(Math.min(1, localT / 0.55));
  const yOffset = (1 - p) * 28;
  const body = document.getElementById('sceneBody');

  let cardsHtml = '';
  if (scene.cards && scene.cards.length) {{
    cardsHtml = '<div class="cards-stack">' + scene.cards.map((c, idx) => {{
      const cp = easeOutCubic(Math.max(0, Math.min(1, (localT - 0.15 - idx * 0.22) / 0.45)));
      const cy = (1 - cp) * 24;
      return `<div class="item-card" style="opacity:${{cp}}; transform: translateY(${{cy}}px);">
        <div class="item-num ${{c.numClass || 'num-purple'}}">${{c.icon || '•'}}</div>
        <div>
          <div class="item-text-main">${{c.title || ''}}</div>
          ${{c.sub ? `<div class="item-text-sub">${{c.sub}}</div>` : ''}}
        </div>
      </div>`;
    }}).join('') + '</div>';
  }}

  let splitHtml = '';
  if (scene.split) {{
    const sp = easeOutCubic(Math.max(0, Math.min(1, (localT - 0.35) / 0.45)));
    splitHtml = `<div class="split-box" style="opacity:${{sp}}; transform: scale(${{0.92 + 0.08 * sp}});">
      <div class="split-col split-bad">
        <div style="font-size:32px; margin-bottom:6px;">🛑</div>
        <div style="font-size:24px; font-weight:900; color:#fecdd3;">${{scene.split.leftTitle}}</div>
        <div style="font-size:19px; font-weight:600; color:#fda4af; margin-top:4px;">${{scene.split.leftSub}}</div>
      </div>
      <div class="split-col split-good">
        <div style="font-size:32px; margin-bottom:6px;">💡</div>
        <div style="font-size:24px; font-weight:900; color:#a7f3d0;">${{scene.split.rightTitle}}</div>
        <div style="font-size:19px; font-weight:600; color:#6ee7b7; margin-top:4px;">${{scene.split.rightSub}}</div>
      </div>
    </div>`;
  }}

  body.innerHTML = `
    ${{scene.giantNum ? `<div class="giant-num" style="opacity:${{p * 0.9}}; transform: scale(${{0.85 + 0.15 * p}});">${{scene.giantNum}}</div>` : ''}}
    <div class="hero-card" style="opacity:${{p}}; transform: translateY(${{yOffset}}px); border-color: ${{scene.borderColor || 'rgba(255,255,255,0.22)'}};">
      <div class="course-tag ${{scene.tagClass || 'tag-news'}}">${{scene.courseTag || ''}}</div>
      <div class="scene-title">${{scene.title || ''}}</div>
      ${{cardsHtml}}
      ${{splitHtml}}
    </div>
  `;

  const caps = scene.captions && scene.captions.length ? scene.captions : ['ראש-שקט'];
  const capIdx = Math.min(caps.length - 1, Math.floor((localT / scene.duration) * caps.length));
  document.getElementById('subtitlePill').innerHTML = caps[capIdx];
}};
</script>
</body>
</html>
"""


def main():
    args = sys.argv[1:]
    week_arg = next((int(a) for a in args if a.isdigit()), None)
    week_num = week_arg if week_arg is not None else get_current_academic_week()
    force = "--force" in args
    dry_run = "--dry-run" in args
    no_upload = "--no-upload" in args

    print(f"[{datetime.datetime.now().isoformat(timespec='seconds')}] Starting weekly news check for week {week_num}...", flush=True)
    if week_num <= 0:
        print("SKIP: Semester has not started yet.", flush=True)
        return

    # 1. Check if edition already exists in cloud (skip unless --force)
    if not force:
        try:
            with urllib.request.urlopen(f"{API_BASE}/weekly-news", timeout=20) as resp:
                news_data = json.loads(resp.read().decode("utf-8"))
                editions = news_data.get("editions", {})
                if str(week_num) in editions:
                    print(f"SKIP: Edition for week {week_num} already exists ({editions[str(week_num)].get('videoUrl')}). Use --force to regenerate.", flush=True)
                    return
        except Exception as exc:
            print(f"WARN: Could not check /weekly-news ({exc}), continuing...", flush=True)

    # 2. Fetch live summaries for this week
    with urllib.request.urlopen(f"{API_BASE}/summaries", timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    items = data.get("summaries", data) if isinstance(data, dict) else data
    week_summaries = [x for x in items if x.get("weekNum") == week_num]
    if not week_summaries:
        print(f"SKIP: No summaries uploaded yet for week {week_num} (e.g. vacation week).", flush=True)
        return

    keys = load_env_file(TWIN_DIR / "keys.env")
    tg_env = load_env_file(TELEGRAM_ENV)
    ids = load_env_file(TWIN_DIR / "ids.env")

    eleven_key = os.environ.get("ELEVENLABS_API_KEY") or keys.get("ELEVENLABS_API_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY") or keys.get("GEMINI_API_KEY") or tg_env.get("GEMINI_API_KEY")
    voice_id = ids.get("ELEVEN_VOICE_ID", "IXZoL6GLiwH62df6VBtq")
    model_id = ids.get("ELEVEN_MODEL", "eleven_v4")

    if not eleven_key or not gemini_key:
        raise RuntimeError("Missing ELEVENLABS_API_KEY or GEMINI_API_KEY")

    week_tasks = extract_week_tasks_from_html(week_num)
    print(f"Found {len(week_summaries)} summaries and {len(week_tasks)} tasks for week {week_num}. Generating script with Gemini...", flush=True)
    scenes_spec = generate_scenes_with_gemini(week_num, week_summaries, week_tasks, gemini_key)
    print(f"Generated {len(scenes_spec)} scenes.", flush=True)

    if dry_run:
        print(json.dumps(scenes_spec, ensure_ascii=False, indent=2))
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = OUT_DIR / f"roshaket_week{week_num}_whatsapp_news.mp4"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        audio_files = []
        for idx, sc in enumerate(scenes_spec):
            mp3_path = tmp_path / f"sc_{idx:02d}.mp3"
            dur = synthesize_elevenlabs(sc["narration"], mp3_path, eleven_key, voice_id, model_id)
            sc["duration"] = dur + 0.35
            padded_mp3 = tmp_path / f"sc_{idx:02d}_pad.mp3"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(mp3_path),
                    "-af", "apad=pad_dur=0.35",
                    "-t", f"{sc['duration']:.3f}",
                    "-c:a", "libmp3lame", "-b:a", "128k",
                    str(padded_mp3),
                ],
                check=True,
                capture_output=True,
            )
            audio_files.append(padded_mp3)
            print(f"Scene {idx} ({sc.get('id')}): {sc['duration']:.2f}s", flush=True)

        concat_txt = tmp_path / "audio_concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in audio_files),
            encoding="utf-8",
        )
        voice_track = tmp_path / "voice_all.mp3"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "libmp3lame", "-b:a", "128k", str(voice_track)],
            check=True,
            capture_output=True,
        )

        total_dur = sum(s["duration"] for s in scenes_spec)
        mixed_audio = tmp_path / "audio_mixed.aac"
        if AMBIENT_PATH.exists():
            fade_start = max(0.5, total_dur - 2.0)
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", str(voice_track),
                    "-stream_loop", "-1", "-i", str(AMBIENT_PATH),
                    "-filter_complex",
                    f"[1:a]volume=0.07,afade=t=out:st={fade_start:.2f}:d=2.0[bg];[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                    "-map", "[aout]", "-c:a", "aac", "-b:a", "128k",
                    str(mixed_audio),
                ],
                check=True,
                capture_output=True,
            )
        else:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(voice_track), "-c:a", "aac", "-b:a", "128k", str(mixed_audio)],
                check=True,
                capture_output=True,
            )

        html_file = tmp_path / "composition.html"
        html_file.write_text(build_html(scenes_spec, week_num), encoding="utf-8")

        fps = 24
        total_frames = int(round(total_dur * fps))
        silent_mp4 = tmp_path / "video_silent.mp4"

        ff_proc = subprocess.Popen(
            [
                "ffmpeg", "-y",
                "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
                "-c:v", "libx264", "-preset", "medium", "-crf", "22",
                "-pix_fmt", "yuv420p", "-r", str(fps),
                str(silent_mp4),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 720, "height": 1280}, device_scale_factor=1)
            page.goto(html_file.as_uri(), wait_until="domcontentloaded")
            page.wait_for_timeout(800)
            for f_idx in range(total_frames):
                t = f_idx / fps
                page.evaluate(f"window.renderAt({t:.4f})")
                png_bytes = page.screenshot(type="png")
                ff_proc.stdin.write(png_bytes)
                if f_idx % 120 == 0:
                    print(f"Rendered {f_idx}/{total_frames} frames...", flush=True)
            browser.close()

        ff_proc.stdin.close()
        ret = ff_proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg video encode failed with exit code {ret}")

        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(silent_mp4),
                "-i", str(mixed_audio),
                "-c:v", "copy", "-c:a", "copy",
                "-movflags", "+faststart",
                "-shortest",
                str(out_mp4),
            ],
            check=True,
            capture_output=True,
        )
        print(f"DONE: {out_mp4} ({total_dur:.2f}s)", flush=True)

    # Save ready-to-paste WhatsApp message
    wa_msg = (
        f"🎓 *מהדורת שבוע {week_num} בראש-שקט כבר באוויר!*\n"
        f"סיכומי השיעורים, המשימות והדדליינים של השבוע – בדקה אחת:\n"
        f"🎬 https://roshaket.web.app/news.html?w={week_num}"
    )
    (OUT_DIR / f"roshaket_week{week_num}_whatsapp_msg.txt").write_text(wa_msg, encoding="utf-8")

    if not no_upload:
        import requests
        dur_label = f"{int(total_dur // 60)}:{int(total_dur % 60):02d} דק'"
        upload_url = f"{API_BASE}/upload-weekly-news"
        with open(out_mp4, "rb") as vf:
            resp = requests.post(
                upload_url,
                data={
                    "weekNum": str(week_num),
                    "title": f"מהדורת שבוע {week_num}",
                    "duration": dur_label,
                    "adminEmail": "saritofer.k@gmail.com",
                },
                files={"file": (out_mp4.name, vf, "video/mp4")},
                timeout=120,
            )
        if resp.ok:
            print(f"CLOUD_UPLOAD_OK: {resp.json().get('edition', {}).get('videoUrl')}", flush=True)
        else:
            print(f"CLOUD_UPLOAD_WARN: {resp.status_code} {resp.text[:200]}", flush=True)


if __name__ == "__main__":
    main()
