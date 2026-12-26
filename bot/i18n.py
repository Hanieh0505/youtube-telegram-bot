"""All user-facing texts in Persian and English."""

LANGS = ("fa", "en")

TEXTS: dict[str, dict[str, str]] = {
    "choose_lang": {
        "fa": "زبان خود را انتخاب کنید:\nChoose your language:",
        "en": "زبان خود را انتخاب کنید:\nChoose your language:",
    },
    "menu": {
        "fa": "سلام! 👋\n\n🔎 نام ویدیو را بنویسید یا لینک یوتیوب بفرستید تا کیفیت را انتخاب کنید "
              "و آن را مستقیم در تلگرام یا با لینک دانلود مستقیم بگیرید.\n"
              "🎬 همچنین می‌توانید فایل ویدیوی خودتان را بفرستید (حداکثر ۲۰ مگابایت) تا تبدیل و ارسال شود.",
        "en": "Hello! 👋\n\n🔎 Type a search or send a YouTube link to pick a quality and receive "
              "it directly in Telegram or via a direct download link.\n"
              "🎬 You can also send your own video file (20 MB at most) to convert and deliver it.",
    },
    "btn_search": {"fa": "🔎 جستجو در یوتیوب", "en": "🔎 Search YouTube"},
    "btn_saved": {"fa": "⭐ ویدیوهای ذخیره‌شده من", "en": "⭐ My saved videos"},
    "btn_process": {"fa": "🎬 پردازش ویدیوی من", "en": "🎬 Process my video"},
    "btn_lang": {"fa": "🌐 تغییر زبان", "en": "🌐 Change language"},
    "btn_menu": {"fa": "🏠 منوی اصلی", "en": "🏠 Main menu"},
    "btn_download_pick": {"fa": "⬇️ دانلود / انتخاب کیفیت", "en": "⬇️ Download / quality"},
    "btn_watch": {"fa": "▶️ تماشا در یوتیوب", "en": "▶️ Watch on YouTube"},
    "btn_save": {"fa": "⭐ ذخیره", "en": "⭐ Save"},
    "btn_saved_done": {"fa": "✅ ذخیره شد", "en": "✅ Saved"},
    "btn_prev": {"fa": "قبلی", "en": "Previous"},
    "btn_next": {"fa": "بعدی", "en": "Next"},
    "btn_mp3": {"fa": "🎵 فقط صدا (MP3)", "en": "🎵 Audio only (MP3)"},
    "btn_telegram": {"fa": "📤 ارسال در تلگرام", "en": "📤 Send in Telegram"},
    "btn_link": {"fa": "🔗 لینک دانلود مستقیم", "en": "🔗 Direct download link"},
    "btn_download": {"fa": "⬇️ دانلود مستقیم", "en": "⬇️ Direct download"},
    # search
    "ask_query": {
        "fa": "عبارت جستجو یا لینک ویدیوی یوتیوب را بفرستید:",
        "en": "Type your search or paste a YouTube video link:",
    },
    "query_length": {
        "fa": "عبارت جستجو باید بین ۲ تا ۱۰۰ نویسه باشد.",
        "en": "The search must be between 2 and 100 characters.",
    },
    "searching": {"fa": "در حال جستجو…", "en": "Searching…"},
    "no_results": {"fa": "نتیجه‌ای پیدا نشد.", "en": "No results found."},
    "results_done": {
        "fa": "نتایج جستجو: {count}\nروی «دانلود / انتخاب کیفیت» روی هر ویدیو بزنید.",
        "en": "Search results: {count}\nTap \"Download / quality\" on any video.",
    },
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
    "yt_invalid_link": {
        "fa": "این لینک یوتیوب یک ویدیوی تکی معتبر نیست. لینک ویدیو یا عبارت جستجو را بفرستید.",
        "en": "That is not a valid single YouTube video link. Send a video link or search words.",
    },
    # YouTube download
    "yt_loading": {"fa": "در حال بررسی اطلاعات ویدیو…", "en": "Checking video details…"},
    "choose_yt_quality": {
        "fa": "🎬 <b>{title}</b>\n📺 {channel}  |  ⏱ {duration}\n\n"
              "کیفیت مورد نظرتان را انتخاب کنید.\n"
              "گزینه‌های دارای علامت 🔗 معمولاً بزرگ‌تر از ۵۰ مگابایت هستند و با لینک مستقیم ارائه می‌شوند.",
        "en": "🎬 <b>{title}</b>\n📺 {channel}  |  ⏱ {duration}\n\n"
              "Choose your preferred quality.\n"
              "Options marked 🔗 are usually over 50 MB and will be delivered as a direct link.",
    },
    "downloading": {
        "fa": "در حال آماده‌سازی ویدیو با کیفیت {quality}…\nممکن است چند لحظه طول بکشد.",
        "en": "Preparing your video in {quality}…\nThis may take a moment.",
    },
    "downloading_progress": {
        "fa": "در حال آماده‌سازی ({quality}) — {stage}\n{bar}",
        "en": "Preparing ({quality}) — {stage}\n{bar}",
    },
    "stage_download": {"fa": "در حال دانلود", "en": "Downloading"},
    "stage_merge": {"fa": "در حال ترکیب صدا و تصویر", "en": "Merging video & audio"},
    "stage_convert": {"fa": "در حال تبدیل به MP3", "en": "Converting to MP3"},
    "ytdlp_missing": {
        "fa": "ابزار دانلود ویدیو روی این رایانه نصب نیست؛ فعلاً دانلود از یوتیوب فعال نیست.",
        "en": "The video downloader is not installed on this computer, so YouTube downloads are off.",
    },
    "yt_download_failed": {
        "fa": "دانلود این ویدیو ناموفق بود. کیفیت دیگری را امتحان کنید یا کمی بعد دوباره تلاش کنید.",
        "en": "Could not download this video. Try another quality or try again shortly.",
    },
    "yt_unavailable": {
        "fa": "این ویدیو در دسترس نیست یا خصوصی است.",
        "en": "This video is unavailable or private.",
    },
    "yt_live_unsupported": {
        "fa": "پخش زنده فعلاً پشتیبانی نمی‌شود.",
        "en": "Live streams are not supported yet.",
    },
    "yt_too_long": {
        "fa": "مدت این ویدیو از سقف مجاز ({minutes} دقیقه) بیشتر است.",
        "en": "This video is longer than the allowed limit ({minutes} minutes).",
    },
    "yt_too_large": {
        "fa": "حجم این کیفیت از سقف مجاز سرور ({mb} مگابایت) بیشتر است. کیفیت پایین‌تر را امتحان کنید.",
        "en": "This quality exceeds the server limit ({mb} MB). Please try a lower quality.",
    },
    "yt_mp3_needs_ffmpeg": {
        "fa": "برای تبدیل به MP3 نیاز به FFmpeg روی این رایانه است.",
        "en": "Converting to MP3 requires FFmpeg on this computer.",
    },
    "yt_bot_check": {
        "fa": "یوتیوب موقتاً درخواست تأیید ربات داده است. کمی بعد دوباره امتحان کنید یا اتصال/سرور را بررسی کنید.",
        "en": "YouTube temporarily requested a verification check. Try again shortly or check your connection.",
    },
    "yt_format_unavailable": {
        "fa": "این کیفیت برای این ویدیو در دسترس نیست. کیفیت دیگری را انتخاب کنید.",
        "en": "This quality is not available for this video. Please choose another quality.",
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
    # processing user uploads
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
    "processing_progress": {
        "fa": "در حال پردازش ({quality})…\n{bar}",
        "en": "Processing ({quality})…\n{bar}",
    },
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
        "fa": "این درخواست منقضی شده است. ویدیو را دوباره انتخاب کنید یا بفرستید.",
        "en": "This request has expired. Please select or send the video again.",
    },
    # delivery
    "sending": {"fa": "در حال ارسال فایل…", "en": "Sending your file…"},
    "sending_progress": {
        "fa": "در حال ارسال فایل در تلگرام…\n{bar}",
        "en": "Sending file in Telegram…\n{bar}",
    },
    "sent": {
        "fa": "✅ فایل ارسال شد و نسخه‌های موقت حذف شدند.",
        "en": "✅ File sent. The temporary copies were deleted.",
    },
    "send_failed": {
        "fa": "ارسال در تلگرام ناموفق بود. دوباره امتحان کنید یا لینک مستقیم را انتخاب کنید.",
        "en": "Sending in Telegram failed. Try again or choose the direct link.",
    },
    "link_ready": {
        "fa": "🔗 لینک مستقیم دانلود شما:\n{url}\n\n"
              "این لینک را در مرورگر (گوگل/کروم) باز کنید تا مستقیم دانلود شود.\n"
              "⏳ تا {minutes} دقیقه معتبر است و سپس فایل حذف می‌شود. "
              "هر کسی که لینک را داشته باشد می‌تواند فایل را دانلود کند.",
        "en": "🔗 Your direct download link:\n{url}\n\n"
              "Open it in your browser (Chrome/Google) to download directly.\n"
              "⏳ Valid for {minutes} minutes, then the file is deleted. "
              "Anyone who has the link can download the file.",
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
