$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
foreach ($name in @("uniapp", "frontend", "backend", "metastore")) {
    $file = Join-Path $Root "deploy\run\$name.pid"
    if (-not (Test-Path $file)) { continue }
    $procId = Get-Content $file | Select-Object -First 1
    if ($procId) {
        & taskkill /PID $procId /T /F 2>$null | Out-Null
    }
    Remove-Item $file -Force
}
if ($env:HADOOP_HOME) {
    Write-Host "如需停止 HDFS/YARN，请在 Git Bash 执行 deploy/stop-all.sh"
}
Write-Host "已发送停止信号"
