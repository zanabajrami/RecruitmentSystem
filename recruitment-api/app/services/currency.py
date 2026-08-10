import httpx
from typing import Optional, Dict
from datetime import datetime, timedelta
import re

class CurrencyService:
    API_URL = "https://open.er-api.com/v6/latest/EUR"
    _cached_rates: Optional[Dict[str, float]] = None
    _last_fetched: Optional[datetime] = None
    CACHE_DURATION = timedelta(hours=1)

    @classmethod
    async def get_exchange_rates(cls) -> Dict[str, float]:
        """
        Asynchronously fetches exchange rates with in-memory caching (1 hour TTL)
        to optimize performance and avoid rate limits.
        """
        now = datetime.utcnow()
        if cls._cached_rates and cls._last_fetched and (now - cls._last_fetched < cls.CACHE_DURATION):
            return cls._cached_rates

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(cls.API_URL)
                if response.status_code == 200:
                    rates = response.json().get("rates", {})
                    if rates:
                        cls._cached_rates = rates
                        cls._last_fetched = now
                        return cls._cached_rates
        except Exception:
            pass

        # Fallback values if API is unreachable and no cache exists
        return cls._cached_rates or {"EUR": 1.0, "USD": 1.08, "ALL": 102.50}

    @staticmethod
    def clean_and_convert_salary(salary_str: Optional[str], rates: Optional[Dict[str, float]]) -> Dict[str, str]:
        """
        Parses, cleans, and converts a salary string into multiple currencies.
        """
        result = {
            "EUR": salary_str if salary_str else "N/A", 
            "USD": "N/A", 
            "ALL": "N/A"
        }
        
        if not salary_str or not rates:
            return result

        # Keep numbers, dashes, and decimal separators
        clean_str = re.sub(r'[^0-9\.-]', '', salary_str.replace(',', '')).strip()
        if not clean_str:
            return result

        try:
            if "-" in clean_str:
                parts = clean_str.split("-")
                min_salary = float(parts[0].strip())
                max_salary = float(parts[1].strip())

                if "USD" in rates:
                    result["USD"] = f"{min_salary * rates['USD']:.2f}-{max_salary * rates['USD']:.2f}"
                if "ALL" in rates:
                    result["ALL"] = f"{min_salary * rates['ALL']:.2f}-{max_salary * rates['ALL']:.2f}"

            else:
                base_salary = float(clean_str)
                if "USD" in rates:
                    result["USD"] = f"{base_salary * rates['USD']:.2f}"
                if "ALL" in rates:
                    result["ALL"] = f"{base_salary * rates['ALL']:.2f}"

        except (ValueError, IndexError):
            pass

        return result