
import os
import json
import random
import re
import base64
import html
import requests
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]
CLOUDFLARE_ACCOUNT_ID = os.environ["CLOUDFLARE_ACCOUNT_ID"]
CLOUDFLARE_API_TOKEN = os.environ["CLOUDFLARE_API_TOKEN"]

CHANNEL = "@Zenoxer_yt"

GROQ_MODEL = "openai/gpt-oss-120b"
IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"

HISTORY = Path("posted_history.json")
MAX_CAPTION_LENGTH = 1000
COPY_MARKER = "{{COPY_BLOCK}}"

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


def groq_request(messages, temperature=0.7, max_tokens=1400):
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": GROQ_MODEL,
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
یک پست جذاب و کاربردی فارسی برای کانال تلگرام تکنولوژی بنویس.

موضوع:
{category}

قوانین:
- عنوان جذاب و کنجکاوی‌برانگیز داشته باشد.
- از ایموجی‌های مرتبط و متنوع استفاده کن.
- متن مرتب، روان و قابل فهم باشد.
- طول کلی پست حدود 60 تا 100 کلمه باشد.
- اطلاعات فنی و آمار را جعل نکن.
- ابزارها را بدون اطمینان رایگان معرفی نکن.
- موضوعات قبلی را تکرار نکن.
- دقیقاً دو هشتگ مرتبط داشته باشد.
- آیدی کانال را ننویس؛ کد آن را اضافه می‌کند.
- از Markdown مثل ** و ## استفاده نکن.

اگر موضوع نیازمند ارائه پرامپت است:
1. ابتدا یک توضیح کوتاه بنویس.
2. پرامپت کامل و آماده استفاده را بین این دو نشانگر قرار بده:
[[PROMPT_START]]
متن کامل پرامپت
[[PROMPT_END]]
3. پرامپت باید به زبان مناسب ابزار مقصد و قابل کپی باشد.
4. خود پرامپت ترجیحاً کوتاه، دقیق و کاربردی باشد.
5. هیچ متن دیگری را داخل نشانگرها قرار نده.

اگر موضوع پرامپتی نیست، از نشانگرها استفاده نکن.

موضوعات قبلی:
{json.dumps(history[-40:], ensure_ascii=False)}

فقط متن نهایی پست را بنویس.
"""

    post = groq_request([
        {
            "role": "system",
            "content": (
                "تو نویسنده دقیق و خلاق محتوای فارسی تکنولوژی هستی. "
                "از اطلاعات ساختگی و تکراری پرهیز می‌کنی."
            )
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

    copy_prompt = ""

    match = re.search(
        r"\[\[PROMPT_START\]\](.*?)\[\[PROMPT_END\]\]",
        post,
        flags=re.DOTALL
    )

    if match:
        copy_prompt = match.group(1).strip()

        if not copy_prompt:
            raise RuntimeError("The generated prompt is empty.")

        before = post[:match.start()].strip()
        after = post[match.end():].strip()

        post = before + "\n\n" + COPY_MARKER + "\n\n" + after

    elif "پرامپت" in category:
        raise RuntimeError(
            "AI did not return the required copyable prompt markers."
        )

    hashtags = re.findall(
        r"(?<!\w)#[\w\u0600-\u06FF]+",
        post
    )

    if len(hashtags) > 2:
        for tag in hashtags[2:]:
            post = post.replace(tag, "", 1)

    elif len(hashtags) < 2:
        defaults = ["#تکنولوژی", "#ترفند_موبایل"]

        for tag in defaults:
            if tag not in post:
                post += "\n" + tag

            if len(re.findall(
                r"(?<!\w)#[\w\u0600-\u06FF]+",
                post
            )) >= 2:
                break

    post = post.strip()

    if copy_prompt:
        plain_caption = post.replace(COPY_MARKER, copy_prompt)
    else:
        plain_caption = post

    plain_caption += "\n\n" + CHANNEL

    if len(plain_caption) > MAX_CAPTION_LENGTH:
        raise RuntimeError(
            "Post is too long for Telegram photo caption. "
            f"Length: {len(plain_caption)}"
        )

    return post, copy_prompt


def generate_image_prompt(post, copy_prompt):
    clean_post = post.replace(COPY_MARKER, copy_prompt)

    prompt = f"""
Create one professional image-generation prompt in English
based on this Persian technology post:

{clean_post}

Requirements:
- Visually represent the main subject.
- Professional technology editorial photography.
- Square composition for Telegram.
- Attractive lighting and realistic details.
- Clear main subject.
- No text, letters, numbers, logos or watermarks.
- No collage or split screen.
- Return only the English image prompt.
"""

    return groq_request(
        [
            {
                "role": "system",
                "content": (
                    "You write professional English prompts "
                    "for AI image generation."
                )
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

    content_type = response.headers.get("content-type", "")

    # Cloudflare may return the PNG directly.
    if content_type.startswith("image/") or response.content.startswith(
        b"\x89PNG"
    ):
        image_bytes = response.content

    else:
        # Also support a JSON response containing a Base64 image.
        result = response.json()

        if not result.get("success"):
            raise RuntimeError(
                f"Cloudflare image generation failed: {result}"
            )

        image_base64 = result.get("result", {}).get("image")

        if not image_base64:
            raise RuntimeError("Cloudflare returned no image.")

        image_bytes = base64.b64decode(image_base64)

    if not image_bytes:
        raise RuntimeError("Generated image is empty.")

    return image_bytes


def publish(post, copy_prompt, image_bytes):
    caption_parts = []

    if COPY_MARKER in post:
        before, after = post.split(COPY_MARKER, 1)

        caption_parts.append(html.escape(before.strip()))

        caption_parts.append(
            "<pre><code>"
            + html.escape(copy_prompt)
            + "</code></pre>"
        )

        if after.strip():
            caption_parts.append(html.escape(after.strip()))

    else:
        caption_parts.append(html.escape(post))

    caption_parts.append(html.escape(CHANNEL))

    caption = "\n\n".join(caption_parts)

    response = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
        data={
            "chat_id": CHANNEL,
            "caption": caption,
            "parse_mode": "HTML"
        },
        files={
            "photo": ("zenoxer.png", image_bytes, "image/png")
        },
        timeout=120
    )

    if not response.ok:
        print("TELEGRAM ERROR:", response.status_code, response.text)
        response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")

    print("Photo and formatted post published successfully!")


def main():
    print("Generating a new post...")

    post, copy_prompt = generate_post()

    print("Creating image prompt...")

    image_prompt = generate_image_prompt(post, copy_prompt)

    print("Generating image with Cloudflare FLUX...")

    image_bytes = generate_image(image_prompt)

    print("Publishing photo and formatted caption to Telegram...")

    publish(post, copy_prompt, image_bytes)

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
