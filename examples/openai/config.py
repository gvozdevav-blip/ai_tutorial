from dotenv import load_dotenv
from openai import OpenAI

from examples.common.env import get_required_env

load_dotenv()


def build_client() -> OpenAI:
    return OpenAI(
        api_key=get_required_env("API_KEY"),
        base_url=get_required_env("BASE_URL"),
        timeout=30,
        max_retries=3,
    )
