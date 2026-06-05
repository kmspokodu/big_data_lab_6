**Repository Purpose**

Этот репозиторий содержит скрипт обучения KMeans на спарке и все необходимые зависимости и инструкции для запуска.

**Проекты**: `kmeans.py` (KMeans на OpenFoodFacts CSV), `wordcount.py` (простая обработка текста),

**Quick Start**

1. Установить зависимости и подготовить данные:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Скачать en.openfoodfacts.org.products.csv с https://world.openfoodfacts.org/data


2. Запуск WordCount (локально через Spark):

```bash
spark-submit wordcount.py
```

3. Запуск KMeans (рекомендуется через `spark-submit`):

```bash
spark-submit kmeans.py
```

## Redis integration

В этой версии данные передаются через Redis:
 - `wordcount.py` выгружает строки из `input.txt` в Redis List и загружает их из Redis для подсчёта.
 - `kmeans.py` выгружает выбранные признаки из CSV в Redis List и загружает их из Redis для обучения.
 - Результаты работы сохраняются обратно в Redis: hash для `wordcount`, list JSON-объектов для `kmeans`.

### Протокол взаимодействия

	- `source:<model_name>:meta` — метаданные источника данных, включая `type`, `path`, `status`.
	- `source:<model_name>:lines` — Redis List строк для `wordcount`.
	- `source:<model_name>:rows` — Redis List JSON-объектов признаков для `kmeans`.
	- `result:<model_name>:hash` — Redis Hash с результатами подсчёта слов.
	- `result:<model_name>:list` — Redis List JSON-объектов с центрами кластеров и метрикой силуэта.

## Docker / Docker Compose

1. Запустить контейнеры Redis и приложение:

```bash
docker compose up -d
```

2. Перейти в контейнер приложения:

```bash
docker exec -it big_data_app bash
```

3. Запустить модель внутри контейнера:

```bash
spark-submit wordcount.py
spark-submit kmeans.py
```

