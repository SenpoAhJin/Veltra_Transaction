"""Initialize the ignored local sandbox MFA encryption key without displaying it."""
import os
from pathlib import Path
from cryptography.fernet import Fernet


def main():
    path=Path(__file__).resolve().parents[1]/'private-data'/'mfa.key'
    path.parent.mkdir(exist_ok=True)
    try:
        descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError:
        print('Local MFA encryption key already exists; preserved unchanged.');return
    with os.fdopen(descriptor,'wb') as stream:stream.write(Fernet.generate_key())
    print('Initialized ignored local MFA encryption key. Back it up separately from database backups; never commit or publish it.')


if __name__=='__main__':main()
