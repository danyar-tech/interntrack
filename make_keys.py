"""Print two fresh random keys to paste into .env."""
import secrets

from cryptography.fernet import Fernet

print("SECRET_KEY=" + secrets.token_hex(32))
print("ENCRYPTION_KEY=" + Fernet.generate_key().decode())
