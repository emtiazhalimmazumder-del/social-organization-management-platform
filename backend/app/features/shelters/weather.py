"""Weather from WeatherAPI.com, turned into disaster-preparedness advice."""
import logging
import time

import httpx

from ...core.config import settings

WEATHER_URL = "https://api.weatherapi.com/v1/forecast.json"
CACHE_SECONDS = 600  # saves the free monthly quota
_cache: dict[str, tuple[float, dict]] = {}
log = logging.getLogger("uvicorn.error")


class WeatherError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def _icon(condition: dict) -> str:
    icon = condition.get("icon", "")
    return "https:" + icon if icon.startswith("//") else icon


def get_weather(query: str) -> dict:
    """`query` is "lat,lng" or a place name."""
    if not settings.weather_api_key:
        raise WeatherError("Weather is not configured yet (WEATHER_API_KEY is empty)", 503)
    cached = _cache.get(query)
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]

    params = {"key": settings.weather_api_key, "q": query, "days": 3, "alerts": "yes", "aqi": "no"}
    try:
        response = httpx.get(WEATHER_URL, params=params, timeout=10)
        data = response.json()
    except (httpx.HTTPError, ValueError) as error:
        # The error text can contain the request address with the key, so only its type is logged.
        log.warning("Weather request failed: %s", type(error).__name__)
        raise WeatherError("Could not reach the weather service") from None
    if response.status_code != 200:
        message = data.get("error", {}).get("message", "Weather service error")
        raise WeatherError(message, 404 if response.status_code == 400 else 502)

    current = data["current"]
    days = [
        {
            "date": d["date"],
            "condition": d["day"]["condition"]["text"],
            "icon": _icon(d["day"]["condition"]),
            "max_temp_c": d["day"]["maxtemp_c"],
            "min_temp_c": d["day"]["mintemp_c"],
            "rain_mm": d["day"]["totalprecip_mm"],
            "rain_chance": d["day"].get("daily_chance_of_rain", 0),
            "max_wind_kph": d["day"]["maxwind_kph"],
        }
        for d in data["forecast"]["forecastday"]
    ]
    result = {
        "location": f"{data['location']['name']}, {data['location']['country']}",
        "current": {
            "condition": current["condition"]["text"],
            "icon": _icon(current["condition"]),
            "temp_c": current["temp_c"],
            "feels_like_c": current["feelslike_c"],
            "humidity": current["humidity"],
            "wind_kph": current["wind_kph"],
        },
        "forecast": days,
        "official_alerts": [
            {"headline": a.get("headline") or a.get("event", "Weather alert"), "description": a.get("desc", "")}
            for a in data.get("alerts", {}).get("alert", [])
        ],
        "advice": preparedness_advice(days),
    }
    _cache[query] = (time.monotonic(), result)
    return result


def preparedness_advice(days: list[dict]) -> list[dict]:
    """Simple rules over the 3-day forecast. Highest risk first."""
    if not days:
        return []
    rain = max(d["rain_mm"] for d in days)
    wind = max(d["max_wind_kph"] for d in days)
    heat = max(d["max_temp_c"] for d in days)
    thunder = any("thunder" in d["condition"].lower() for d in days)
    advice = []

    if wind >= 50:
        advice.append({
            "level": "high" if wind >= 89 else "medium",
            "title": f"Strong wind up to {wind:.0f} km/h: cyclone preparedness",
            "tips": ["Know the way to your nearest shelter", "Secure roofs, windows and loose objects",
                     "Keep phones charged and keep a torch ready"],
        })
    if rain >= 50:
        advice.append({
            "level": "high" if rain >= 100 else "medium",
            "title": f"Heavy rain up to {rain:.0f} mm in a day: flood preparedness",
            "tips": ["Move documents and valuables to a high place", "Store drinking water and dry food",
                     "Avoid walking or driving through flood water"],
        })
    if heat >= 36:
        advice.append({
            "level": "high" if heat >= 40 else "medium",
            "title": f"Heat up to {heat:.0f} C",
            "tips": ["Drink water often", "Avoid direct sun at midday", "Check on children and elderly people"],
        })
    if thunder:
        advice.append({
            "level": "medium",
            "title": "Thunderstorms expected: lightning safety",
            "tips": ["Stay indoors during thunder", "Keep away from open fields, water and tall trees"],
        })
    if not advice:
        advice.append({
            "level": "low",
            "title": "No severe weather expected in the next 3 days",
            "tips": ["Keep an emergency kit ready", "Save the phone number of your nearest shelter"],
        })
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(advice, key=lambda a: order[a["level"]])
