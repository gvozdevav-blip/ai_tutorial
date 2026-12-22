import logging
import re
import time
from decimal import Decimal
from pathlib import Path
from textwrap import dedent
from typing import Literal, Self

from openai import APIError
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from examples.common.env import get_required_env
from examples.common.logging_config import log_event
from examples.openai.api_errors import log_api_error
from examples.openai.config import build_client

file_name = Path(__file__).name
email_pattern = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

SYSTEM = dedent("""
    Ты извлекаешь данные заказа из текста.
    Сохраняй исходные значения без перевода и переформулирования.
    Если значение отсутствует, верни null.
    Не выдумывай отсутствующие данные.
""").strip()

DEFAULT_PROMPT = dedent("""
    Заказ ORD-2024-001,
    статус paid,
    покупатель Zhang San,
    email zhangsan@example.com,
    телефон не указан.
    Адрес доставки: Zhongguancun Street 1, Beijing, индекс не указан, China.
    Куплено: клавиатура 1 шт. по 299, мышь 2 шт. по 99.
    Примечание: доставка до двери.
""").strip()


class Customer(BaseModel):
    name: str = Field(description="Имя покупателя")
    email: str = Field(description="Электронная почта покупателя")
    phone: str | None = Field(description="Контактный телефон. Если не указан - null")

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not email_pattern.fullmatch(value):
            raise ValueError("Некорректный email")
        return value


class ShippingAddress(BaseModel):
    street: str = Field(description="Название улицы и номер дома")
    city: str = Field(description="Город")
    postal_code: str | None = Field(description="Почтовый индекс. Если отсутствует — null")
    country: str = Field(description="Страна или регион")


class OrderItem(BaseModel):
    product_name: str = Field(description="Название товара")
    quantity: int = Field(description="Количество товара")
    unit_price: Decimal = Field(description="Цена за единицу товара")

    @model_validator(mode="after")
    def validate_values(self) -> Self:
        if self.quantity <= 0:
            raise ValueError("Количество товара должно быть больше нуля")
        if self.unit_price < 0:
            raise ValueError("Цена товара не может быть отрицательной")
        return self


class OrderExtraction(BaseModel):
    order_id: str = Field(description="Уникальный идентификатор заказа")
    status: Literal["pending", "paid", "shipped", "delivered", "cancelled"] = Field(description="Текущий статус заказа")
    customer: Customer
    shipping_address: ShippingAddress
    items: list[OrderItem] = Field(description="Список товаров в заказе")
    note: str | None = Field(description="Примечание к заказу. Если отсутствует — null")

    @model_validator(mode="after")
    def validate_items(self) -> Self:
        if not self.items:
            raise ValueError("Заказ должен содержать хотя бы один товар")
        return self


def main() -> int:
    try:
        model = get_required_env("MODEL")
        client = build_client()
    except RuntimeError as e:
        log_event("env_error", level=logging.ERROR, file_name=file_name, error=str(e))
        return 1

    started = time.perf_counter()
    try:
        resp = client.responses.parse(
            model=model,
            instructions=SYSTEM,
            input=DEFAULT_PROMPT,
            text_format=OrderExtraction,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)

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

        print(parsed.model_dump_json(indent=2, ensure_ascii=False))

        log_event(
            "response_ok",
            level=logging.INFO,
            file_name=file_name,
            model=resp.model,
            latency_ms=latency_ms,
            input_token=getattr(resp.usage, "input_tokens", None),
            output_token=getattr(resp.usage, "output_tokens", None),
        )
        return 0
    except APIError as e:
        log_api_error(e, model=model, file_name=file_name)
        return 1

    except ValidationError as e:
        log_event(
            "response_validation_error",
            level=logging.ERROR,
            file_name=file_name,
            model=model,
            error=str(e),
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
