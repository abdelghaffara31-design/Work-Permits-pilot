from pathlib import Path
import sys,getpass,secrets
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gafi.auth import hash_password
if __name__=="__main__":
    p=getpass.getpass("Admin password: ")
    if len(p)<8:raise SystemExit("At least 8 characters")
    print("admin_password_hash =",repr(hash_password(p)))
    print("gateway_secret =",repr(secrets.token_hex(32)))
