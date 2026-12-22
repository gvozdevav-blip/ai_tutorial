from os import getenv


def get_required_env(name: str) -> str:
    value = getenv(name)
    if not value:
        raise RuntimeError(f"{name} не задан в окружении")
    return value
