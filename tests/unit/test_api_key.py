from pydantic import SecretStr

from notify_relay.infrastructure.security.api_key import ApiKeyAuthenticator


def test_authenticator_accepts_only_the_configured_key() -> None:
    authenticator = ApiKeyAuthenticator(SecretStr("a" * 32))

    authenticated = authenticator.authenticate("a" * 32)

    assert authenticated is not None
    assert len(authenticated.key_id) == 16
    assert authenticator.authenticate(None) is None
    assert authenticator.authenticate("b" * 32) is None
