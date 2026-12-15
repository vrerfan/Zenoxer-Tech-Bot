
import os
import json
import random
import re
import base64
import html
import requests
import unicodedata
from pathlib import Path
from datetime import datetime, timedelta, timezone

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]
CLOUDFLARE_ACCOUNT_ID = os.environ["CLOUDFLARE_ACCOUNT_ID"]
CLOUDFLARE_API_TOKEN = os.environ["CLOUDFLARE_API_TOKEN"]

CHANNEL = "@Zenoxer_yt"
GROQ_MODEL = "openai/gpt-oss-120b"
IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"

HISTORY = Path("posted_history.json")
SCHEDULE_FILE = Path("schedule_state.json")

MAX_CAPTION_LENGTH = 950
COPY_MARKER = "{{COPY_BLOCK}}"
MAX_ATTEMPTS = 3

PROMPT_CATEGORIES = [
    "پرامپت سرگرم‌کننده و خلاقانه برای ChatGPT و Gemini",
    "پرامپت حرفه‌ای برای ساخت تصاویر هوش مصنوعی"
]

CATEGORIES = PROMPT_CATEGORIES + [
    "ترفند کاربردی و واقعی اندروید و آیفون",
    "معرفی ابزار و اپلیکیشن مفید موبایل",
    "امنیت دیجیتال، حریم خصوصی و تشخیص کلاهبرداری",
    "اشتباهات رایج کاربران گوشی و راه جلوگیری از آن‌ها",
    "دانستنی جذاب و قابل‌اعتماد درباره تکنولوژی موبایل"
]


def is_prompt_category(category):
    return category in PROMPT_CATEGORIES


def load_history():
    if HISTORY.exists():
        try:
            data = json.loads(HISTORY.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []
    return []


def create_random_schedule():
    now = datetime.now(timezone.utc)

    while True:
        minutes = sorted(random.sample(range(90, 1351), 7))
        gaps = [
            minutes[i + 1] - minutes[i]
            for i in range(6)
        ]

        if min(gaps) >= 90:
            break

    return [
        (now + timedelta(minutes=m)).isoformat()
        for m in minutes
    ]


def load_schedule():
    if SCHEDULE_FILE.exists():
        try:
            data = json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                for item in data:
                    datetime.fromisoformat(item)
                return sorted(data)
        except (json.JSONDecodeError, OSError, TypeError, ValueError):
            print("Invalid schedule file. Creating a new schedule.")

    schedule = create_random_schedule()
    save_schedule(schedule)
    return schedule


def save_schedule(schedule):
    SCHEDULE_FILE.write_text(
        json.dumps(schedule, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def groq_request(messages, temperature=0.6, max_tokens=3000):
    token_limits = [
        max_tokens,
        max(4000, max_tokens * 2),
        max(6000, max_tokens * 3)
    ]

    last_error = None

    for attempt, token_limit in enumerate(token_limits, start=1):
        print(f"Groq attempt {attempt}/{len(token_limits)}")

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
                "max_completion_tokens": token_limit,
                "reasoning_effort": "low",
                "include_reasoning": False
            },
            timeout=180
        )

        if not response.ok:
            print("GROQ ERROR:", response.status_code, response.text)
            response.raise_for_status()

        result = response.json()
        choices = result.get("choices", [])

        if not choices:
            last_error = "Groq returned no choices."
            print(last_error)
            continue

        choice = choices[0]
        content = choice.get("message", {}).get("content")

        if content and content.strip():
            return content.strip()

        last_error = (
            f"Empty content. finish_reason={choice.get('finish_reason')}, "
            f"usage={result.get('usage')}"
        )
        print("GROQ EMPTY RESPONSE:", last_error)

    raise RuntimeError(
        "Groq returned an empty response after retries. " + str(last_error)
    )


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

    cleaned_post = before + "\n\n" + COPY_MARKER if before else COPY_MARKER

    if after:
        cleaned_post += "\n\n" + after

    return cleaned_post, copy_prompt


def remove_trailing_emoji(text):
    text = text.rstrip()

    while text:
        char = text[-1]
        category = unicodedata.category(char)

        if category in ("So", "Sk", "Mn", "Cf") or char in (
            "\ufe0f", "\u200d", "\u20e3"
        ):
            text = text[:-1].rstrip()
        else:
            break

    return text


def normalize_hashtags(post):
    tags = re.findall(r"(?<!\w)#[\w\u0600-\u06FF]+", post)

    if len(tags) > 2:
        for tag in tags[2:]:
            post = post.replace(tag, "", 1)

    elif len(tags) < 2:
        defaults = ["#تکنولوژی", "#ترفند_موبایل"]

        for tag in defaults:
            if tag not in post:
                post += "\n" + tag

            current = re.findall(
                r"(?<!\w)#[\w\u0600-\u06FF]+", post
            )

            if len(current) >= 2:
                break

    return post.strip()


def validate_post(post, copy_prompt, category):
    if not post or len(post.strip()) < 80:
        raise ValueError("Post is too short.")

    prompt_required = is_prompt_category(category)

    if prompt_required and not copy_prompt:
        raise ValueError("A complete copyable prompt is required.")

    if not prompt_required and copy_prompt:
        raise ValueError("A non-prompt category must not contain a prompt block.")

    if COPY_MARKER in post and not copy_prompt:
        raise ValueError("Prompt marker exists but prompt is missing.")

    if copy_prompt and len(copy_prompt) < 15:
        raise ValueError("The prompt is too short.")

    if copy_prompt and len(copy_prompt) > 450:
        raise ValueError("The prompt is too long for the caption.")

    numbered_steps = re.findall(
        r"(?m)^\s*([1-9])(?:\ufe0f?\u20e3|[.)])",
        post
    )

    if numbered_steps:
        numbers = [int(number) for number in numbered_steps]

        if len(numbers) < 2:
            raise ValueError("The tutorial contains only one numbered step.")

        if numbers != list(range(1, len(numbers) + 1)):
            raise ValueError("Tutorial numbering is incomplete.")

    body = re.sub(
        r"(?<!\w)#[\w\u0600-\u06FF]+",
        "",
        post
    )

    body = body.replace(COPY_MARKER, "").strip()

    if copy_prompt:
        body = body.replace(copy_prompt, "").strip()

    if not body:
        raise ValueError("The post body is empty.")

    final_line = remove_trailing_emoji(body.splitlines()[-1].strip())

    if not final_line:
        raise ValueError("The post ends with an empty line.")

    if not re.search(r'[.!؟?؛:»”")\]]$', final_line):
        raise ValueError("The final sentence appears incomplete.")

    plain_caption = post.replace(COPY_MARKER, copy_prompt)
    plain_caption = normalize_hashtags(plain_caption)
    plain_caption += "\n\n" + CHANNEL

    if len(plain_caption) > MAX_CAPTION_LENGTH:
        raise ValueError("Post exceeds Telegram caption length.")

    return True


def build_generation_prompt(category, history):
    if is_prompt_category(category):
        prompt_instruction = """
این موضوع حتماً پرامپتی است.
- یک توضیح کوتاه و جذاب بنویس.
- یک پرامپت کامل، کاربردی و آماده کپی ارائه کن.
- متن پرامپت را دقیقاً بین نشانگرهای زیر قرار بده:

[[PROMPT_START]]
متن کامل پرامپت
[[PROMPT_END]]

- بدون این نشانگرها پست ناقص محسوب می‌شود.
- متن داخل نشانگرها فقط خود پرامپت باشد.
"""
    else:
        prompt_instruction = """
این موضوع پرامپتی نیست.
- هیچ پرامپتی تولید نکن.
- از نشانگرهای PROMPT_START و PROMPT_END استفاده نکن.
- متن باید یک پست آموزشی یا اطلاعاتی کامل باشد.
"""

    return f"""
یک پست فارسی کامل، دقیق و کاربردی برای کانال تلگرام تکنولوژی بنویس.

موضوع:
{category}

قوانین ضروری:
- عنوان جذاب و کنجکاوی‌برانگیز داشته باشد.
- متن حدود 70 تا 110 کلمه باشد.
- از ایموجی مرتبط استفاده کن.
- آموزش باید از ابتدا تا انتها کامل باشد.
- هیچ جمله‌ای نیمه‌کاره نماند.
- مراحل آموزشی باید کامل و قابل اجرا باشند.
- اطلاعات فنی، آمار، قابلیت‌ها و مسیر تنظیمات را جعل نکن.
- قابلیت یا گزینه‌ای را که از وجود آن مطمئن نیستی معرفی نکن.
- هیچ آزمایش ساختگی برای گوشی پیشنهاد نده.
- اگر درباره صحت موضوع مطمئن نیستی، موضوع دیگری انتخاب کن.
- ابزار را بدون اطمینان رایگان معرفی نکن.
- موضوعات قبلی را تکرار نکن.
- دقیقاً دو هشتگ مرتبط داشته باشد.
- آیدی کانال را ننویس.
- از Markdown استفاده نکن.
- متن کمتر از 850 کاراکتر باشد.

قوانین مخصوص این دسته:
{prompt_instruction}

موضوعات قبلی:
{json.dumps(history[-40:], ensure_ascii=False)}

فقط متن نهایی را بنویس.
"""


def repair_post(post, category, reason):
    if is_prompt_category(category):
        prompt_rule = """
این پست پرامپتی است و حتماً باید یک پرامپت کامل داشته باشد.
نشانگرها را دقیقاً حفظ کن:
[[PROMPT_START]]
متن کامل پرامپت
[[PROMPT_END]]
"""
    else:
        prompt_rule = """
این پست پرامپتی نیست.
هیچ بلوک پرامپتی یا نشانگر پرامپت اضافه نکن.
"""

    prompt = f"""
متن زیر برای انتشار در کانال تلگرام ناقص یا دارای ایراد است.

موضوع:
{category}

ایراد:
{reason}

متن فعلی:
{post}

وظیفه:
- کل پست را بازنویسی کن.
- جمله‌های ناقص را کامل کن.
- تمام مراحل ضروری آموزش را بنویس.
- اطلاعات جدید و تأییدنشده اختراع نکن.
- اطلاعات فنی ساختگی را حذف کن.
- دقیقاً دو هشتگ مرتبط داشته باش.
- متن روان و قابل انتشار باشد.
- حداکثر 850 کاراکتر باشد.
- آیدی کانال را ننویس.

{prompt_rule}

فقط نسخه نهایی را برگردان.
"""

    return groq_request(
        [{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=3000
    )


def generate_post():
    history = load_history()
    category = random.choice(CATEGORIES)

    print("Selected category:", category)

    prompt = build_generation_prompt(category, history)

    post = groq_request(
        [{"role": "user", "content": prompt}],
        temperature=0.6,
        max_tokens=3000
    )

    last_error = "Unknown validation error"

    for attempt in range(MAX_ATTEMPTS):
        try:
            post = clean_text(post)
            post, copy_prompt = extract_prompt(post)
            post = normalize_hashtags(post)

            validate_post(post, copy_prompt, category)

            print(f"Post passed quality check on attempt {attempt + 1}.")
            print("Prompt block:", "YES" if copy_prompt else "NO")

            return post, copy_prompt

        except ValueError as error:
            last_error = str(error)

            print(
                f"QUALITY CHECK FAILED ({attempt + 1}/"
                f"{MAX_ATTEMPTS}): {last_error}"
            )

            if attempt < MAX_ATTEMPTS - 1:
                post = repair_post(post, category, last_error)

    raise RuntimeError(
        "Post rejected after quality checks. Last error: " + last_error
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
        [{"role": "user", "content": prompt}],
        temperature=0.6,
        max_tokens=1500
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

    if content_type.startswith("image/") or response.content.startswith(b"\x89PNG"):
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

    plain_caption = post.replace(COPY_MARKER, copy_prompt)
    plain_caption = normalize_hashtags(plain_caption)
    plain_caption += "\n\n" + CHANNEL

    if len(plain_caption) > MAX_CAPTION_LENGTH:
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

    print("Photo and formatted post published successfully!")


def main():
    schedule = load_schedule()
    now = datetime.now(timezone.utc)

    due = sorted(
        [
            item for item in schedule
            if datetime.fromisoformat(item) <= now
        ],
        key=lambda item: datetime.fromisoformat(item)
    )

    if not due:
        next_time = min(datetime.fromisoformat(item) for item in schedule)
        print("No post due yet.")
        print("Next post:", next_time.isoformat())
        return

    print("Random posting time reached!")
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

    schedule.remove(due[0])

    if not schedule:
        schedule = create_random_schedule()

    save_schedule(schedule)

    print("Successfully published and saved to history!")


if __name__ == "__main__":
    main()
