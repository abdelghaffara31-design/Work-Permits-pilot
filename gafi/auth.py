import hashlib,hmac,secrets
def hash_password(password, salt=None, rounds=310000):
    salt=salt or secrets.token_hex(16)
    digest=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),rounds).hex()
    return f"pbkdf2_sha256${rounds}${salt}${digest}"
def verify_password(password,stored):
    try:
        algo,n,salt,digest=stored.split("$");n=int(n)
        if algo!="pbkdf2_sha256" or not 100000<=n<=1000000:return False
        return hmac.compare_digest(hash_password(password,salt,n),stored)
    except (ValueError,TypeError,AttributeError):return False
