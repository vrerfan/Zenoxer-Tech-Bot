
import os
import json
import random
import re
import base64
import html
import requests
import unicodedata
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]
CLOUDFLARE_ACCOUNT_ID = os.environ["CLOUDFLARE_ACCOUNT_ID"]
CLOUDFLARE_API_TOKEN = os.environ["CLOUDFLARE_API_TOKEN"]

CHANNEL = "@Zenoxer_yt"

GROQ_MODEL = "openai/gpt-oss-120b"
IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"

HISTORY = Path("posted_history.json")
MAX_CAPTION_LENGTH = 950
COPY_MARKER = "{{COPY_BLOCK}}"
MAX_ATTEMPTS = 3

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
            data = json.loads(HISTORY.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []
    return []


def groq_request(messages, temperature=0.6, max_tokens=1800):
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


def clean_text(text):
    text = text.replace("**", "")
    text = text.replace("__", "")
    text = text.replace("##", "")
    text = text.replace("https://t.me/Zenoxer_yt", "")
    text = text.replace(CHANNEL, "")
    return text.strip()


def extract_prompt(post):
    matches = list(re.finditer(
        r"\[\[PROMPT_START\]\](.*?)\[\[PROMPT_END\]\]",
        post,
        flags=re.DOTALL
    ))

    if len(matches) > 1:
        raise ValueError("Multiple prompt blocks found.")

    if not matches:
        if "[[PROMPT_START]]" in post or "[[PROMPT_END]]" in post:
            raise ValueError("Incomplete prompt markers.")
        return post, ""

    match = matches[0]
    copy_prompt = match.group(1).strip()

    if not copy_prompt:
        raise ValueError("The prompt is empty.")

    before = post[:match.start()].strip()
    after = post[match.end():].strip()

    parts = [part for part in [before, after] if part]
    cleaned_post = "\n\n".join(parts)

    if before:
        cleaned_post = before + "\n\n" + COPY_MARKER
        if after:
            cleaned_post += "\n\n" + after
    else:
        cleaned_post = COPY_MARKER
        if after:
            cleaned_post += "\n\n" + after

    return cleaned_post, copy_prompt


def remove_trailing_emoji(text):
    text = text.rstrip()

    while text:
        char = text[-1]
        category = unicodedata.category(char)

        if (
            category in ("So", "Sk", "Mn", "Cf")
            or char in ("\ufe0f", "\u200d", "\u20e3")
        ):
            text = text[:-1].rstrip()
        else:
            break

    return text


def normalize_hashtags(post):
    tags = re.findall(
        r"(?<!\w)#[\w\u0600-\u06FF]+",
        post
    )

    if len(tags) > 2:
        for tag in tags[2:]:
            post = post.replace(tag, "", 1)

    elif len(tags) < 2:
        defaults = ["#تکنولوژی", "#ترفند_موبایل"]

        for tag in defaults:
            if tag not in post:
                post += "\n" + tag

            current = re.findall(
                r"(?<!\w)#[\w\u0600-\u06FF]+",
                post
            )

            if len(current) >= 2:
                break

    return post.strip()


def validate_post(post, copy_prompt, category):
    if not post or len(post.strip()) < 80:
        raise ValueError("Post is too short.")

    if category.startswith("پرامپت") and not copy_prompt:
        raise ValueError("A complete copyable prompt is required.")

    if COPY_MARKER in post and not copy_prompt:
        raise ValueError("Prompt marker exists but prompt is missing.")

    if copy_prompt and len(copy_prompt) < 15:
        raise ValueError("The prompt is too short.")

    if copy_prompt and len(copy_prompt) > 450:
        raise ValueError("The prompt is too long for the caption.")

    # Check that numbered instructions are complete.
    numbered_steps = re.findall(
        r"(?m)^\s*([1-9])(?:\ufe0f?\u20e3|[.)])",
        post
    )

    if numbered_steps:
        numbers = [int(number) for number in numbered_steps]

        if len(numbers) < 2:
            raise ValueError(
                "The tutorial contains only one numbered step."
            )

        expected = list(range(1, len(numbers) + 1))

        if numbers != expected:
            raise ValueError("Tutorial numbering is incomplete.")

    # Check the final sentence, excluding hashtags and channel handle.
    body = re.sub(
        r"(?<!\w)#[\w\u0600-\u06FF]+",
        "",
        post
    )

    body = body.replace(COPY_MARKER, "")
    body = body.strip()

    if copy_prompt:
        body = body.replace(copy_prompt, "")

    body = body.strip()

    if not body:
        raise ValueError("The post body is empty.")

    final_line = body.splitlines()[-1].strip()
    final_line = remove_trailing_emoji(final_line)

    if not final_line:
        raise ValueError("The post ends with an empty line.")

    if not re.search(r"[.!؟?؛:»”\")\]]$", final_line):
        raise ValueError("The final sentence appears incomplete.")

    plain_caption = post.replace(COPY_MARKER, copy_prompt)
    plain_caption = normalize_hashtags(plain_caption)
    plain_caption += "\n\n" + CHANNEL

    if len(plain_caption) > MAX_CAPTION_LENGTH:
        raise ValueError("Post exceeds Telegram caption length.")

    return True


def build_generation_prompt(category, history):
    return f"""
یک پست کامل، دقیق و کاربردی فارسی برای کانال تلگرام تکنولوژی بنویس.

موضوع:
{category}

قوانین ضروری:
- عنوان جذاب و کنجکاوی‌برانگیز داشته باشد.
- متن حدود 70 تا 110 کلمه باشد.
- از ایموجی‌های مرتبط استفاده کن.
- آموزش باید از ابتدا تا انتها کامل باشد.
- هیچ جمله‌ای نباید نیمه‌کاره بماند.
- اگر آموزش مرحله‌ای است، تمام مراحل ضروری را بنویس.
- هرگز فهرست را با یک مرحله شروع نکن و نیمه‌کاره رها نکن.
- مراحل آموزشی باید شماره‌گذاری منظم داشته باشند.
- مراحل باید واقعاً قابل اجرا و مرتبط با موضوع باشند.
- اطلاعات فنی، آمار، قابلیت‌ها و مسیر تنظیمات را جعل نکن.
- اگر از صحت موضوع مطمئن نیستی، موضوع دیگری انتخاب کن.
- ابزار را بدون اطمینان رایگان معرفی نکن.
- موضوعات قبلی را تکرار نکن.
- دقیقاً دو هشتگ مرتبط داشته باشد.
- آیدی کانال را ننویس.
- از Markdown مثل ** و ## استفاده نکن.
- متن باید کمتر از 850 کاراکتر باشد.

اگر موضوع پرامپتی است:
- یک توضیح کوتاه بنویس.
- پرامپت کامل و آماده استفاده ارائه کن.
- پرامپت را دقیقاً بین این نشانگرها قرار بده:

[[PROMPT_START]]
متن کامل پرامپت
[[PROMPT_END]]

- هیچ متن دیگری داخل نشانگرها نباشد.
- پرامپت باید کاربردی و قابل کپی باشد.

موضوعات قبلی:
{json.dumps(history[-40:], ensure_ascii=False)}

فقط متن نهایی را بنویس.
"""


def repair_post(post, category, reason):
    prompt = f"""
متن زیر برای انتشار در کانال تلگرام ناقص یا دارای ایراد است.

موضوع:
{category}

ایراد تشخیص داده‌شده:
{reason}

متن فعلی:
{post}

وظیفه:
- کل پست را از ابتدا تا انتها بازنویسی کن.
- جمله‌های ناقص را کامل کن.
- اگر آموزش مرحله‌ای است، تمام مراحل لازم را بنویس.
- اگر مرحله‌ای شروع شده، آن را کامل کن.
- اطلاعات جدید و تأییدنشده اختراع نکن.
- اگر پرامپت وجود دارد، نشانگرهای زیر را دقیقاً حفظ کن:
[[PROMPT_START]]
متن کامل پرامپت
[[PROMPT_END]]
- دقیقاً دو هشتگ مرتبط داشته باش.
- متن روان، کاربردی و قابل انتشار باشد.
- حداکثر 850 کاراکتر باشد.
- آیدی کانال را ننویس.
- فقط نسخه نهایی و کامل را برگردان.

متن اصلاح‌شده:
"""

    return groq_request(
        [
            {
                "role": "system",
                "content": (
                    "تو ویراستار حرفه‌ای محتوای فارسی هستی. "
                    "هیچ متن ناقصی را تأیید نمی‌کنی."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.3,
        max_tokens=1800
    )


def generate_post():
    history = load_history()
    category = random.choice(CATEGORIES)

    prompt = build_generation_prompt(category, history)

    post = groq_request(
        [
            {
                "role": "system",
                "content": (
                    "تو نویسنده دقیق محتوای فارسی تکنولوژی هستی. "
                    "کامل بودن و صحت محتوا از جذابیت ظاهری مهم‌تر است."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.6,
        max_tokens=1800
    )

    last_error = "Unknown validation error"

    for attempt in range(MAX_ATTEMPTS):
        try:
            post = clean_text(post)
            post, copy_prompt = extract_prompt(post)
            post = normalize_hashtags(post)

            validate_post(post, copy_prompt, category)

            print(f"Post passed quality check on attempt {attempt + 1}.")
            return post, copy_prompt

        except ValueError as error:
            last_error = str(error)
            print(
                f"QUALITY CHECK FAILED ({attempt + 1}/{MAX_ATTEMPTS}): "
                f"{last_error}"
            )

            if attempt < MAX_ATTEMPTS - 1:
                raw_post = post
                post = repair_post(
                    raw_post,
                    category,
                    last_error
                )

    raise RuntimeError(
        "Post rejected after quality checks. "
        f"Last error: {last_error}"
    )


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

    if content_type.startswith("image/") or response.content.startswith(
        b"\x89PNG"
    ):
        image_bytes = response.content
    else:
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

        if before.strip():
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

    if len(post.replace(COPY_MARKER, copy_prompt)) + len(CHANNEL) > 950:
        raise RuntimeError("Caption is too long. Publication cancelled.")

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

    print("Photo and complete post published successfully!")


def main():
    print("Generating a new post...")

    post, copy_prompt = generate_post()

    print("Post passed quality control.")

    print("Creating image prompt...")

    image_prompt = generate_image_prompt(post, copy_prompt)

    print("Generating image with Cloudflare FLUX...")

    image_bytes = generate_image(image_prompt)

    print("Publishing photo and formatted caption...")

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
