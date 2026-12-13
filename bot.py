
import os
import json
import random
import re
import base64
import requests
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]
CLOUDFLARE_ACCOUNT_ID = os.environ["CLOUDFLARE_ACCOUNT_ID"]
CLOUDFLARE_API_TOKEN = os.environ["CLOUDFLARE_API_TOKEN"]

CHANNEL = "@Zenoxer_yt"
MODEL = "openai/gpt-oss-120b"
IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"

HISTORY = Path("posted_history.json")
MAX_CAPTION_LENGTH = 950

CATEGORIES = [
    "پرامپت سرگرم‌کننده و خلاقانه برای ChatGPT و Gemini",
    "ترفند کاربردی و کمتر شناخته‌شده اندروید و آیفون",
    "معرفی ابزار و اپلیکیشن مفید موبایل",
    "امنیت دیجیتال، حریم خصوصی و تشخیص کلاهبرداری",
    "آزمایش جالب و بی‌خطر با گوشی",
    "پرامپت حرفه‌ای برای ساخت تصاویر هوش مصنوعی",
    "دانستنی جذاب و قابل‌اعتماد درباره تکنولوژی موبایل"
]


def load_history():
    if HISTORY.exists():
        try:
            return json.loads(HISTORY.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []


def groq_request(messages, temperature=0.7, max_tokens=1200):
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_completion_tokens": max_tokens
        },
        timeout=120
    )

    if not response.ok:
        print("GROQ ERROR:", response.status_code, response.text)
        response.raise_for_status()

    result = response.json()
    content = result["choices"][0]["message"]["content"]

    if not content or not content.strip():
        raise RuntimeError("Groq returned an empty response.")

    return content.strip()


def generate_post():
    history = load_history()
    category = random.choice(CATEGORIES)

    prompt = f"""
یک پست کوتاه و جذاب فارسی برای کانال تلگرام تکنولوژی تولید کن.

موضوع:
{category}

قوانین:
- متن حدود 60 تا 90 کلمه باشد.
- عنوان جذاب و کنجکاوی‌برانگیز داشته باشد.
- از ایموجی‌های مرتبط و متنوع استفاده کن.
- متن مرتب، ساده و کاربردی باشد.
- اگر پرامپت می‌دهی، کامل و آماده کپی باشد.
- اگر آموزش می‌دهی، فقط مراحل ضروری را بنویس.
- از Markdown مثل ** و ## استفاده نکن.
- اطلاعات، آمار، قابلیت‌ها و مشخصات فنی را جعل نکن.
- از ادعاهای قطعی درباره آینده و فناوری‌های تأییدنشده پرهیز کن.
- اگر از صحت موضوع مطمئن نیستی، موضوع دیگری انتخاب کن.
- اپلیکیشن یا ابزار را بدون اطمینان رایگان معرفی نکن.
- موضوعات قبلی را تکرار نکن.
- دقیقاً دو هشتگ مرتبط در انتهای متن قرار بده.
- آیدی کانال را خودت ننویس؛ کد آن را اضافه می‌کند.
- متن باید کمتر از 950 کاراکتر باشد.

موضوعات قبلی:
{json.dumps(history[-40:], ensure_ascii=False)}

فقط متن نهایی پست را بنویس.
"""

    post = groq_request([
        {
            "role": "system",
            "content": "تو نویسنده دقیق و خلاق محتوای فارسی تکنولوژی هستی. از اطلاعات ساختگی پرهیز می‌کنی."
        },
        {
            "role": "user",
            "content": prompt
        }
    ])

    post = post.replace("**", "")
    post = post.replace("__", "")
    post = post.replace("##", "")
    post = post.replace("https://t.me/Zenoxer_yt", "")
    post = post.replace("@Zenoxer_yt", "")
    post = post.strip()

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

    if len(post) > MAX_CAPTION_LENGTH:
        raise RuntimeError(
            f"Post is too long for a Telegram photo caption: {len(post)} characters."
        )

    return post


def generate_image_prompt(post):
    prompt = f"""
Create one detailed English image-generation prompt based on this Persian
technology Telegram post:

{post}

Requirements:
- Visually represent the main subject of the post.
- Create a polished, attractive technology editorial image.
- Square composition, suitable for a Telegram channel.
- Clear main subject and visually interesting background.
- Realistic lighting and professional quality.
- No text, letters, numbers, logos, watermarks or captions.
- Do not create a collage or split-screen.
- Return only the English image prompt.
"""

    return groq_request(
        [
            {
                "role": "system",
                "content": "You write high-quality English prompts for AI image generation."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.6,
        max_tokens=500
    )


def generate_image(image_prompt):
    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        f"{CLOUDFLARE_ACCOUNT_ID}/ai/run/{IMAGE_MODEL}"
    )

    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}",
            "Content-Type": "application/json"
        },
        json={
            "prompt": image_prompt,
            "steps": 4
        },
        timeout=180
    )

    if not response.ok:
        print("CLOUDFLARE ERROR:", response.status_code, response.text)
        response.raise_for_status()

    result = response.json()

    if not result.get("success"):
        raise RuntimeError(f"Cloudflare image generation failed: {result}")

    image_base64 = result.get("result", {}).get("image")

    if not image_base64:
        raise RuntimeError("Cloudflare returned no image.")

    try:
        image_bytes = base64.b64decode(image_base64)
    except Exception as error:
        raise RuntimeError("Could not decode generated image.") from error

    if not image_bytes:
        raise RuntimeError("Generated image is empty.")

    return image_bytes


def publish(post, image_bytes):
    response = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
        data={
            "chat_id": CHANNEL,
            "caption": post
        },
        files={
            "photo": ("zenoxer.jpg", image_bytes, "image/jpeg")
        },
        timeout=120
    )

    if not response.ok:
        print("TELEGRAM ERROR:", response.status_code, response.text)
        response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")

    print("Photo and post published successfully!")


def main():
    print("Generating a new post...")

    post = generate_post()

    print("Creating image prompt...")

    image_prompt = generate_image_prompt(post)

    print("Generating image with Cloudflare FLUX...")

    image_bytes = generate_image(image_prompt)

    print("Publishing photo and caption to Telegram...")

    publish(post, image_bytes)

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
