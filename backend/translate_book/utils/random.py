import string
import secrets


def get_random_id() -> str:
    a = string.ascii_letters + string.digits
    id_16 = ''.join(secrets.choice(a) for i in range(16))
    return id_16
