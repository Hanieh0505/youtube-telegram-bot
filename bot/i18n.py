"""All user-facing texts in Persian and English."""

LANGS = ("fa", "en")

TEXTS: dict[str, dict[str, str]] = {
    "choose_lang": {
        "fa": "زبان خود را انتخاب کنید:\nChoose your language:",
        "en": "زبان خود را انتخاب کنید:\nChoose your language:",
    },
    "menu": {
        "fa": "سلام! 👋\n\n🔎 برای جستجو در یوتیوب، عبارت خود را بنویسید.\n"
              "🎬 برای پردازش ویدیو، فایل ویدیوی خودتان را بفرستید (حداکثر ۲۰ مگابایت).",
        "en": "Hello! 👋\n\n🔎 To search YouTube, just type what you are looking for.\n"
              "🎬 To process a video, send me your own video file (20 MB at most).",
    },
    "btn_search": {"fa": "🔎 جستجو در یوتیوب", "en": "🔎 Search YouTube"},
    "btn_saved": {"fa": "⭐ ویدیوهای ذخیره‌شده من", "en": "⭐ My saved videos"},
    "btn_process": {"fa": "🎬 پردازش ویدیوی من", "en": "🎬 Process my video"},
    "btn_lang": {"fa": "🌐 تغییر زبان", "en": "🌐 Change language"},
    "btn_menu": {"fa": "🏠 منوی اصلی", "en": "🏠 Main menu"},
    "btn_watch": {"fa": "▶️ تماشا در یوتیوب", "en": "▶️ Watch on YouTube"},
    "btn_save": {"fa": "⭐ ذخیره", "en": "⭐ Save"},
    "btn_saved_done": {"fa": "✅ ذخیره شد", "en": "✅ Saved"},
    "btn_prev": {"fa": "قبلی", "en": "Previous"},
    "btn_next": {"fa": "بعدی", "en": "Next"},
    "btn_mp3": {"fa": "🎵 فقط صدا (MP3)", "en": "🎵 Audio only (MP3)"},
    "btn_telegram": {"fa": "📤 ارسال در تلگرام", "en": "📤 Send in Telegram"},
    "btn_link": {"fa": "🔗 لینک دانلود مستقیم", "en": "🔗 Direct download link"},
    "btn_download": {"fa": "⬇️ دانلود", "en": "⬇️ Download"},
    # search
    "ask_query": {"fa": "عبارت جستجو را بنویسید:", "en": "Type your search:"},
    "query_length": {
        "fa": "عبارت جستجو باید بین ۲ تا ۱۰۰ نویسه باشد.",
        "en": "The search must be between 2 and 100 characters.",
    },
    "searching": {"fa": "در حال جستجو…", "en": "Searching…"},
    "no_results": {"fa": "نتیجه‌ای پیدا نشد.", "en": "No results found."},
    "results_done": {"fa": "نتایج جستجو: {count}", "en": "Search results: {count}"},
    "live": {"fa": "پخش زنده", "en": "Live"},
    "key_missing": {
        "fa": "جستجوی یوتیوب موقتاً در دسترس نیست. لطفاً بعداً دوباره امتحان کنید.",
        "en": "YouTube search is temporarily unavailable. Please try again later.",
    },
    "key_invalid": {
        "fa": "جستجوی یوتیوب موقتاً در دسترس نیست. لطفاً بعداً دوباره امتحان کنید.",
        "en": "YouTube search is temporarily unavailable. Please try again later.",
    },
    "quota": {
        "fa": "سهمیه روزانه جستجوی یوتیوب تمام شده است. لطفاً فردا دوباره امتحان کنید.",
        "en": "The daily YouTube search quota is finished. Please try again tomorrow.",
    },
    "youtube_down": {
        "fa": "ارتباط با یوتیوب برقرار نشد. کمی بعد دوباره امتحان کنید.",
        "en": "Could not reach YouTube. Please try again shortly.",
    },
    "no_youtube_download": {
        "fa": "این ربات از یوتیوب دانلود نمی‌کند. برای جستجو، عبارت بنویسید؛ "
              "برای پردازش، فایل ویدیوی خودتان را بفرستید.",
        "en": "This bot does not download from YouTube. Type words to search, "
              "or send your own video file to process it.",
    },
    # saved
    "saved_title": {"fa": "⭐ ویدیوهای ذخیره‌شده ({count}):", "en": "⭐ Your saved videos ({count}):"},
    "saved_empty": {"fa": "هنوز ویدیویی ذخیره نکرده‌اید.", "en": "You have no saved videos yet."},
    "saved_ok": {"fa": "ذخیره شد.", "en": "Saved."},
    "saved_already": {"fa": "قبلاً ذخیره شده است.", "en": "Already saved."},
    "saved_removed": {"fa": "حذف شد.", "en": "Removed."},
    "video_unknown": {
        "fa": "اطلاعات این ویدیو دیگر موجود نیست. دوباره جستجو کنید.",
        "en": "This video's details are no longer available. Please search again.",
    },
    # processing
    "ask_video": {
        "fa": "فایل ویدیوی خودتان را بفرستید (حداکثر ۲۰ مگابایت). "
              "فقط ویدیویی بفرستید که مالک آن هستید یا اجازه استفاده از آن را دارید.",
        "en": "Send your video file (20 MB at most). "
              "Only send videos you own or are authorized to use.",
    },
    "input_too_large": {
        "fa": "این فایل خیلی بزرگ است. تلگرام به ربات‌ها فقط اجازه دریافت فایل تا ۲۰ مگابایت را می‌دهد.",
        "en": "This file is too large. Telegram only lets bots receive files up to 20 MB.",
    },
    "unsupported": {
        "fa": "این فایل پشتیبانی نمی‌شود. یک فایل ویدیویی مانند MP4، MOV، MKV، WebM یا AVI بفرستید.",
        "en": "This file is not supported. Send a video file such as MP4, MOV, MKV, WebM or AVI.",
    },
    "receiving": {"fa": "در حال دریافت ویدیو…", "en": "Receiving your video…"},
    "receive_failed": {
        "fa": "دریافت فایل از تلگرام ناموفق بود. دوباره بفرستید.",
        "en": "Could not get the file from Telegram. Please send it again.",
    },
    "choose_quality": {"fa": "کیفیت خروجی را انتخاب کنید:", "en": "Choose the output quality:"},
    "busy": {
        "fa": "کار قبلی شما هنوز تمام نشده است. لطفاً صبر کنید.",
        "en": "Your previous job is still running. Please wait.",
    },
    "processing": {"fa": "در حال پردازش ({quality})…", "en": "Processing ({quality})…"},
    "process_failed": {
        "fa": "پردازش ویدیو ناموفق بود. کیفیت دیگری را امتحان کنید یا فایل دیگری بفرستید.",
        "en": "Processing failed. Try another quality or send another file.",
    },
    "ffmpeg_missing": {
        "fa": "FFmpeg روی این رایانه پیدا نشد؛ پردازش ویدیو فعال نیست.",
        "en": "FFmpeg was not found on this computer, so video processing is not available.",
    },
    "no_audio": {"fa": "این ویدیو صدا ندارد.", "en": "This video has no audio track."},
    "ready": {
        "fa": "✅ فایل آماده است ({quality}، {size} مگابایت).\nچطور آن را دریافت می‌کنید؟",
        "en": "✅ Your file is ready ({quality}, {size} MB).\nHow would you like to receive it?",
    },
    "output_too_large": {
        "fa": "⚠️ حجم فایل ({quality}) {size} مگابایت است و از سقف ۵۰ مگابایت تلگرام بیشتر است.\n"
              "کیفیت پایین‌تر یا لینک دانلود مستقیم را انتخاب کنید.",
        "en": "⚠️ The {quality} file is {size} MB, which is over Telegram's 50 MB limit.\n"
              "Choose a lower quality or the direct download link.",
    },
    "expired_job": {
        "fa": "این درخواست منقضی شده است. ویدیو را دوباره بفرستید.",
        "en": "This request has expired. Please send the video again.",
    },
    # delivery
    "sending": {"fa": "در حال ارسال فایل…", "en": "Sending your file…"},
    "sent": {
        "fa": "✅ فایل ارسال شد و نسخه‌های موقت حذف شدند.",
        "en": "✅ File sent. The temporary copies were deleted.",
    },
    "send_failed": {
        "fa": "ارسال در تلگرام ناموفق بود. دوباره امتحان کنید یا لینک مستقیم را انتخاب کنید.",
        "en": "Sending in Telegram failed. Try again or choose the direct link.",
    },
    "link_ready": {
        "fa": "🔗 لینک خصوصی دانلود شما:\n{url}\n\n⏳ تا {minutes} دقیقه معتبر است و سپس فایل حذف می‌شود. "
              "هر کسی که لینک را داشته باشد می‌تواند فایل را دانلود کند.",
        "en": "🔗 Your private download link:\n{url}\n\n⏳ Valid for {minutes} minutes, then the file is "
              "deleted. Anyone who has the link can download the file.",
    },
    "link_local_note": {
        "fa": "\n\nℹ️ این لینک محلی است و فقط روی رایانه‌ای باز می‌شود که ربات روی آن اجراست.",
        "en": "\n\nℹ️ This is a local link. It only opens on the computer that runs the bot.",
    },
    "error": {
        "fa": "خطایی رخ داد. لطفاً دوباره امتحان کنید.",
        "en": "Something went wrong. Please try again.",
    },
}


def t(lang: str, key: str, **values) -> str:
    text = TEXTS[key][lang if lang in LANGS else "en"]
    return text.format(**values) if values else text
