
import os
import json
import random
import requests
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
API_KEY = os.environ["GEMINI_API_KEY"]
CHANNEL = "@Zenoxer_yt"
CHANNEL_LINK = "https://t.me/Zenoxer_yt"
MODEL = "gemini-2.5-flash"

HISTORY = Path("posted_history.json")

CATEGORIES = [
    "پرامپت سرگرم‌کننده برای ChatGPT و Gemini",
    "ترفند مخفی اندروید و آیفون",
    "معرفی ابزار و اپلیکیشن رایگان موبایل",
    "امنیت دیجیتال و حریم خصوصی",
    "آزمایش جالب و بی‌خطر با گوشی",
    "پرامپت تصویری خلاقانه",
    "دانستنی جذاب تکنولوژی موبایل"
]

def load_history():
    if HISTORY.exists():
        return json.loads(HISTORY.read_text(encoding="utf-8"))
    return []

def generate_post():
    history = load_history()
    category = random.choice(CATEGORIES)

    prompt = f"""
تو نویسنده حرفه‌ای یک کانال فارسی تکنولوژی موبایل هستی.

یک پست جدید و جذاب درباره این موضوع تولید کن:
{category}

عنوان و متن باید:
- فارسی روان و طبیعی باشند.
- از ایموجی‌های جذاب و مرتبط استفاده کنند.
- کاربردی، سرگرم‌کننده و قابل فهم باشند.
- پاراگراف‌های کوتاه و منظم داشته باشند.
- در صورت نیاز پرامپت کامل و قابل کپی ارائه کنند.
- اطلاعات فنی و امنیتی ساختگی نداشته باشند.
- موضوعات قبلی را تکرار نکنند.
- در آموزش‌ها مراحل را دقیق توضیح بدهند.
- در معرفی ابزارها، رایگان بودن را بدون اطمینان ادعا نکنند.
- تبلیغ و دعوت به عضویت نداشته باشند.

موضوعات قبلی:
{json.dumps(history[-40:], ensure_ascii=False)}

قانون مهم:
در انتهای پست فقط لینک زیر را قرار بده:
{CHANNEL_LINK}

بعد از لینک هیچ متنی ننویس.
فقط پست نهایی را خروجی بده.
"""

    response = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        headers={"x-goog-api-key": API_KEY},
        json={
            "system_instruction": {
                "parts": [{"text": "تو یک تولیدکننده محتوای حرفه‌ای فارسی هستی."}]
            },
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "temperature": 0.9,
                "maxOutputTokens": 1800
            }
        },
        timeout=90
    )

    response.raise_for_status()
    data = response.json()
    post = data["candidates"][0]["content"]["parts"][0]["text"].strip()

    post = post.replace(CHANNEL_LINK, "").strip()
    post += "\n\n" + CHANNEL_LINK

    return post

def publish(post):
    response = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={
            "chat_id": CHANNEL,
            "text": post,
            "disable_web_page_preview": True
        },
        timeout=45
    )

    response.raise_for_status()

    if not response.json().get("ok"):
        raise RuntimeError(response.text)

def main():
    post = generate_post()
    publish(post)

    history = load_history()
    title = post.splitlines()[0][:150]
    history.append(title)

    HISTORY.write_text(
        json.dumps(history[-100:], ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("Successfully published!")

if __name__ == "__main__":
    main()
