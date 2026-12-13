
import os
import json
import random
import requests
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
API_KEY = os.environ["GROQ_API_KEY"]

CHANNEL = "@Zenoxer_yt"
CHANNEL_LINK = "https://t.me/Zenoxer_yt"

# مدل جدید و فعال Groq
MODEL = "openai/gpt-oss-120b"

HISTORY = Path("posted_history.json")

CATEGORIES = [
    "پرامپت سرگرم‌کننده برای ChatGPT و Gemini",
    "ترفند کاربردی اندروید و آیفون",
    "معرفی ابزار و اپلیکیشن موبایل",
    "امنیت دیجیتال و حریم خصوصی",
    "آزمایش جالب و بی‌خطر با گوشی",
    "پرامپت تصویری خلاقانه",
    "دانستنی جذاب تکنولوژی موبایل"
]


def load_history():
    if HISTORY.exists():
        try:
            return json.loads(HISTORY.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []


def generate_post():
    history = load_history()
    category = random.choice(CATEGORIES)

    prompt = f"""
یک پست حرفه‌ای و جذاب فارسی برای کانال تلگرامی تکنولوژی تولید کن.

موضوع: {category}

قوانین:
- عنوان جذاب و کنجکاوکننده داشته باش.
- از ایموجی‌های مرتبط و به‌اندازه استفاده کن.
- متن کاربردی، دقیق و قابل فهم باشد.
- پاراگراف‌ها کوتاه و منظم باشند.
- اگر پرامپت می‌دهی، کامل و قابل کپی باشد.
- مراحل آموزش را دقیق بنویس.
- اطلاعات فنی، قابلیت‌ها و آمار را جعل نکن.
- درباره رایگان بودن ابزارها بدون اطمینان ادعا نکن.
- موضوعات قبلی را تکرار نکن.
- تبلیغ یا دعوت به عضویت ننویس.

موضوعات قبلی:
{json.dumps(history[-40:], ensure_ascii=False)}

در پایان فقط این لینک را در یک خط جداگانه قرار بده:
{CHANNEL_LINK}

هیچ متنی بعد از لینک ننویس.
فقط متن نهایی پست را برگردان.
"""

    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": "تو نویسنده حرفه‌ای محتوای فارسی تکنولوژی موبایل هستی."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.8,
            "max_completion_tokens": 1800
        },
        timeout=120
    )

    if not response.ok:
        print("GROQ STATUS:", response.status_code)
        print("GROQ ERROR:", response.text)
        response.raise_for_status()

    data = response.json()

    post = data["choices"][0]["message"]["content"]

    if not post or not post.strip():
        raise RuntimeError("Groq returned an empty response.")

    post = post.strip()
    post = post.replace(CHANNEL_LINK, "").strip()
    post += "\n\n" + CHANNEL_LINK

    if len(post) > 4000:
        post = post[:3800].rsplit("\n", 1)[0].strip()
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

    if not response.ok:
        print("TELEGRAM STATUS:", response.status_code)
        print("TELEGRAM ERROR:", response.text)
        response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")

    print("Telegram post published successfully!")


def main():
    print("Generating a new post with Groq...")

    post = generate_post()

    print("Publishing post to Telegram...")

    publish(post)

    history = load_history()
    title = post.splitlines()[0][:150]
    history.append(title)

    HISTORY.write_text(
        json.dumps(history[-100:], ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("Successfully published and saved to history!")


if __name__ == "__main__":
    main()
