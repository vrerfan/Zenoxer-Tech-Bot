
import os
import json
import random
import re
import requests
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
API_KEY = os.environ["GROQ_API_KEY"]

CHANNEL = "@Zenoxer_yt"
MODEL = "openai/gpt-oss-120b"

HISTORY = Path("posted_history.json")

CATEGORIES = [
    "پرامپت سرگرم‌کننده و خلاقانه برای ChatGPT و Gemini",
    "ترفند کاربردی و کمتر شناخته‌شده اندروید و آیفون",
    "معرفی ابزار و اپلیکیشن مفید موبایل",
    "امنیت دیجیتال، حریم خصوصی و روش‌های کلاهبرداری",
    "آزمایش جالب و بی‌خطر با گوشی",
    "پرامپت حرفه‌ای برای ساخت تصاویر هوش مصنوعی",
    "دانستنی جذاب درباره تکنولوژی موبایل"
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
تو نویسنده خلاق و حرفه‌ای یک کانال تلگرامی تکنولوژی فارسی هستی.

موضوع این پست:
{category}

سبک نگارش موردنظر:

🎯 متن باید جذاب، خوش‌خوان، مفید و مختصر باشد.
✨ از ایموجی‌های متنوع و مرتبط برای زیبایی متن استفاده کن.
🚀 عنوان باید کنجکاوی مخاطب را تحریک کند.
📌 پاراگراف‌ها کوتاه و مرتب باشند.
💎 فقط اطلاعات واقعاً مهم را توضیح بده.
📏 طول معمول پست حدود 100 تا 160 کلمه باشد.
📚 فقط موضوعات بسیار مهم و آموزشی می‌توانند طولانی‌تر باشند.
🧩 اگر پرامپت ارائه می‌کنی، کامل و آماده کپی باشد.
🔢 اگر آموزش مرحله‌ای است، فقط مراحل ضروری را بنویس.

قوانین بسیار مهم:

- از علامت‌های Markdown مثل ** و ## استفاده نکن.
- هیچ کلمه یا جمله‌ای را با ستاره تزئین نکن.
- متن نباید شبیه مقاله یا کتاب آموزشی باشد.
- از جمله‌های تکراری و مقدمه‌های طولانی پرهیز کن.
- اطلاعات فنی، آمار، قابلیت‌ها و منابع را جعل نکن.
- اگر درباره موضوعی مطمئن نیستی، ادعای قطعی نکن.
- ابزارها را بدون بررسی، رایگان معرفی نکن.
- موضوعات قبلی را تکرار نکن.
- تبلیغ و دعوت به عضویت ننویس.
- دقیقاً دو هشتگ فارسی یا انگلیسی مرتبط در انتهای متن قرار بده.
- بعد از هشتگ‌ها فقط این آیدی را در یک خط جداگانه بنویس:
@Zenoxer_yt

موضوعات قبلی کانال:
{json.dumps(history[-40:], ensure_ascii=False)}

فقط متن نهایی پست را تولید کن.
هیچ توضیحی درباره قوانین ننویس.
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
                    "content": "تو تولیدکننده محتوای خلاق، دقیق و حرفه‌ای فارسی برای تلگرام هستی. متن‌هایت کوتاه، جذاب و کاربردی هستند."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.85,
            "max_completion_tokens": 1400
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

    # حذف فرمت‌های Markdown
    post = post.replace("**", "")
    post = post.replace("__", "")
    post = post.replace("##", "")

    # حذف آدرس قدیمی و جلوگیری از تکرار آیدی
    post = post.replace("https://t.me/Zenoxer_yt", "")
    post = post.replace("@Zenoxer_yt", "")
    post = post.strip()

    # اطمینان از وجود دقیقاً دو هشتگ
    hashtags = re.findall(r"(?<!\w)#[\w\u0600-\u06FF]+", post)

    if len(hashtags) > 2:
        for tag in hashtags[2:]:
            post = post.replace(tag, "", 1)

    elif len(hashtags) < 2:
        defaults = ["#تکنولوژی", "#ترفند_موبایل"]
        for tag in defaults:
            if tag not in post:
                post += "\n" + tag
            if len(re.findall(r"(?<!\w)#[\w\u0600-\u06FF]+", post)) >= 2:
                break

    post = post.rstrip() + "\n\n@Zenoxer_yt"

    if len(post) > 4000:
        raise RuntimeError("Generated post is too long. Please generate again.")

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
    print("Generating a new post...")

    post = generate_post()

    print("Publishing to Telegram...")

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
