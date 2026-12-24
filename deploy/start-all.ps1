# Windows 本机启动后端、Vue 和 H5。Hadoop 仍建议在课程虚拟机里用 start-all.sh。
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
New-Item -ItemType Directory -Force -Path (Join-Path $Root "deploy\run"), (Join-Path $Root "deploy\logs") | Out-Null

function Start-Logged($Name, $File, $Arguments, $Work) {
    $out = Join-Path $Root "deploy\logs\$Name.log"
    $err = Join-Path $Root "deploy\logs\$Name.err.log"
    $proc = Start-Process -FilePath $File -ArgumentList $Arguments -WorkingDirectory $Work -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -WindowStyle Hidden
    Set-Content -Path (Join-Path $Root "deploy\run\$Name.pid") -Value $proc.Id
    Write-Host "started $Name pid=$($proc.Id)"
}

if ($env:HADOOP_HOME) {
    Write-Host "检测到 HADOOP_HOME，请在 Git Bash 中执行 deploy/start-all.sh 启动 HDFS/YARN"
} else {
    Write-Host "跳过 Hadoop"
}

$backend = Join-Path $Root "backend\manage.py"
if (Test-Path $backend) {
    $python = "python"
    $venv = Join-Path $Root "backend\.venv\Scripts\python.exe"
    if (Test-Path $venv) { $python = $venv }
    Start-Logged "backend" $python @("manage.py", "runserver", "0.0.0.0:8000") (Join-Path $Root "backend")
} else {
    Write-Host "跳过后端：还没有 backend\manage.py"
}

if (Test-Path (Join-Path $Root "frontend\package.json")) {
    Start-Logged "frontend" "npm.cmd" @("run", "dev") (Join-Path $Root "frontend")
} else {
    Write-Host "跳过 Vue：还没有 frontend\package.json"
}

if (Test-Path (Join-Path $Root "uniapp\package.json")) {
    Start-Logged "uniapp" "npm.cmd" @("run", "dev:h5") (Join-Path $Root "uniapp")
}

Write-Host "Web http://127.0.0.1:5173"
Write-Host "API http://127.0.0.1:8000"
Write-Host "H5  http://127.0.0.1:5174"
