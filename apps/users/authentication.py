"""
Token login that expires.

DRF's TokenAuthentication keeps a token valid forever. This class also checks
how old the token is: once it is older than settings.TOKEN_TTL it is deleted
and the request gets 401, so the client has to log in again.
"""

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


def token_is_expired(token):
    return token.created < timezone.now() - settings.TOKEN_TTL


class ExpiringTokenAuthentication(TokenAuthentication):
    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if token_is_expired(token):
            token.delete()
            raise AuthenticationFailed("Token has expired. Log in again.")
        return user, token
