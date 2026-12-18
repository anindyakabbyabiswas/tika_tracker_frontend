"""Print fresh secrets for .env (NFR-SEC-05). Run once; paste the output into .env."""
import secrets

from cryptography.fernet import Fernet

print(f"ID_HASH_SALT={secrets.token_hex(32)}")
print(f"PHONE_HMAC_KEY={secrets.token_hex(32)}")
print(f"PHONE_FERNET_KEY={Fernet.generate_key().decode()}")
print(f"JWT_SECRET={secrets.token_hex(32)}")
