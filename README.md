# Drama 3 Audiobook Studio

**Русский** · [English](README.en.md)

Локальное Windows-приложение для озвучивания аудиокниг моделью **Fish Audio Drama 3** через `llama.cpp`. На входе `.txt`, `.fb2`, `.fb2.zip`; на выходе — по MP3-файлу на главу. Текст не отправляется в облако.

![Windows](https://img.shields.io/badge/OS-Windows%2010%2064--bit-blue) ![release](https://img.shields.io/badge/release-v0.1.3-green) ![license](https://img.shields.io/badge/code-MIT-lightgrey)

## Минимальные требования

| Компонент | Минимум | Рекомендуется |
|---|---|---|
| ОС | Windows 10 64-bit | Windows 11 64-bit |
| Видеокарта | NVIDIA 12 GB VRAM — работает, но в разы медленнее | **NVIDIA 16 GB VRAM** (RTX 4060 Ti / 5060 Ti и т.п.) |
| RAM | 16 GB | 32 GB |
| Диск | ~40 GB свободно (модели + runtime + выходные MP3) | SSD |
| Сеть | нужна только при первом запуске (скачивание runtime и моделей) | — |

Без NVIDIA-карты приложение скачает CPU-сборку llama.cpp: оно запустится, но генерация будет очень медленной. Автоматический выбор CUDA-варианта:
- compute capability ≥ 8.9 (RTX 40/50) → CUDA 13.5;
- Compute capability 7.5–8.6 (GTX 16xx / RTX 20/30) → CUDA 12.4;
- нет NVIDIA → CPU-сборка.

## Что умеет

- Пакетная обработка папки книг (рекурсивно).
- Нарезка по главам (секции fb2, маркеры «Глава N», «Chapter…»), иначе на куски по 50 КБ.
- Внутри главы текст дополнительно режется на куски ~1200 знаков: на длинном промпте Drama 3 начинает галлюцинировать в конце. Куски склеиваются обратно в **один MP3 на главу**.
- Клонирование голоса по референсному WAV из папки `voices/` + транскрипту.
- Выбор бэкбона и mmproj, параметры сэмплирования, MP3 CBR 64–192 kbps или VBR LAME.
- Предпросмотр книг, ETA, RTF, сохранение настроек в браузере; кнопка «Выход» корректно завершает процесс и останавливает llama-server.
- Интерфейс и `README.html` переключаются между RU/EN кнопкой в правом верхнем углу; по умолчанию русский.

## Быстрый старт (Windows)

1. Скачайте `Drama3Audiobook.exe` из [релиза v0.1.3](https://github.com/vladshup/drama3-audiobook-studio/releases/tag/v0.1.3).
2. При первом запуске рядом с exe появится `README.html` — откройте его в браузере: там есть та же инструкция и ссылки на модели (файл создаётся один раз и не перезаписывается).
3. Скачайте модели в папку `models/` рядом с exe:

| Файл | Размер | Ссылка |
|---|---:|---|
| `drama3-apex-25tight.gguf` | 10.3 ГБ | [скачать](https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-25tight.gguf) |
| `drama3-apex-26k.gguf` | 11.1 ГБ | [скачать](https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/drama3-apex-26k.gguf) |
| `mmproj-drama3-q8_0.gguf` | 2.0 ГБ | [скачать](https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q8_0.gguf) |
| `mmproj-drama3-q4_k.gguf` | 1.5 ГБ | [скачать](https://huggingface.co/vladshup/drama3-apex-gguf/resolve/main/mmproj-drama3-q4_k.gguf) |

   Достаточно одного бэкбона и одного mmproj; второй бэкбон нужен только для сравнения на слух.

**Если VRAM меньше 16 ГБ:** Drama 3 может не поместиться. Проверенный вариант — более лёгкая **Fish Audio S2 Pro** в GGUF: [prithivMLmods/s2-pro-GGUF](https://huggingface.co/prithivMLmods/s2-pro-GGUF/tree/main). В репозитории есть `s2-pro.Q4_K_M.gguf` (~2.5 ГБ), `s2-pro.Q5_K_M.gguf` (~2.9 ГБ) и `s2-pro.mmproj-bf16.gguf` (~2.05 ГБ); llama.cpp/llama-tts поддерживает S2 Pro, теги `<|speaker:N|>` и клонирование голоса. Выберите эти файлы в списках модели/mmproj — приложение различает mmproj по имени файла.

4. Создайте папку `voices/` рядом с exe и положите туда референсный WAV (например `male/M4.wav`) и рядом `M4.txt` с его транскриптом. В интерфейсе есть поля папок мужских и женских голосов (`male/` и `female/` по умолчанию); списки показывают WAV только из выбранной папки, но путь можно заменить на любой другой. Кнопки «Послушать» просто проигрывают выбранный WAV-файл, без запуска модели. Папки `models/`, `voices/`, `books_in/`, `books_out/` приложение создаст само при первом запуске, если их нет.
5. Запустите `Drama3Audiobook.exe`. При первом запуске он **сам скачает runtime** (llama.cpp + CUDA + FFmpeg, ~1–1.5 ГБ) в папку `runtime/` — отдельно запускать `fetch_runtime.ps1` не нужно. Прогресс виден в правом верхнем углу интерфейса.
6. Откройте `http://127.0.0.1:8765` (обычно открывается автоматически), выберите входную/выходную папки, модель, голос и нажмите «Начать озвучивание».

> Ручная загрузка runtime для продвинутых пользователей осталась в `tools\fetch_runtime.ps1`.

## Сборка из исходников

```bat
python -m pip install -r requirements.txt
build.bat
```

`build.bat` собирает `dist\Drama3Audiobook.exe` через PyInstaller; UI встраивается в exe.

Запуск без сборки:

```bat
set DRAMA3_HOME=C:\path\to\data
set DRAMA3_LLAMA_DIR=C:\path\to\llama\bin
python app\server.py
```

## Дефолты и почему они такие

| Параметр | Значение | Почему |
|---|---|---|
| backend | `llama-server /tts` | модель грузится один раз, а не на каждый кусок |
| temperature | 1.0 | рекомендация Fish Audio |
| top_p | 1.0 | не переопределяем сэмплирование аудиокодека: значения Fish Audio (0.9/30) относятся к их SGLang/vLLM и на GGUF давали ошибки в ударениях |
| top_k | 0 | то же — локальная модель сэмплирует кадры своими настройками |
| n_predict | 3500 | у Fish Audio `max_new_tokens=500` — для коротких стримов (~23 с); наши куски ~1200 знаков при 500 обрезаются |
| repeat_penalty | 1.05 | лёгкая защита от «бугу-гу» зацикливаний |
| mmproj | `mmproj-drama3-q8_0.gguf` | на 16 ГБ VRAM работает и даёт качество выше q4_k |
| MP3 | 128 kbps CBR | можно изменить в UI (64–192 или VBR) |

## Диалоги на два голоса

Как в TinyVanya: поставьте `♂` (мужской) или `♀` (женский) в начале реплики. Метка снимается, фрагмент озвучивается выбранным для неё референсом; реплики без метки идут голосом `♂`. В интерфейсе — два селектора голосов и два транскрипта. На выходе по-прежнему один MP3 на главу. Разметку реплик по голосам делает утилита [PreBook](https://github.com/vladshup/PreBook).

## Важное про качество

- Встроенных фиксированных голосов у Drama 3 нет: `<|speaker:N|>` сэмплирует голос. Для стабильности используйте клонирование из `voices/`.
- Длинный промпт (>1500 знаков) ломает генерацию — приложение режет главы на ~1200 знаков.
- На стыках кусков возможны щелчки: это компромисс между корректностью текста и скоростью.

## Структура

```
app/                     backend FastAPI + UI
  server.py              HTTP API, дефолты, запуск uvicorn
  runtime_manager.py     автозагрузка llama.cpp/FFmpeg при первом запуске
  job_manager.py         очередь задач, ETA, RTF, нарезка глав
  tts_client.py          llama-server /tts и llama-tts CLI, ffmpeg
  book_parser.py         парсер txt/fb2/fb2.zip и нарезка
  config.py              пути и дефолты
  static/                index.html, app.js, styles.css
tools/
  fetch_runtime.ps1      ручная загрузка llama.cpp + ffmpeg
  make_map.py            генератор APEX-карт квантования
  make_calib2.py         сборка imatrix-калибровки
  parse_fb2.py           диагностика fb2
Drama3Audiobook.spec     конфиг PyInstaller
build.bat               сборка exe
```

## Лицензии

Код приложения — MIT ([LICENSE](LICENSE)). Модели — производные от `fishaudio/drama-3` по **Fish Audio Community License v1.0**; см. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) и [репозиторий моделей](https://huggingface.co/vladshup/drama3-apex-gguf). Хостинг-сервис генерации речи этой лицензией не разрешён.
