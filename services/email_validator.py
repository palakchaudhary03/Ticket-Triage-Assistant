
import requests
from urllib.parse import quote
from email_validator import validate_email, EmailNotValidError

DISIFY_URL = "https://disify.com/api/email"


def validate_customer_email(email: str) -> str:
    """
    Validate email syntax locally.
    Invalid email addresses are rejected before ticket creation.
    """
    try:
        result = validate_email(
            email,
            check_deliverability=False
        )
        return result.normalized

    except EmailNotValidError as exc:
        raise ValueError(
            f"Please enter a valid email address: {exc}"
        ) from exc


def check_domain_flag(email: str, timeout: int = 5) -> str:
    """
    Check whether an email address uses a disposable domain.

    If DISIFY is unavailable, return an Unknown status.
    Never block ticket creation because of an API failure.
    """

    try:
        # DISIFY expects the email address in the URL path.
        encoded_email = quote(email, safe="@")
        url = f"{DISIFY_URL}/{encoded_email}"

        response = requests.get(
            url,
            timeout=timeout
        )

        response.raise_for_status()

        data = response.json()

        # Ensure the API returned the expected structure.
        if not isinstance(data, dict):
            return "Unknown (invalid API response)"

        # Check email format reported by the API.
        if data.get("format") is False:
            return "Invalid (API)"

        # Check disposable status.
        disposable = data.get("disposable")

        if disposable is True:
            return "Disposable"

        if disposable is False:
            return "Not disposable"

        # Missing or unexpected response field.
        return "Unknown (incomplete API response)"

    except requests.exceptions.Timeout:
        return "Unknown (API timeout)"

    except requests.exceptions.RequestException:
        return "Unknown (API unavailable)"

    except (ValueError, TypeError):
        return "Unknown (invalid API response)"

    except Exception:
        return "Unknown (check unavailable)"
