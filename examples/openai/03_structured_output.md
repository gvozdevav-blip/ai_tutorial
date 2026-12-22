# Методичка: `03_structured_output.py`

Связанный модуль: [03_structured_output.py](./03_structured_output.py)

## Цель занятия

Разобрать структурированный вывод OpenAI Responses API на примере извлечения данных заказа. Учащийся должен понять, как описать ожидаемый JSON через Pydantic, как получить разобранный объект вместо обычного текста, как проверить бизнес-правила и как безопасно вывести результат.

Перед изучением желательно пройти [методичку по обычному запросу](./01_ask_ai.md).

После изучения файла учащийся должен понимать:

- зачем нужен `responses.parse()` вместо `responses.create()`;
- что делает параметр `text_format`;
- как Pydantic-модель превращается в JSON-схему для модели;
- чем `output_text` отличается от `output_parsed`;
- почему nullable-поля остаются обязательными в строгой схеме;
- зачем использовать `Decimal` для денежных значений;
- как работают `field_validator` и `model_validator`;
- как обрабатываются ошибки API и ошибки валидации;
- почему результат удобно выводить в виде многострочного JSON.

## Чем структурированный вывод отличается от обычного

| Обычный запрос | Структурированный вывод |
| --- | --- |
| Использует `responses.create()` | Использует `responses.parse()` |
| Возвращает свободный текст | Возвращает объект по заданной схеме |
| Результат читают из `output_text` | Результат читают из `output_parsed` |
| Формат ответа контролируется промптом | Формат ответа контролируется JSON-схемой |
| Нет автоматической проверки полей | Pydantic проверяет типы и бизнес-правила |
| Ошибку формата сложно обнаружить программно | Неверный ответ приводит к `ValidationError` |

`responses.parse()` — это удобная обёртка над Responses API. Она формирует JSON-схему из Pydantic-модели, передаёт её модели и затем разбирает полученный JSON в объект Python.

## Используемые технологии

| Технология | Где используется | Назначение |
| --- | --- | --- |
| Python 3.12 | Весь проект | Основной язык и среда выполнения |
| OpenAI Responses API | `responses.parse()` | Запрос со строгой JSON-схемой |
| Pydantic | `BaseModel`, `Field` | Описание структуры ответа |
| `text_format` | Вызов API | Передача Pydantic-модели как формата ответа |
| `output_parsed` | Обработка результата | Получение готового объекта `OrderExtraction` |
| `Literal` | Поле `status` | Ограничение допустимых статусов |
| `Decimal` | Поле `unit_price` | Точная работа с денежными значениями |
| `field_validator` | `Customer.email` | Проверка отдельного поля |
| `model_validator` | `OrderItem`, `OrderExtraction` | Проверка нескольких полей и списка |
| `ValidationError` | `main()` | Обработка несоответствия ответа модели схеме |
| JSON-логирование | `log_event()` | Запись результата запроса и ошибок |
| Mock-тестирование | `tests/test_structured_output.py` | Проверка без реального API |

## Модель данных

Схема состоит из четырёх классов:

| Класс | Назначение |
| --- | --- |
| `Customer` | Покупатель, email и телефон |
| `ShippingAddress` | Адрес доставки |
| `OrderItem` | Одна позиция заказа |
| `OrderExtraction` | Заказ целиком |

Иерархия вложенности:

```text
OrderExtraction
├── order_id
├── status
├── customer: Customer
│   ├── name
│   ├── email
│   └── phone
├── shipping_address: ShippingAddress
│   ├── street
│   ├── city
│   ├── postal_code
│   └── country
├── items: list[OrderItem]
│   ├── product_name
│   ├── quantity
│   └── unit_price
└── note
```

Каждое поле снабжено `description`. Описания попадают в JSON-схему и помогают модели понять смысл поля. Например, для nullable-поля явно указано, что при отсутствии данных нужно вернуть `null`.

## Схема работы

1. Читаются `MODEL`, `API_KEY` и `BASE_URL`, создаётся клиент OpenAI.
2. Pydantic-модель `OrderExtraction` передаётся в `text_format`.
3. SDK формирует строгую JSON-схему и отправляет запрос.
4. Модель возвращает JSON, соответствующий схеме.
5. SDK разбирает JSON в объект `OrderExtraction`.
6. Pydantic выполняет клиентские бизнес-валидаторы.
7. Результат берётся из `resp.output_parsed`.
8. Если результата нет, записывается диагностическое событие.
9. Успешный объект выводится как многострочный JSON.
10. Записывается событие `response_ok` с моделью, задержкой и токенами.

## Разбор по шагам

### 1. Импорты и константы

Стандартные модули отвечают за регулярное выражение, время и работу с путями. Pydantic предоставляет модели и валидаторы. `ValidationError` нужен для отдельной обработки ошибок схемы. Внутренние импорты связывают пример с общими модулями проекта.

```python
email_pattern = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
```

Это простая проверка формата email. Она не реализует весь RFC, но отсекает очевидно некорректные значения без дополнительной зависимости. Для более строгой проверки можно использовать Pydantic `EmailStr`, установив `email-validator`.

### 2. Системная инструкция

```python
SYSTEM = dedent("""
    Ты извлекаешь данные заказа из текста.
    Сохраняй исходные значения без перевода и переформулирования.
    Если значение отсутствует, верни null.
    Не выдумывай отсутствующие данные.
""").strip()
```

Для извлечения данных недостаточно сказать модели «отвечай по-русски». Важно запретить перевод исходных значений: иначе `China` может превратиться в `Китай`, а имя или адрес — быть переформулированы. Pydantic проверяет структуру и бизнес-правила, но не может восстановить данные, которые модель придумала или перевела.

### 3. Описание структуры через Pydantic

```python
class OrderItem(BaseModel):
    product_name: str = Field(description="Название товара")
    quantity: int = Field(description="Количество товара")
    unit_price: Decimal = Field(description="Цена за единицу товара")
```

Поля задают не только типы Python, но и будущую JSON-схему. SDK передаёт её модели в параметре `text_format`. Поэтому `quantity` должен быть целым числом, а `unit_price` ограничен типом `Decimal`.

`description` — часть контракта с моделью. Чем точнее описание, тем меньше неоднозначности при извлечении.

### 4. Nullable-поля и строгая схема

```python
phone: str | None = Field(description="Контактный телефон. Если не указан - null")
```

Такое поле может содержать строку или `null`, но остаётся обязательным в JSON. Это важно для строгой схемы OpenAI: модель должна явно вернуть `phone: null`, если телефона нет, а не пропустить ключ.

Поэтому здесь не указан `default=None`. Значение по умолчанию не нужно: ответ модели должен содержать все поля схемы.

### 5. Ограничение статуса через `Literal`

```python
status: Literal["pending", "paid", "shipped", "delivered", "cancelled"]
```

`Literal` превращает поле в перечисление допустимых значений. Модель не сможет вернуть произвольный статус вроде `"оплачен"` или `"unknown"`: SDK и Pydantic ожидают одно из пяти значений.

### 6. Денежные значения через `Decimal`

```python
unit_price: Decimal = Field(description="Цена за единицу товара")
```

`float` хранит числа в двоичном формате и может давать ошибки округления. Для денег важна точность, поэтому используется `Decimal`.

В JSON-схеме `Decimal` описывается как `number | string`. Модель может вернуть `299.00` числом или строкой `"299.00"`, а Pydantic преобразует значение в `Decimal`. При сериализации через `model_dump_json()` цена также выводится строкой:

```json
"unit_price": "299.00"
```

Это ожидаемое поведение: строка сохраняет точность лучше, чем JSON-число с плавающей точкой.

### 7. Бизнес-валидация

JSON-схема проверяет типы, но не все бизнес-правила. Поэтому после разбора Pydantic дополнительно проверяет данные.

Проверка email:

```python
@field_validator("email")
@classmethod
def validate_email(cls, value: str) -> str:
    if not email_pattern.fullmatch(value):
        raise ValueError("Некорректный email")
    return value
```

Проверка позиции заказа:

```python
@model_validator(mode="after")
def validate_values(self) -> Self:
    if self.quantity <= 0:
        raise ValueError("Количество товара должно быть больше нуля")
    if self.unit_price < 0:
        raise ValueError("Цена товара не может быть отрицательной")
    return self
```

Проверка непустого списка товаров:

```python
@model_validator(mode="after")
def validate_items(self) -> Self:
    if not self.items:
        raise ValueError("Заказ должен содержать хотя бы один товар")
    return self
```

`model_validator(mode="after")` получает уже созданный объект и может проверять несколько полей вместе. Все нарушения превращаются в `ValidationError`.

Важно: эти валидаторы выполняются на стороне клиента и не добавляют `minimum` или `minItems` в JSON-схему запроса. Модель получает описания, а окончательную проверку выполняет Pydantic после ответа.

### 8. Отправка запроса через `responses.parse()`

```python
resp = client.responses.parse(
    model=model,
    instructions=SYSTEM,
    input=DEFAULT_PROMPT,
    text_format=OrderExtraction,
)
```

Параметры:

- `model` — идентификатор модели;
- `instructions` — правила извлечения;
- `input` — исходный текст заказа;
- `text_format` — Pydantic-модель ожидаемого результата.

Использовать `responses.create()` с `text_format` нельзя: этот параметр относится к `parse()`. Если нужен `create()`, формат пришлось бы описывать вручную через параметр `text`.

### 9. Проверка результата разбора

```python
parsed = resp.output_parsed
if parsed is None:
    log_event(
        "response_error",
        level=logging.ERROR,
        file_name=file_name,
        model=model,
        response_id=getattr(resp, "id", None),
        output_text=resp.output_text,
        error="Модель не вернула структурированный ответ",
    )
    return 1
```

`output_parsed` имеет тип `OrderExtraction | None`. Значение `None` означает, что разобранного результата нет, например из-за отказа модели. В лог добавляются идентификатор ответа и исходный текст `output_text`, чтобы упростить диагностику.

### 10. Вывод результата

```python
print(parsed.model_dump_json(indent=2, ensure_ascii=False))
```

`model_dump_json()` сериализует Pydantic-модель в JSON. Параметры:

- `indent=2` делает вывод многострочным и читаемым;
- `ensure_ascii=False` сохраняет кириллицу и другие не-ASCII символы без escape-последовательностей.

Пример результата:

```json
{
  "order_id": "ORD-2024-001",
  "status": "paid",
  "customer": {
    "name": "Zhang San",
    "email": "zhangsan@example.com",
    "phone": null
  },
  "shipping_address": {
    "street": "Zhongguancun Street 1",
    "city": "Beijing",
    "postal_code": null,
    "country": "China"
  },
  "items": [
    {
      "product_name": "клавиатура",
      "quantity": 1,
      "unit_price": "299.00"
    }
  ],
  "note": "доставка до двери"
}
```

### 11. Логирование успешного запроса

После вывода результата записывается событие `response_ok`. В него входят:

- фактическая модель из `resp.model`;
- задержка `latency_ms`;
- количество входных и выходных токенов.

Задержка измеряется от начала запроса до окончания разбора Pydantic-модели. Токены читаются через `getattr()`, потому что конкретная реализация провайдера может не возвращать поле usage.

### 12. Обработка ошибок

Ошибки OpenAI SDK обрабатываются отдельно:

```python
except APIError as e:
    log_api_error(e, model=model, file_name=file_name)
    return 1
```

Общий обработчик определяет событие `bad_request`, `auth_error`, `rate_limit`, `connection_error`, `api_status_error` или `api_error`.

Ошибки соответствия схеме и бизнес-правилам перехватываются вторым блоком:

```python
except ValidationError as e:
    log_event(
        "response_validation_error",
        level=logging.ERROR,
        file_name=file_name,
        model=model,
        error=str(e),
    )
    return 1
```

Такой сценарий возможен, если провайдер не полностью поддерживает строгую схему или модель вернула значения, нарушающие бизнес-правила.

## Таблица итоговых статусов

| Сценарий | Событие в логе | Код |
| --- | --- | --- |
| Успешный структурированный ответ | `response_ok` | `0` |
| `output_parsed is None` | `response_error` | `1` |
| Ответ не соответствует схеме | `response_validation_error` | `1` |
| Ошибка OpenAI SDK | `bad_request`, `auth_error`, `rate_limit`, `connection_error`, `api_status_error` или `api_error` | `1` |
| Нет обязательной настройки | `env_error` | `1` |

## Запуск

```bash
uv run python -m examples.openai.03_structured_output
```

Перед запуском в `.env` должны быть заданы `API_KEY`, `BASE_URL` и `MODEL`. Провайдер должен поддерживать Responses API и структурированный JSON-вывод.

## Что наблюдать при запуске

Успешный сценарий:

- в stdout появляется многострочный JSON;
- все ожидаемые поля присутствуют;
- отсутствующие значения представлены как `null`;
- цена выводится строкой, например `"299.00"`;
- в лог записывается `response_ok`;
- код завершения процесса равен `0`.

Ошибочный сценарий:

- в лог записывается `response_error`, `response_validation_error` или событие ошибки API;
- код завершения процесса равен `1`.

## Тесты

Тесты находятся в `tests/test_structured_output.py`. Они подменяют клиент OpenAI и не требуют сети или реального API-ключа.

Проверяются сценарии:

- преобразование `unit_price` в `Decimal`;
- описание `Decimal` в JSON-схеме как `number | string`;
- успешный вывод JSON и логирование токенов;
- отсутствие `output_parsed`;
- ошибка валидации схемы;
- ошибка `APIError`;
- отсутствие переменной `MODEL`;
- нулевое и отрицательное количество;
- отрицательная цена;
- пустой список товаров;
- некорректный email.

Запуск только тестов модуля:

```bash
uv run pytest tests/test_structured_output.py -q
```

Запуск всех тестов проекта:

```bash
uv run pytest -q
```

## Вопросы для самопроверки

1. Зачем нужен `responses.parse()`, если есть `responses.create()`?
2. Как Pydantic-модель связана с JSON-схемой запроса?
3. Почему nullable-поля не получили `default=None`?
4. Чем `output_parsed` отличается от `output_text`?
5. Почему для цены выбран `Decimal`, а не `float`?
6. Почему цена в итоговом JSON выводится строкой?
7. Чем `field_validator` отличается от `model_validator`?
8. Какие проверки выполняет JSON-схема, а какие — код на Pydantic?
9. В каких случаях `main()` вернёт `1`?

## Упражнения

1. Добавьте в заказ поле `created_at` с типом `datetime` и проверьте его вывод.
2. Сделайте проверку, что сумма `quantity * unit_price` по всем позициям больше нуля.
3. Добавьте поле `currency` с допустимыми значениями через `Literal`.
4. Выведите результат в файл `order.json`, сохранив UTF-8.
5. Добавьте тест для заказа с корректной нулевой ценой и ненулевым количеством.
6. Попробуйте заменить самописную проверку email на `EmailStr` и сравните зависимости и JSON-схему.
