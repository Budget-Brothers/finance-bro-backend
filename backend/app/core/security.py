import hashlib
import secrets

from cryptography.fernet import Fernet

from app.core.config import get_settings


def create_api_token():
    """Returns (token, hash). Only the hash gets saved."""
    token = secrets.token_urlsafe(32)
    return token, hash_api_token(token)


def hash_api_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


# gmail refresh tokens are encrypted before they go in the db
# https://cryptography.io/en/latest/fernet/
def fernet():
    return Fernet(get_settings().token_encryption_key.encode())


def encrypt_text(text):
    return fernet().encrypt(text.encode()).decode()


def decrypt_text(text):
    return fernet().decrypt(text.encode()).decode()
