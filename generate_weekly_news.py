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
AMBIENT_PATH = Path(r"C:\Users\User\Desktop\D-Dialog\roshaket\podcast-service\ambient_soft_bg.wav")
DEFAULT_SUMMARIES_URL = "https://roshaket-podcast-engine-914327372720.europe-west1.run.app/summaries"
OUT_DIR = Path(r"C:\Users\User\Desktop\D-Dialog\roshaket\סרטוני הדרכה")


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


def build_html(scenes: list[dict]) -> str:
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
    <div class="brand-pill">🎓 ראש-שקט • מהדורת שבוע 7</div>
    <div class="live-badge" id="sceneTag">עדכון חי</div>
  </div>
  <div class="scene-body" id="sceneBody"></div>
  <div class="subtitle-wrap">
    <div class="subtitle-pill" id="subtitlePill"></div>
  </div>
</div>

<script>
const SCENES = {scenes_json};
const TOTAL_DUR = SCENES.reduce((a, s) => a + s.duration, 0);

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
  document.getElementById('sceneTag').textContent = scene.badge;
  document.getElementById('stage').style.background = scene.bg;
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
        <div class="item-num ${{c.numClass || 'num-purple'}}">${{c.icon}}</div>
        <div>
          <div class="item-text-main">${{c.title}}</div>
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
      <div class="course-tag ${{scene.tagClass}}">${{scene.courseTag}}</div>
      <div class="scene-title">${{scene.title}}</div>
      ${{cardsHtml}}
      ${{splitHtml}}
    </div>
  `;

  // Subtitles: switch mid-scene if 2 captions provided
  const caps = scene.captions;
  const capIdx = Math.min(caps.length - 1, Math.floor((localT / scene.duration) * caps.length));
  document.getElementById('subtitlePill').innerHTML = caps[capIdx];
}};
</script>
</body>
</html>
"""


def main():
    week_num = 7
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        week_num = int(sys.argv[1])

    keys = load_env_file(TWIN_DIR / "keys.env")
    ids = load_env_file(TWIN_DIR / "ids.env")
    eleven_key = keys.get("ELEVENLABS_API_KEY")
    voice_id = ids.get("ELEVEN_VOICE_ID", "IXZoL6GLiwH62df6VBtq")
    model_id = ids.get("ELEVEN_MODEL", "eleven_v4")
    if not eleven_key:
        raise RuntimeError("Missing ELEVENLABS_API_KEY in twin/keys.env")

    # Fetch live summaries from Roshaket backend
    scratch_summaries = Path(r"C:\Users\User\.gemini\antigravity\brain\a0cd8cc3-7988-45f9-bfda-a837361de074\scratch\summaries.json")
    if scratch_summaries.exists():
        data = json.loads(scratch_summaries.read_text(encoding="utf-8"))
    else:
        with urllib.request.urlopen(DEFAULT_SUMMARIES_URL, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))

    items = data.get("summaries", data) if isinstance(data, dict) else data
    week_items = {x.get("courseKey"): x for x in items if x.get("weekNum") == week_num}
    if "mor" not in week_items or "wassel" not in week_items:
        raise RuntimeError(f"Expected both mor and wassel summaries for week {week_num}, found: {list(week_items.keys())}")

    # Build scenes grounded in the live Week 7 summaries & Moodle deadlines
    scenes_spec = [
        {
            "id": "intro",
            "badge": "חדשות ראש-שקט",
            "bg": "radial-gradient(circle at 50% 25%, #31102f 0%, #070b19 72%)",
            "borderColor": "rgba(239, 35, 60, 0.6)",
            "giantNum": "7",
            "tagClass": "tag-news",
            "courseTag": "🚀 מהדורת שבוע 7",
            "title": "שני סיכומי השיעורים כבר באוויר!",
            "cards": [
                {"icon": "🟣", "numClass": "num-purple", "title": 'הערכת תוכניות – ד"ר ישי מור', "sub": "מפות מושגים, מודלים ומטלת חנוכה"},
                {"icon": "🔵", "numClass": "num-cyan", "title": 'פיתוח חדשנות – ד"ר חאנין ואסל', "sub": "התנגדויות לשינוי + סטטוס תלקיט"},
            ],
            "narration": "היי חברים, עדכון קצר מרוֹ-שקט: שני סיכומי השיעורים של שבוע שבע כבר עלו לאפליקציה!",
            "captions": [
                'סיכומי <span class="hl">שבוע 7</span> כבר עלו לראש-שקט!',
                'הערכת תוכניות ו<span class="hl">פיתוח חדשנות</span> ב-50 שניות',
            ],
        },
        {
            "id": "mor_concepts",
            "badge": "הערכת תוכניות • שבוע 7",
            "bg": "radial-gradient(circle at 50% 20%, #1e1b4b 0%, #070b19 75%)",
            "borderColor": "rgba(129, 140, 248, 0.55)",
            "tagClass": "tag-mor",
            "courseTag": '🟣 הערכת תוכניות – ד"ר ישי מור',
            "title": "זיקוק תוכנית ההערכה",
            "cards": [
                {"icon": "1", "numClass": "num-purple", "title": "מודל לוגי ⬅ CIPP", "sub": "הקשר, תשומות, תהליך (כל האקוסיסטם) ותוצאות"},
                {"icon": "2", "numClass": "num-purple", "title": "מפת אמפתיה + יעדי SMART", "sub": "יעדים ריאליים לטווח הפרויקט (למשל 4 מתוך 6)"},
                {"icon": "3", "numClass": "num-purple", "title": "שימוש ביקורתי ב-AI", "sub": "כלי עזר לחשיבה — לא מחליף הבנה"},
            ],
            "narration": "בקורס הערכת תוכניות של דוקטור ישי מור חיברנו בין המודל הלוגי, מודל סי איי פי פי ומפת אמפתיה, ולמדנו לקבוע יעדים ריאליים ומדידים לטווח הפרויקט.",
            "captions": [
                'חיבור מודל לוגי ל-<span class="hl">CIPP</span> ומפת אמפתיה',
                'קביעת <span class="hl">יעדים ריאליים</span> לטווח הפרויקט',
            ],
        },
        {
            "id": "mor_task",
            "badge": "דדליין חנוכה!",
            "bg": "radial-gradient(circle at 50% 20%, #2e1065 0%, #070b19 75%)",
            "borderColor": "rgba(239, 35, 60, 0.65)",
            "tagClass": "tag-mor",
            "courseTag": "🎯 מטלת Workshop במודל",
            "title": "טיוטה ראשונה + הערכת עמיתים",
            "cards": [
                {"icon": "א", "numClass": "num-red", "title": "הגשת טיוטה: עד 06.12 (10:39)", "sub": "למה ומה מודדים, כלי הערכה ובעלי עניין"},
                {"icon": "ב", "numClass": "num-purple", "title": "משוב עמיתים: 07.12 – 13.12", "sub": "שיבוץ אוטומטי במודל למשוב הדדי"},
            ],
            "narration": "שימו לב למטלת הוורקשופ במודל לשבוע חנוכה: עד יום ראשון, שישי בדצמבר בעשר שלושים ותשע, מגישים טיוטה ראשונה לתוכנית ההערכה, ומהשביעי עד השלושה עשר בדצמבר נותנים משוב עמיתים.",
            "captions": [
                'הגשת טיוטה ראשונה עד <span class="hl">06.12</span> (10:39)',
                'הערכת עמיתים אוטומטית: <span class="hl">07.12 – 13.12</span>',
            ],
        },
        {
            "id": "wassel_concepts",
            "badge": "פיתוח חדשנות • שבוע 7",
            "bg": "radial-gradient(circle at 50% 20%, #0c4a6e 0%, #070b19 75%)",
            "borderColor": "rgba(56, 189, 248, 0.55)",
            "tagClass": "tag-wassel",
            "courseTag": '🔵 פיתוח חדשנות – ד"ר חאנין ואסל',
            "title": "התנגדויות לשינוי חינוכי",
            "cards": [
                {"icon": "1", "numClass": "num-cyan", "title": "אידיאולוגית | רגשית | מיומנותית", "sub": "אמונות, פחד מכישלון, או חוסר משאבים וזמן"},
            ],
            "split": {
                "leftTitle": "התנגדות",
                "leftSub": "מטרה: לעצור את היוזמה",
                "rightTitle": "ביקורת בונה",
                "rightSub": "מטרה: לשפר ולקדם",
            },
            "narration": "בקורס פיתוח חדשנות אצל דוקטור חאנין וָאסֶל צללנו לשלושה סוגי התנגדויות לשינוי: אידיאולוגית, רגשית ומיומנותית. ולמדנו להבחין בין התנגדות שמנסה לעצור, לבין ביקורת בונה שמקדמת.",
            "captions": [
                '3 סוגי התנגדות: אידיאולוגית, <span class="hl">רגשית</span> ומיומנותית',
                'התנגדות עוצרת ≠ <span class="hl">ביקורת בונה</span> מקדמת',
            ],
        },
        {
            "id": "wassel_task",
            "badge": "הרגעה + תלקיט",
            "bg": "radial-gradient(circle at 50% 20%, #064e3b 0%, #070b19 75%)",
            "borderColor": "rgba(16, 185, 129, 0.6)",
            "tagClass": "tag-wassel",
            "courseTag": "✅ סטטוס מטלות ואסל",
            "title": "אין מטלה חדשה השבוע!",
            "cards": [
                {"icon": "✓", "numClass": "num-green", "title": "שבוע רגוע בפיתוח חדשנות", "sub": "חומר השיעור מזוקק אצלכם בראש-שקט"},
                {"icon": "📁", "numClass": "num-cyan", "title": "הבהרה לתלקיט (חלק 2):", "sub": 'אפשר לנתח מוסד אחד או רשת חינוכית (כמו מופ"ת)'},
            ],
            "narration": "וחדשות טובות: אצל חאנין וָאסֶל אין מטלה חדשה להגשה השבוע. בתלקיט, אפשר לנתח מוסד אחד או רשת חינוכית שלמה.",
            "captions": [
                '<span class="hl">אין מטלה חדשה</span> להגשה השבוע אצל ואסל!',
                'טיפ לתלקיט: מוסד אחד או <span class="hl">רשת חינוכית</span>',
            ],
        },
        {
            "id": "outro",
            "badge": "roshaket.web.app",
            "bg": "radial-gradient(circle at 50% 30%, #1e1b4b 0%, #070b19 72%)",
            "borderColor": "rgba(56, 189, 248, 0.65)",
            "tagClass": "tag-news",
            "courseTag": "🎓 הכל מסודר במקום אחד",
            "title": "כנסו עכשיו לראש-שקט",
            "cards": [
                {"icon": "🔗", "numClass": "num-purple", "title": "roshaket.web.app", "sub": "סיכומי השיעור, המושגים, התאריכים והקישורים"},
            ],
            "narration": "כל הסיכומים, המושגים והקישורים מחכים לכם עכשיו ברוֹ-שקט.",
            "captions": [
                'הכל מחכה עכשיו ב-<span class="hl">roshaket.web.app</span>',
            ],
        },
    ]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = OUT_DIR / f"roshaket_week{week_num}_whatsapp_news.mp4"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        audio_files = []
        for idx, sc in enumerate(scenes_spec):
            mp3_path = tmp_path / f"sc_{idx:02d}.mp3"
            dur = synthesize_elevenlabs(sc["narration"], mp3_path, eleven_key, voice_id, model_id)
            sc["duration"] = dur + 0.35  # short breathing pause per scene
            padded_mp3 = tmp_path / f"sc_{idx:02d}_pad.mp3"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(mp3_path),
                    "-af", f"apad=pad_dur=0.35",
                    "-t", f"{sc['duration']:.3f}",
                    "-c:a", "libmp3lame", "-b:a", "128k",
                    str(padded_mp3),
                ],
                check=True,
                capture_output=True,
            )
            audio_files.append(padded_mp3)
            print(f"Scene {idx} ({sc['id']}): {sc['duration']:.2f}s")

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
        html_file.write_text(build_html(scenes_spec), encoding="utf-8")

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
        print(f"DONE: {out_mp4} ({total_dur:.2f}s)")

    if "--no-upload" not in sys.argv:
        try:
            import requests
            dur_label = f"{int(total_dur // 60)}:{int(total_dur % 60):02d} דק'"
            upload_url = "https://roshaket-podcast-engine-914327372720.europe-west1.run.app/upload-weekly-news"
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
                print(f"CLOUD_UPLOAD_OK: {resp.json().get('edition', {}).get('videoUrl')}")
            else:
                print(f"CLOUD_UPLOAD_WARN: {resp.status_code} {resp.text[:200]}")
        except Exception as exc:
            print(f"CLOUD_UPLOAD_ERR: {exc}")


if __name__ == "__main__":
    main()
