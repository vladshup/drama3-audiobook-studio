# Drama 3 Audiobook Studio

Локальное Windows-приложение для озвучивания аудиокниг моделью **Fish Audio Drama 3** через `llama.cpp`. На входе `.txt`, `.fb2`, `.fb2.zip`; на выходе — по MP3-файлу на главу. Всё считается на вашей видеокарте, текст никуда не уходит.

![status](https://img.shields.io/badge/platform-Windows-blue) ![license](https://img.shields.io/badge/code-MIT-green)

## Что умеет

- Пакетная обработка папки книг (рекурсивно).
- Нарезка по главам (секции fb2, маркеры «Глава N», «Chapter…»), иначе на куски по 50 КБ.
- Внутри главы текст дополнительно режется на куски ~1200 знаков: на длинном промпте Drama 3 начинает галлюцинировать в конце. Куски склеиваются обратно в **один MP3 на главу**.
- Клонирование голоса по референсному WAV + транскрипту; список голосов — из папки `Voices`.
- Выбор бэкбона и mmproj, параметры сэмплирования, формат MP3 (CBR 64–192 kbps или VBR LAME).
- Предпросмотр книг, прогресс, ETA и RTF; настройки запоминаются в браузере.

## Быстрый старт (Windows)

1. Скачайте `Drama3Audiobook.exe` из раздела Releases (или соберите сами — см. ниже).
2. Положите рядом с exe папки:
   - `models/` — GGUF бэкбон и `mmproj-*.gguf` (скачать можно [здесь](https://huggingface.co/vladshup/drama3-apex-gguf));
   - `Voices/` — референсные WAV и соседние `.txt` с транскриптами.
3. Запустите `tools\fetch_runtime.ps1` — он скачает `runtime\llama` (llama.cpp + CUDA) и `runtime\ffmpeg`.
4. Запустите `Drama3Audiobook.exe`. Откроется браузер с `http://127.0.0.1:8765`; если не открылся — откройте вручную.
5. В интерфейсе выберите входную/выходную папки, модель, голос и нажмите «Начать озвучивание».

> Новые GGUF-модели и служебные файлы: <https://huggingface.co/vladshup/drama3-apex-gguf>

## Сборка из исходников

```bat
python -m pip install -r requirements.txt
build.bat
```

`build.bat` собирает один `dist\Drama3Audiobook.exe` через PyInstaller. Статический UI ([`app/static`](app/static)) встраивается в exe.

Для запуска без сборки:

```bat
set DRAMA3_HOME=C:\path\to\data
set DRAMA3_LLAMA_DIR=C:\path\to\llama\bin
python app\server.py
```

Переменные `DRAMA3_HOME` и `DRAMA3_LLAMA_DIR` нужны, только если данные/рантайм лежат не рядом с exe.

## Дефолты и почему они такие

| Параметр | Значение | Почему |
|---|---|---|
| backend | `llama-server /tts` | модель грузится один раз, а не на каждый кусок |
| temperature | 1.0 | рекомендация Fish Audio |
| top_p | 0.9 | рекомендация Fish Audio |
| top_k | 30 | рекомендация Fish Audio |
| n_predict (max_new_tokens) | 3500 | у Fish Audio 500 — для коротких стримов (~23 с); наши куски ~1200 знаков требуют больше, иначе текст обрежется |
| mmproj | `mmproj-drama3-q8_0.gguf` | на 16 ГБ VRAM работает и даёт качество выше q4_k |
| MP3 | 128 kbps CBR | можно изменить в UI (64–192 или VBR) |

## Важное про качество

- Встроенных фиксированных голосов у Drama 3 нет: `<|speaker:N|>` сэмплирует голос. Для стабильности используйте клонирование из `Voices/`.
- Длинный промпт (>1500 знаков) ломает генерацию — поэтому приложение режет главы на ~1200 знаков.
- На стыках кусков возможны щелчки. Это компромисс между корректностью текста и скоростью.

## Структура

```
app/                     backend FastAPI + UI
  server.py              HTTP API, дефолты, запуск uvicorn
  job_manager.py         очередь задач, ETA, RTF, нарезка глав
  tts_client.py          llama-server /tts и llama-tts CLI, ffmpeg
  book_parser.py         парсер txt/fb2/fb2.zip и нарезка
  config.py              пути и дефолты
  static/                index.html, app.js, styles.css
tools/
  fetch_runtime.ps1      загрузка llama.cpp + ffmpeg
  make_map.py            генератор APEX-карт квантования
  make_calib2.py         сборка imatrix-калибровки
  parse_fb2.py           диагностика fb2
Drama3Audiobook.spec     конфиг PyInstaller
build.bat               сборка exe
```

## Лицензии

Код приложения — MIT ([LICENSE](LICENSE)). Модели — производные от `fishaudio/drama-3` и распространяются по **Fish Audio Community License v1.0**; см. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) и репозиторий моделей на Hugging Face. Хостинг-сервис (предоставление генерации речи сторонним пользователям) этой лицензией не разрешён.
