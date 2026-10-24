# Парсер документации Python и PEP

Проект собирает информацию с официальных сайтов документации
Python и Python Enhancement Proposals.

## Возможности

Парсер поддерживает режимы:

- `whats-new` — список изменений в версиях Python;
- `latest-versions` — список версий документации;
- `download` — загрузка архива документации;
- `pep` — подсчёт документов PEP по статусам.

Результаты можно вывести в терминал, оформить таблицей или
сохранить в CSV-файл.

## Установка

Клонировать репозиторий:

```bash
git clone https://github.com/Z1R0Vin/bs4_parser_pep.git
cd bs4_parser_pep
```

Создать и активировать виртуальное окружение:

```bash
python3 -m venv venv
source venv/bin/activate
```

Для Windows:

```bash
source venv/Scripts/activate
```

Установить зависимости:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Запуск

Показать справку:

```bash
python src/main.py --help
```

Запустить парсер PEP:

```bash
python src/main.py pep
```

Вывести результат красивой таблицей:

```bash
python src/main.py pep -o pretty
```

Сохранить результат в CSV:

```bash
python src/main.py pep -o file
```

Очистить кеш перед запуском:

```bash
python src/main.py pep -c
```

## Тестирование

Из корневой директории проекта:

```bash
pytest
```

## Автор
Лисицын Илья
Email: ilya.fox.07@inbox.ru
