param(
    [Parameter(Mandatory = $true)]
    [string]$GroupName,

    [Parameter(Mandatory = $true)]
    [string[]]$UserEmail,

    [string]$DatabasePath = ".\openwebui-data\webui.db"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

$Python = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (-not (Test-Path $Python)) {
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $PythonCommand) {
        throw "Python was not found. Install Python or open a fresh terminal after installation."
    }
    $Python = $PythonCommand.Source
}

if (-not (Test-Path $DatabasePath)) {
    throw "Open WebUI database was not found at $DatabasePath."
}

$resolvedDb = (Resolve-Path $DatabasePath).Path

$script = @'
import sqlite3
import sys
import time
import uuid

db_path = sys.argv[1]
group_name = sys.argv[2]
emails = [email.lower() for email in sys.argv[3:]]

con = sqlite3.connect(db_path)
con.row_factory = sqlite3.Row
try:
    group = con.execute('select id,name from "group" where name=?', (group_name,)).fetchone()
    if not group:
        raise SystemExit(f"Group not found: {group_name}")

    now = int(time.time())
    for email in emails:
        user = con.execute("select id,email from user where lower(email)=?", (email,)).fetchone()
        if not user:
            raise SystemExit(f"User not found: {email}")

        existing = con.execute(
            "select id from group_member where group_id=? and user_id=?",
            (group["id"], user["id"]),
        ).fetchone()
        if existing:
            print(f"Already member: {email} -> {group_name}")
            continue

        con.execute(
            "insert into group_member (id,group_id,user_id,created_at,updated_at) values (?,?,?,?,?)",
            (str(uuid.uuid4()), group["id"], user["id"], now, now),
        )
        print(f"Added member: {email} -> {group_name}")

    con.commit()
finally:
    con.close()
'@

& $Python -c $script $resolvedDb $GroupName @UserEmail
