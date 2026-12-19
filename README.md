# Голосовой ассистент стоматологии

[![hexlet-check](https://github.com/Obolduy/test-program-please-ignore-llm-lvl2-project-461/actions/workflows/hexlet-check.yml/badge.svg)](https://github.com/Obolduy/test-program-please-ignore-llm-lvl2-project-461/actions)

Соберите голосового ассистента стоматологической клиники на локальных моделях. Он распознаёт речь пациента, отвечает на типовые вопросы готовыми заготовками, остальное отдаёт малой LLM и озвучивает ответ. Запись к врачу, перенос и отмену ассистент выполняет в фоне и подтверждает голосом, прежде чем менять расписание.

Учебный проект Хекслета: https://ru.hexlet.io/programs/test-program-please-ignore-llm-lvl2
Как это должно работать: https://files.hexlet.app/a/vy1cwb

## Стек

- Python

## Установка

Нужны [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com/), git и ffmpeg. Python 3.14 uv скачает сам.

```bash
git clone https://github.com/Obolduy/test-program-please-ignore-llm-lvl2-project-461.git
cd test-program-please-ignore-llm-lvl2-project-461
make setup
make install-asr
make models
cp .env.example .env
```

`make install-asr` ставит PyTorch и GigaAM, `make models` скачивает голос Piper и модели Ollama. Веса GigaAM загрузятся при первом запуске ассистента. Во время работы Ollama должна быть запущена.

## Использование

Мок клиники и ассистент запускаются в разных терминалах:

```bash
make stand
make api
```

Мок отвечает на порту 8100, ассистент на порту 8000. Отправить ему запись можно так:

```bash
curl -F session_id=s1 -F audio=@data/asr/asr02.wav http://127.0.0.1:8000/turns
```

Чтобы поговорить голосом, запустите `make demo` и откройте http://127.0.0.1:8300.

### Проверки

```bash
make lint
make test
```

Для smoke-проверок ассистент запускается с готовыми расшифровками вместо GigaAM:

```bash
ASR_PROVIDER=fixture make api
make smoke
```

Сценарии разговора идут на настоящем распознавании, с обычным `make api`:

```bash
make scenarios
```

Другие замеры: `make wer` считает точность распознавания, `make threshold` подбирает порог близости заготовок.

Отчеты: [распознавание](docs/asr.md), [приемка](docs/acceptance.md).

---

<details>
<summary>Автоматические тесты Хекслета</summary>

Тесты запускаются на каждый коммит. За запуск отвечает файл `.github/workflows/hexlet-check.yml` — не удаляйте и не переименовывайте ни его, ни репозиторий.

</details>

## О Хекслете

[Хекслет](https://ru.hexlet.io/) — школа программирования: авторские программы обучения с практикой, поддержкой наставников и реальными проектами, которые остаются в резюме. Этот репозиторий — один из таких проектов.
