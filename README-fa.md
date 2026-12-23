# Voice Island (`v0.1.4`)

[English](README.md) · [فارسی](README-fa.md)

یک **Dynamic Island** سبک در لینوکس برای تبدیل گفتار به متن **آفلاین** با استفاده از `sherpa-onnx` و مدل‌های محلی NeMo Parakeet ONNX. در هر برنامه‌ای (مرورگر، ترمینال، چت یا ویرایشگر) کلید میانبر را بزنید، صحبت کنید تا نوارهای صوتی هم‌زمان با صدای شما بالا و پایین بروند، و در پایان متن را در محل مکان‌نما جای‌گذاری یا در کلیپ‌بورد کپی کنید.

![پیش‌نمایش Dynamic Island در Voice Island](assets/preview.png)

```mermaid
flowchart LR
    A["Ctrl+Alt+Space (یا voice-island toggle)"] --> B["Dynamic Island + انیمیشن نوار صوتی"]
    B -->|"Enter یا تیک"| C["تبدیل به متن و درج در مکان‌نما (Ctrl+V / Ctrl+Shift+V)"]
    B -->|"Ctrl+Alt+C یا کپی"| D["تبدیل به متن و ذخیره در کلیپ‌بورد"]
    B -->|"Esc یا بستن"| E["لغو"]
    B -->|"آیکون تنظیمات یا voice-island settings"| F["تنظیمات (کلیدها، مدل، انتخاب مکان روی صفحه)"]
```

## ویژگی‌ها

- **کاملاً محلی و خصوصی**: اجرای آفلاین با `sherpa-onnx` و مدل‌های کوانتایزشده `int8` بدون ارسال صدا به اینترنت.
- **پنجره شناور Dynamic Island**: قرص نیمه‌شفاف روی صفحه با نوارهای صوتی زنده که تمرکز (Focus) پنجره فعلی را نمی‌گیرد و ابعاد و مکان آن کاملاً قابل تنظیم است.
- **درج هوشمند در مکان‌نما**: در ترمینال‌ها (Konsole، Kitty، Alacritty، GNOME Terminal و غیره) به‌طور خودکار `Ctrl+Shift+V` و در مرورگرها و ویرایشگرها `Ctrl+V` می‌فرستد.
- **حالت کپی در کلیپ‌بورد**: میانبر اختصاصی (`Ctrl+Alt+C`) یا دکمه کپی برای ذخیره متن در کلیپ‌بورد بدون Paste کردن.
- **صفحه تنظیمات تعاملی**:
  - دکمه **Record…** برای ضبط کلید میانبر جدید و دریافت تأییدیه قبل از ذخیره.
  - دکمه **Pick on Screen…** برای تار کردن صفحه و جابه‌جایی آزادانه Dynamic Island و ذخیره خودکار مختصات `X` و `Y`.
  - اسلایدر **عرض و ارتفاع (Width & Height)** همراه با پیش‌نمایش زنده.

## ۱. دانلود مدل محلی تبدیل گفتار به متن

یکی از مدل‌های سازگار `sherpa-onnx` (`nemo_transducer`) زیر را مستقیماً از Hugging Face یا GitHub Releases دانلود کنید:

| مدل | زبان‌ها | Hugging Face | آرشیو مستقیم |
| :--- | :--- | :--- | :--- |
| **NVIDIA Parakeet TDT 0.6B v3 (int8)** | چندزبانه (۲۵ زبان) | [csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8) | [tar.bz2](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2) |
| **NVIDIA Parakeet Unified EN 0.6B (int8)** | انگلیسی | [csukuangfj2/sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-non-streaming](https://huggingface.co/csukuangfj2/sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-non-streaming) | — |
| **NVIDIA Parakeet TDT 0.6B v2 (int8)** | انگلیسی | [csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8) | [tar.bz2](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2) |
| **Underdog Bark 3.0 Plus (Parakeet)** | انگلیسی | [velddev/Underdog-Bark-3.0-Plus-sherpa-onnx](https://huggingface.co/velddev/Underdog-Bark-3.0-Plus-sherpa-onnx) | — |

مدل محلی دیگر `sherpa-onnx` (معماری متفاوت، غیر از `nemo_transducer`):
- **Cohere Transcribe 14-Lang (int8)**: [csukuangfj2/sherpa-onnx-cohere-transcribe-14-lang-int8-2026-04-01](https://huggingface.co/csukuangfj2/sherpa-onnx-cohere-transcribe-14-lang-int8-2026-04-01)

نمونه دانلود و استخراج (Parakeet TDT 0.6B v3 int8):

```bash
mkdir -p ~/.local/share/voice-island/models
cd ~/.local/share/voice-island/models
curl -L -O https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2
tar xf sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2
```

پوشه مدل باید شامل فایل‌های `encoder.int8.onnx`، `decoder.int8.onnx`، `joiner.int8.onnx` و `tokens.txt` باشد.

## ۲. نصب سریع (لینوکس X11)

### پیش‌نیازهای سیستم

بسته‌های `curl`، `xclip` و PortAudio را نصب کنید (نمونه اوبونتو/دبیان):

```bash
sudo apt update && sudo apt install -y curl xclip libportaudio2
```

### نصب با یک دستور (بدون نیاز به `git clone`)

```bash
curl -fsSL https://raw.githubusercontent.com/imanlangaran/local-speach-to-text/main/install.sh | bash
```

اسکریپت `install.sh` به‌طور خودکار کارهای زیر را انجام می‌دهد:
۱. آخرین نسخه باینری لینوکس را از [GitHub Releases](https://github.com/imanlangaran/local-speach-to-text/releases/latest) دانلود می‌کند.
۲. برنامه را در `~/.local/share/voice-island` نصب کرده و دستور `voice-island` را به `~/.local/bin/` لینک می‌کند.
۳. سرویس پس‌زمینه `voice-island.service` را فعال و اجرا می‌کند تا مدل همیشه در حافظه آماده باشد.
۴. در اولین اجرا فایل تنظیمات `~/.config/voice-island/config.json` را می‌سازد.

اگر مدل را در مسیر دلخواه دیگری قرار داده‌اید، تنظیمات (`voice-island settings`) را باز کرده و با دکمه **Browse…** پوشه مدل را انتخاب کنید.

## ۳. نحوه استفاده و کلیدهای میانبر

| عملیات | میانبر پیش‌فرض | دکمه / دستور خط فرمان |
| :--- | :--- | :--- |
| **شروع / توقف ضبط** | `Ctrl+Alt+Space` | `voice-island toggle` |
| **توقف و درج در مکان‌نما** | `Enter` (هنگام ضبط) | تیک / `voice-island insert` |
| **توقف و کپی در کلیپ‌بورد** | `Ctrl+Alt+C` | کپی / `voice-island copy` |
| **لغو** | `Esc` (هنگام ضبط) | بستن / `voice-island cancel` |
| **باز کردن تنظیمات** | — | آیکون اسلایدرها / `voice-island settings` |
| **بررسی وضعیت سرویس** | — | `voice-island status` |

## ۴. فایل تنظیمات (`config.json`)

تنظیمات در `~/.config/voice-island/config.json` ذخیره می‌شوند (الگو در [config.example.json](config.example.json)):

- `model_dir`: مسیر پوشه مدل شامل فایل‌های ONNX و `tokens.txt` (کاراکتر `~` به‌طور خودکار به مسیر خانه تبدیل می‌شود).
- `hotkeys.toggle_record` و `hotkeys.copy_only`: کلیدهای میانبر سراسری (مثلاً `<ctrl>+<alt>+<space>` و `<ctrl>+<alt>+c`).
- `paste.mode`: یکی از حالت‌های `auto` (تشخیص خودکار ترمینال برای `Ctrl+Shift+V` یا `Ctrl+V`)، `ctrl_v`، `ctrl_shift_v` یا `type`.
- `ui.pos_x` / `ui.pos_y`: مختصات دلخواه روی صفحه (`null` برای قرارگیری خودکار در بالای مرکز صفحه).
- `ui.width_px` / `ui.height_px`: ابعاد Dynamic Island (عرض `260–640` و ارتفاع `38–90` پیکسل).

## ۵. نسخه‌بندی

نسخه برنامه در `version.py` (`__version__`) و `pyproject.toml` ثبت شده و با دستور زیر نمایش داده می‌شود:

```bash
voice-island --version
```

تاریخچه تغییرات در [CHANGELOG.md](CHANGELOG.md) موجود است.
