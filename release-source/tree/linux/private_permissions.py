"""Require private app storage on Unix and on Windows."""
import os
from pathlib import Path
import subprocess
import sys

# Windows st_mode synthesizes group/other bits; it does not represent the DACL.
# Inspect effective-at-this-object Allow entries by SID, using no localized names.
_WIN = r"""
$ErrorActionPreference='Stop'
$p=$env:RVL_PRIVATE_ACL_PATH
$acl=Get-Acl -LiteralPath $p
$me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$owner=$acl.GetOwner([System.Security.Principal.SecurityIdentifier]).Value
if($owner -ne $me -and $owner -ne 'S-1-5-32-544' -and $owner -ne 'S-1-5-18'){exit 2}
$rules=$acl.GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier])
$allowed=@($me,'S-1-5-32-544','S-1-5-18','S-1-3-4')
$sawOwner=$false
foreach($rule in $rules){
 if($rule.AccessControlType -ne [System.Security.AccessControl.AccessControlType]::Allow){continue}
 if(($rule.PropagationFlags -band [System.Security.AccessControl.PropagationFlags]::InheritOnly) -ne 0){continue}
 if($rule.FileSystemRights -eq 0){continue}
 $sid=$rule.IdentityReference.Value
 if($allowed -notcontains $sid){exit 3}
 if($sid -eq $me -or ($sid -eq 'S-1-3-4' -and $owner -eq $me)){$sawOwner=$true}
}
if(-not $sawOwner){exit 4}
Write-Output 'RVL-ACL-PRIVATE'
"""

def owner_private(path):
    p=Path(path)
    try:
        if p.is_symlink():
            return False
        stat=p.stat()
        if sys.platform!='win32':
            return not bool(stat.st_mode & 0o077)
        if p.is_junction() or getattr(stat,'st_file_attributes',0) & 0x400:
            return False
        root=os.environ.get('SystemRoot')
        if not root:
            return False
        pwsh=Path(root)/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
        if not pwsh.is_file():
            return False
        env={**os.environ,'RVL_PRIVATE_ACL_PATH':str(p.absolute())}
        result=subprocess.run([str(pwsh),'-NoLogo','-NoProfile','-NonInteractive','-Command',_WIN],
                              env=env,capture_output=True,text=True,timeout=12,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return result.returncode==0 and result.stdout.strip()=='RVL-ACL-PRIVATE'
    except (OSError,ValueError,subprocess.SubprocessError):
        return False
