import httpx
from app.core.config import get_settings

settings = get_settings()

url = "https://api.indiankanoon.org/search/"

headers = {
    "Authorization": f"Token {settings.INDIAN_KANOON_API_TOKEN}",
    "Accept": "application/json",
}

data = {
    "formInput": "Article 21",
    "pagenum": 0,
}

try:
    response = httpx.post(
        url,
        headers=headers,
        data=data,
        timeout=20
    )

    print("Status:", response.status_code)
    print("Response:", response.text[:1000])

except Exception as e:
    print("Error:", repr(e))