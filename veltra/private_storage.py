"""Create new private local directories without changing existing operator ACLs."""
import csv
import os
from pathlib import Path
import re
import subprocess


def private_directory(directory):
    path=Path(directory).resolve()
    try:path.mkdir(mode=0o700,parents=True)
    except FileExistsError:
        if not path.is_dir():raise ValueError('Private storage is not a directory')
        return path
    if os.name=='nt':
        flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
        identity=subprocess.run(['whoami','/user','/fo','csv','/nh'],capture_output=True,text=True,check=True,creationflags=flags)
        sid=list(csv.reader(identity.stdout.splitlines()))[-1][-1]
        if not re.fullmatch(r'S-1-[0-9-]+',sid):raise PermissionError('Cannot resolve local storage owner')
        # Only this newly created directory is modified. Children inherit the
        # current user + SYSTEM ACL; existing operator directories are preserved.
        subprocess.run(['icacls',str(path),'/inheritance:r','/grant:r',
            '*'+sid+':(OI)(CI)F','*S-1-5-18:(OI)(CI)F'],check=True,capture_output=True,creationflags=flags)
    return path
