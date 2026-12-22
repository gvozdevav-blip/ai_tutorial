import importlib
import json
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from openai import APIError
from pydantic import ValidationError

structured_output = importlib.import_module("examples.openai.03_structured_output")


def make_order() -> Any:
    return structured_output.OrderExtraction.model_validate(
        {
            "order_id": "ORD-2024-001",
            "status": "paid",
            "customer": {
                "name": "Zhang San",
                "email": "zhangsan@example.com",
                "phone": None,
            },
            "shipping_address": {
                "street": "Zhongguancun Street 1",
                "city": "Beijing",
                "postal_code": None,
                "country": "China",
            },
            "items": [
                {
                    "product_name": "клавиатура",
                    "quantity": 1,
                    "unit_price": "299.10",
                }
            ],
            "note": "доставка до двери",
        }
    )


def make_client(parse: Any) -> Any:
    return SimpleNamespace(responses=SimpleNamespace(parse=parse))


def make_request() -> Any:
    return SimpleNamespace(headers={}, method="POST", url="https://example.test/v1/responses")


def test_order_item_parses_unit_price_as_decimal() -> None:
    item = structured_output.OrderItem.model_validate(
        {
            "product_name": "клавиатура",
            "quantity": 1,
            "unit_price": "299.10",
        }
    )

    assert isinstance(item.unit_price, Decimal)
    assert item.unit_price == Decimal("299.10")


def test_order_schema_describes_decimal_as_number_or_string() -> None:
    schema = structured_output.OrderExtraction.model_json_schema()
    unit_price_schema = schema["$defs"]["OrderItem"]["properties"]["unit_price"]

    assert {"type": "number"} in unit_price_schema["anyOf"]
    assert {"type": "string"} in unit_price_schema["anyOf"]


@pytest.mark.parametrize(
    ("quantity", "unit_price"),
    [
        (0, "1.00"),
        (-1, "1.00"),
        (1, "-0.01"),
    ],
)
def test_order_item_rejects_invalid_quantity_and_price(quantity: int, unit_price: str) -> None:
    with pytest.raises(ValidationError):
        structured_output.OrderItem.model_validate(
            {
                "product_name": "клавиатура",
                "quantity": quantity,
                "unit_price": unit_price,
            }
        )


def test_order_rejects_empty_items() -> None:
    order_data = json.loads(make_order().model_dump_json())
    order_data["items"] = []

    with pytest.raises(ValidationError, match="хотя бы один товар"):
        structured_output.OrderExtraction.model_validate(order_data)


def test_customer_rejects_invalid_email() -> None:
    with pytest.raises(ValidationError, match="Некорректный email"):
        structured_output.Customer.model_validate(
            {
                "name": "Zhang San",
                "email": "not-an-email",
                "phone": None,
            }
        )


def test_main_prints_decimal_as_json_and_logs_success(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    logged: list[tuple[str, dict[str, Any]]] = []
    parse_calls: list[dict[str, Any]] = []
    order = make_order()

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    def fake_parse(**kwargs: Any) -> Any:
        parse_calls.append(kwargs)
        return SimpleNamespace(
            output_parsed=order,
            model="test-model",
            usage=SimpleNamespace(input_tokens=10, output_tokens=20),
        )

    monkeypatch.setattr(structured_output, "get_required_env", lambda name: "test-model")
    monkeypatch.setattr(structured_output, "build_client", lambda: make_client(fake_parse))
    monkeypatch.setattr(structured_output, "log_event", record_event)

    exit_code = structured_output.main()
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert parse_calls[0]["text_format"] is structured_output.OrderExtraction
    assert output["items"][0]["unit_price"] == "299.10"
    assert logged[0][0] == "response_ok"
    assert logged[0][1]["input_token"] == 10
    assert logged[0][1]["output_token"] == 20


def test_main_returns_one_when_no_structured_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logged: list[tuple[str, dict[str, Any]]] = []

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    def fake_parse(**kwargs: Any) -> Any:
        return SimpleNamespace(output_parsed=None, id="resp_refused", output_text="refusal")

    monkeypatch.setattr(structured_output, "get_required_env", lambda name: "test-model")
    monkeypatch.setattr(structured_output, "build_client", lambda: make_client(fake_parse))
    monkeypatch.setattr(structured_output, "log_event", record_event)

    assert structured_output.main() == 1
    assert logged[0][0] == "response_error"
    assert logged[0][1]["response_id"] == "resp_refused"
    assert logged[0][1]["output_text"] == "refusal"


def test_main_returns_one_on_schema_validation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logged: list[tuple[str, dict[str, Any]]] = []

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    def fake_parse(**kwargs: Any) -> Any:
        return structured_output.OrderExtraction.model_validate({"status": "paid"})

    monkeypatch.setattr(structured_output, "get_required_env", lambda name: "test-model")
    monkeypatch.setattr(structured_output, "build_client", lambda: make_client(fake_parse))
    monkeypatch.setattr(structured_output, "log_event", record_event)

    assert structured_output.main() == 1
    assert logged[0][0] == "response_validation_error"


def test_main_returns_one_on_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    errors: list[APIError] = []

    def fake_parse(**kwargs: Any) -> Any:
        raise APIError(
            "api error",
            request=make_request(),
            body=None,
        )

    def record_api_error(error: APIError, *, model: str, file_name: str) -> str:
        errors.append(error)
        return "api_error"

    monkeypatch.setattr(structured_output, "get_required_env", lambda name: "test-model")
    monkeypatch.setattr(structured_output, "build_client", lambda: make_client(fake_parse))
    monkeypatch.setattr(structured_output, "log_api_error", record_api_error)

    assert structured_output.main() == 1
    assert len(errors) == 1


def test_main_returns_one_when_model_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    logged: list[tuple[str, dict[str, Any]]] = []

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    def missing_model(name: str) -> str:
        raise RuntimeError(f"{name} не задан в окружении")

    monkeypatch.setattr(structured_output, "get_required_env", missing_model)
    monkeypatch.setattr(structured_output, "log_event", record_event)

    assert structured_output.main() == 1
    assert logged[0][0] == "env_error"
