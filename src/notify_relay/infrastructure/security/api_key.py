import hashlib
import hmac
from dataclasses import dataclass

from pydantic import SecretStr


@dataclass(frozen=True, slots=True)
class AuthenticatedClient:
    key_id: str


class ApiKeyAuthenticator:
    def __init__(self, expected_api_key: SecretStr) -> None:
        raw_key = expected_api_key.get_secret_value().encode("utf-8")
        self._expected_api_key = raw_key
        self._key_id = hashlib.sha256(raw_key).hexdigest()[:16]

    def authenticate(self, provided_api_key: str | None) -> AuthenticatedClient | None:
        if provided_api_key is None:
            return None
        provided = provided_api_key.encode("utf-8")
        if not hmac.compare_digest(provided, self._expected_api_key):
            return None
        return AuthenticatedClient(key_id=self._key_id)
