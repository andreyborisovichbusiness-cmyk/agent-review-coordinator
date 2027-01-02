# Agent Coordinator

[![PyPI](https://img.shields.io/pypi/v/agent-review-coordinator?label=PyPI&color=187257)](https://pypi.org/project/agent-review-coordinator/)
[![Python](https://img.shields.io/pypi/pyversions/agent-review-coordinator)](https://pypi.org/project/agent-review-coordinator/)
[![CI](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/actions/workflows/ci.yml)
[![GitHub downloads](https://img.shields.io/github/downloads/andreyborisovichbusiness-cmyk/agent-review-coordinator/total?label=GitHub%20downloads&color=187257)](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases)
[![MIT](https://img.shields.io/github/license/andreyborisovichbusiness-cmyk/agent-review-coordinator)](LICENSE)

Координатор запускает независимые проверки параллельно. Одинаковые запросы к одной версии документа могут использовать общий вызов. При смене версии или состава команды поздний ответ теряет силу.

[Попробовать модель в браузере](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/lab/?lang=ru) · [Сайт проекта](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/?lang=ru) · [Видео за 40 секунд](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/?lang=ru#demo) · [Руководство](docs/guide.md) · [Версия 0.3.2](CHANGELOG.md) · [English](README.md)

[Почему остановился редактор?](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/lab/?scene=workflow&lang=ru) · [Результаты и воспроизводимые замеры 0.3.2](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/results/?lang=ru)

## Запуск

В виртуальном окружении с Python 3.11 или новее установите пакет с [PyPI](https://pypi.org/project/agent-review-coordinator/). Базовая версия работает локально без ключа API.

```sh
python -m pip install agent-review-coordinator
agent-coordinator demo
agent-coordinator studio --lang ru --open
```

В демо два запроса используют общий вызов. Пока идёт проверка, меняется время открытия музея. В результате поле `current` содержит `10:00`, хотя старый ответ приходит последним. Следующая команда откроет Studio с примером документа. Для остановки нажмите Ctrl+C в терминале.

[![Как Studio проверяет путеводитель и измеряет число вызовов](docs/media/poster.jpg)](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/?lang=ru#demo)

[Скачать MP4](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/media/demo.mp4) · [Текст видео](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/?lang=ru#transcript) · [Сравнить число вызовов](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/?lang=ru#benchmark)

Для команд с файлами из `examples/` клонируйте [репозиторий](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator) или распакуйте [исходный архив](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases/tag/v0.3.2). Выполняйте эти команды в корне проекта. Для установки из исходников используйте `python -m pip install .`. В Windows можно открыть Studio прямо из папки проекта через `start-studio.cmd`.

[Задачи для первого вклада](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) · [Поделиться опытом интеграции](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/issues/new?template=integration.md)

[Пример без клонирования репозитория](docs/guide.md#empty-directory-walkthrough) · [Отмена одного запроса](docs/guide.md#cancel-one-caller) · [Как получить статистику без фрагментов текста](docs/guide.md#shareable-counts)

## Первая проверка

Кнопки «Предыдущее событие» и «Следующее событие» ставят воспроизведение на паузу и позволяют пройти отчёт по одному шагу. На узком экране они показаны стрелками.

1. Откройте текстовый файл UTF-8 объёмом до 64 000 байт или вставьте текст. Пример путеводителя уже загружен.
2. Выберите проверку дат, ссылок или ясности текста. Редактор может собрать замечания в общий вывод.
3. Нажмите **Проверить текст** или Ctrl+Enter. В примере найдутся неоднозначная дата и пустой адрес ссылки. В длинной строке фрагмент с ошибкой ссылки сдвигается к первому незаполненному адресу. Раскройте вывод каждого исполнителя, чтобы увидеть его ограничения.
4. После изменения текста отчёт сбрасывается. Нажмите **Скачать сценарий**, чтобы сохранить только состав задачи и зависимости после проверки. Кнопка **Скачать JSON** сохраняет также замечания и цитаты.
5. Нажмите **Смена версии**, чтобы воспроизвести ситуацию с запоздалым ответом на старую версию.

В браузере работают локальные правила без обращения к языковым моделям. Документ обрабатывается в памяти. После перезагрузки страницы введённый текст теряется.

## Примеры интеграции

[Проверка Markdown перед коммитом](docs/guide.md#check-staged-markdown-before-a-commit)
доступна из Git. Она находит ссылки-заглушки в версии, подготовленной к коммиту,
даже если в редакторе их уже исправили.

Три [примера для фреймворков](examples/frameworks.md) работают на вымышленных данных без ключа API.

- [LangGraph](examples/frameworks.md#langgraph) проводит одну общую проверку для предпросмотра и экспорта.
- [CrewAI](examples/frameworks.md#crewai) задерживает черновик до успешной проверки дат и ссылок.
- [AutoGen Core](examples/frameworks.md#autogen) отклоняет запоздалый ответ после правки текста.

### Примеры для отдельных проектов

- [Crewplane](examples/crewplane_brief.md) проверяет даты и ссылки в задании перед этапом `change.scope`. Можно проверить свой файл или запустить четыре этапа во временном проекте с имитаторами.
- [VanGong](examples/vangong_review.md) показывает, что произойдёт, если автор исправит текст во время проверки. Можно сравнить две редакции или проверить модели API на временной таблице SQLite в памяти.

Оба примера по умолчанию работают локально на вымышленных данных. Инструкции для разработчиков написаны на английском.

Скачайте [crewplane-brief.zip](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases/download/v0.2.1/crewplane-brief.zip) или [vangong-review.zip](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases/download/v0.2.1/vangong-review.zip) и сверьте [контрольные суммы](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases/download/v0.2.1/integration-SHA256SUMS.txt). Запустите выбранный архив напрямую на Python 3.11 или новее.

```sh
python -I crewplane-brief.zip
python -I vangong-review.zip
```

Добавьте `--test` к команде для запуска шести встроенных тестов.

## Работа агентов

На шкале видны начало и конец каждого вызова, длительность и результат. В строке редактора указаны его зависимости. Если проверка не удалась, на шаге блокировки Studio показывает, какой именно вход помешал редактору продолжить работу. При перемотке назад эта подсказка исчезает. Кнопка **Воспроизвести** показывает события по порядку в замедленном темпе. С помощью ползунка можно перейти к любому событию. Ширина полосы соответствует измеренному времени работы исполнителя.

Сохраните отчёт командной строки и выберите **Открыть отчёт** в Studio. Отчёт можно просмотреть и после запуска через SDK. Повторных вызовов не будет.

```sh
agent-coordinator review examples/guide.md --plan examples/review.json --lang ru --json > review-v1.json
```

## Экономия вызовов

[Замеры за 100 раундов, исходные JSON и отчёты трёх участников](docs/measurements/0.3.0/README.md).
[Как подключить проверку Markdown в GitHub Actions](docs/measurements/0.3.0/README.md#try-it-in-another-repository).

Нажмите **Экономия вызовов** или запустите `agent-coordinator benchmark`. Для сохранения результатов используйте `agent-coordinator benchmark --rounds 10 --json`.

| Сценарий за 10 раундов | Напрямую | Через координатор | Экономия |
|---|---:|---:|---:|
| Разные запросы | 120 | 120 | 0% |
| Две одинаковые копии одновременно | 120 | 60 | 50% |
| Четыре одинаковые копии одновременно | 120 | 30 | 75% |
| Четыре повтора после завершения предыдущих | 120 | 120 | 0% |

В каждом сценарии программа вызывает локальных исполнителей сначала напрямую, затем через координатор. Она сравнивает отчёты для каждого запроса. Экономия возможна, пока одинаковые запросы выполняются одновременно. Стоимость API, число токенов и ускорение здесь не измеряются.

## Командная строка

```sh
agent-coordinator demo
agent-coordinator review examples/guide.md --lang ru
agent-coordinator review examples/guide.md --plan examples/review.json --lang ru --json
agent-coordinator review examples/guide.md --plan workflow.json --lang ru --max-calls 4
```

Последняя команда предполагает, что сохранённый из интерфейса сценарий `workflow.json` находится в текущей папке. Встроенный предел командной строки составляет три вызова. Для трёх проверок и редактора укажите четыре.

Если обязательная проверка не удалась, в текстовом отчёте рядом с заблокированным шагом видна причина, например `[summary] blocked (blocked by links)`. В [локальном примере](examples/blocked_review.py) проверка дат завершается успешно, а проверка ссылок останавливает редактора. Выполните `python examples/blocked_review.py > blocked.json`, нажмите **Открыть отчёт** в Studio и выберите этот файл. Перемотайте запись до конца, чтобы увидеть причину блокировки.

## Свои агенты и модели

[Пример на Python](examples/agents.py) показывает, как подключить собственных исполнителей. Каждому передаются исходный текст, вопрос и отчёты только его прямых предшественников. Зависимые шаги не запускаются, если обязательный предшественник завершился ошибкой.

Для OpenAI предусмотрено [отдельное расширение](docs/guide.md#openai). Команда отправит документ и нужные отчёты в API только при явном выборе провайдера, модели и флага `--allow-remote`. За эти вызовы возможна плата. Число вызовов не задаёт предельную сумму расхода. Ключи нельзя вносить в сценарии или исходный код.

Координатор работает в одном процессе. Для длительного хранения результатов, очередей после перезапуска и управления правами нужна внешняя система. Проверяйте источники до принятия решений.

## OpenAI Agents SDK

Установите расширение командой `python -m pip install "agent-review-coordinator[agents]"`. Задайте ключ через переменную окружения `OPENAI_API_KEY` и замените `MODEL_ID` на доступную вам модель с поддержкой структурированных ответов. Следующая команда отправляет пример в OpenAI и может повлечь расходы.

```sh
agent-coordinator review examples/guide.md --plan examples/review.json --provider agents --model MODEL_ID --allow-remote --lang ru --max-calls 3 --json > review-v1.json
```

Координатор передаёт каждому агенту текст и отчёты только прямых предшественников. На один шаг отведён один ход SDK, инструменты и отправка трассировок SDK выключены. При отказе модели зависимые шаги блокируются. Для воспроизведения локальной шкалы времени откройте полученный JSON в Studio. Отчёт может содержать цитаты из документа.
