#!/usr/bin/env python3
"""
NV Capital — Telegram Forex Signal Bot
Har soatda avtomatik signal + rasm yuboradi
"""

import asyncio
import logging
import random
from datetime import datetime
from io import BytesIO

import anthropic
from PIL import Image, ImageDraw, ImageFont
from telegram import Bot
from telegram.constants import ParseMode

# ============================================================
#  SOZLAMALAR — shu yerga o'z ma'lumotlaringizni kiriting
# ============================================================
TELEGRAM_BOT_TOKEN = "8954815270:AAGeSJWcWzjC9hmIaqAe-vdkpt9NKgjGXqY"       # @BotFather dan olinadi
TELEGRAM_CHANNEL_ID = "@nvcapital_fx"       # Kanal username
ANTHROPIC_API_KEY = "gen-lang-client-0815568298"    # api.anthropic.com dan olinadi
SIGNAL_INTERVAL_HOURS = 1                   # Har necha soatda signal
# ============================================================

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(message)s")
log = logging.getLogger(__name__)

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF", "AUD/USD", "XAU/USD", "EUR/GBP"]

COLORS = {
    "bg":      (26, 21, 48),
    "panel":   (38, 33, 92),
    "purple":  (83, 74, 183),
    "light":   (206, 203, 246),
    "muted":   (127, 119, 221),
    "gold":    (239, 159, 39),
    "white":   (255, 255, 255),
    "green":   (29, 158, 117),
    "red":     (226, 75, 74),
    "gray":    (136, 135, 128),
}


def get_signal_from_claude(pair: str) -> dict:
    """Claude AI dan signal olish"""
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    prompt = f"""Sen professional forex analitigisin. {pair} juftligi uchun hozirgi bozor vaziyatiga asoslanib signal ber.

Faqat JSON formatida javob ber, boshqa hech narsa yozma:
{{
  "pair": "{pair}",
  "direction": "BUY yoki SELL",
  "entry": "kirish narxi (masalan 1.0842)",
  "stop_loss": "stop loss narxi",
  "take_profit1": "birinchi TP",
  "take_profit2": "ikkinchi TP",
  "risk": "1% yoki 2%",
  "timeframe": "M15, H1, H4 yoki D1",
  "analysis": "qisqa tahlil o'zbek tilida, 1-2 jumlada",
  "confidence": "50 dan 95 gacha son"
}}"""

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}]
    )

    import json, re
    text = response.content[0].text
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        return json.loads(match.group())
    raise ValueError("Claude JSON qaytarmadi")


def create_signal_image(signal: dict) -> BytesIO:
    """Signal rasmi yaratish"""
    W, H = 1080, 1080
    img = Image.new("RGB", (W, H), COLORS["bg"])
    draw = ImageDraw.Draw(img)

    # Fonts
    try:
        f_serif_big  = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 80)
        f_serif_med  = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 48)
        f_bold       = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 38)
        f_med        = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
        f_small      = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
        f_tiny       = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except:
        f_serif_big = f_serif_med = f_bold = f_med = f_small = f_tiny = ImageFont.load_default()

    is_buy = signal.get("direction", "BUY").upper() == "BUY"
    dir_color = COLORS["green"] if is_buy else COLORS["red"]

    # === HEADER ===
    draw.rectangle([0, 0, W, 160], fill=COLORS["panel"])
    draw.text((60, 55), "NV", font=f_serif_med, fill=COLORS["light"])
    draw.text((160, 70), "CAPITAL", font=f_bold, fill=COLORS["muted"])
    draw.rectangle([310, 70, 312, 115], fill=COLORS["purple"])
    draw.text((330, 72), "FOREX SIGNAL", font=f_med, fill=COLORS["gray"])

    # Signal raqami
    sig_num = random.randint(40, 99)
    draw.text((W - 60, 90), f"#{sig_num}", font=f_med, fill=COLORS["gold"], anchor="rm")

    # === PAIR + DIRECTION ===
    draw.text((60, 210), signal["pair"], font=f_serif_big, fill=COLORS["white"])

    dir_text = f"● {signal.get('direction','BUY')}"
    draw.text((W - 60, 230), dir_text, font=f_bold, fill=dir_color, anchor="rm")

    # Timeframe badge
    tf = signal.get("timeframe", "H1")
    draw.rectangle([60, 300, 60 + len(tf)*22 + 30, 346], fill=COLORS["panel"])
    draw.text((75, 308), tf, font=f_med, fill=COLORS["muted"])

    # === DIVIDER ===
    draw.rectangle([60, 370, W - 60, 372], fill=COLORS["purple"])

    # === PRICE INFO ===
    def price_block(x, y, label, value, color):
        draw.text((x, y), label, font=f_small, fill=COLORS["gray"])
        draw.text((x, y + 38), value, font=f_bold, fill=color)

    price_block(60,  420, "Kirish",       signal.get("entry", "—"),       COLORS["light"])
    price_block(380, 420, "Stop Loss",    signal.get("stop_loss", "—"),   COLORS["red"])
    price_block(700, 420, "Take Profit 1", signal.get("take_profit1", "—"), COLORS["green"])
    price_block(700, 530, "Take Profit 2", signal.get("take_profit2", "—"), COLORS["green"])

    # Risk
    price_block(60, 530, "Risk", signal.get("risk", "1%"), COLORS["gold"])

    # === CONFIDENCE BAR ===
    conf = int(signal.get("confidence", 75))
    draw.rectangle([60, 640, W - 60, 648], fill=COLORS["panel"])
    bar_w = int((W - 120) * conf / 100)
    bar_color = COLORS["green"] if conf >= 70 else COLORS["gold"]
    draw.rectangle([60, 640, 60 + bar_w, 648], fill=bar_color)
    draw.text((60, 658), f"Ishonch darajasi: {conf}%", font=f_tiny, fill=COLORS["gray"])

    # === ANALYSIS ===
    draw.rectangle([60, 700, W - 60, 702], fill=COLORS["purple"])
    draw.text((60, 720), "Tahlil:", font=f_small, fill=COLORS["muted"])

    analysis = signal.get("analysis", "")
    words = analysis.split()
    lines, line = [], []
    for w in words:
        line.append(w)
        if len(" ".join(line)) > 52:
            lines.append(" ".join(line[:-1]))
            line = [w]
    if line:
        lines.append(" ".join(line))

    for i, ln in enumerate(lines[:3]):
        draw.text((60, 760 + i * 38), ln, font=f_small, fill=COLORS["light"])

    # === FOOTER ===
    draw.rectangle([0, H - 120, W, H], fill=COLORS["panel"])
    now = datetime.now().strftime("%d.%m.%Y  %H:%M")
    draw.text((60, H - 85), now, font=f_small, fill=COLORS["gray"])
    draw.text((W - 60, H - 85), "@nvcapital_fx", font=f_med, fill=COLORS["gold"], anchor="rm")

    # Gold accent line
    draw.rectangle([60, H - 125, 160, H - 121], fill=COLORS["gold"])

    buf = BytesIO()
    img.save(buf, "JPEG", quality=95)
    buf.seek(0)
    return buf


def format_signal_text(signal: dict) -> str:
    """Telegram xabar matni"""
    is_buy = signal.get("direction", "BUY").upper() == "BUY"
    emoji = "🟢" if is_buy else "🔴"
    arrow = "📈" if is_buy else "📉"

    return f"""{arrow} *NV CAPITAL — FOREX SIGNAL*

💱 *{signal['pair']}*  |  {emoji} *{signal.get('direction','BUY')}*

┌─────────────────────
│ 🎯 Kirish:         `{signal.get('entry','—')}`
│ 🛑 Stop Loss:      `{signal.get('stop_loss','—')}`
│ ✅ Take Profit 1:  `{signal.get('take_profit1','—')}`
│ ✅ Take Profit 2:  `{signal.get('take_profit2','—')}`
└─────────────────────

⏱ Vaqt oralig'i: *{signal.get('timeframe','H1')}*
⚡️ Risk: *{signal.get('risk','1%')}*

📊 *Tahlil:*
_{signal.get('analysis','')}_

📡 @nvcapital_fx | NV Capital"""


async def send_signal(bot: Bot):
    """Signal yaratib kanalga yuborish"""
    pair = random.choice(PAIRS)
    log.info(f"Signal yaratilmoqda: {pair}")

    try:
        signal = get_signal_from_claude(pair)
        image_buf = create_signal_image(signal)
        caption = format_signal_text(signal)

        await bot.send_photo(
            chat_id=TELEGRAM_CHANNEL_ID,
            photo=image_buf,
            caption=caption,
            parse_mode=ParseMode.MARKDOWN,
        )
        log.info(f"Signal yuborildi: {pair} {signal.get('direction')}")

    except Exception as e:
        log.error(f"Xato: {e}")


async def main():
    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    me = await bot.get_me()
    log.info(f"Bot ishga tushdi: @{me.username}")

    while True:
        await send_signal(bot)
        log.info(f"Keyingi signal {SIGNAL_INTERVAL_HOURS} soatdan keyin...")
        await asyncio.sleep(SIGNAL_INTERVAL_HOURS * 3600)


if __name__ == "__main__":
    asyncio.run(main())
