# Abre os 5 Chromes CDP desanexados (sobrevivem ao fim da sessao PTY)
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$ports = 18800..18804
for ($i = 0; $i -lt 5; $i++) {
    $port = $ports[$i]
    $acc = "acc_$($i+1)"
    $profile = "E:\videos\videomaker_v2\.chrome-flow-accounts\$acc"
    $alive = try { (Invoke-WebRequest -Uri "http://127.0.0.1:$port/json/version" -TimeoutSec 2 -UseBasicParsing) -ne $null } catch { $false }
    if ($alive) { Write-Output "$acc ja UP"; continue }
    New-Item -ItemType Directory -Force -Path $profile | Out-Null
    Start-Process -FilePath $chrome -ArgumentList @("--remote-debugging-port=$port", "--user-data-dir=$profile", "--no-first-run", "--no-default-browser-check", "--new-window", "https://flow.google.com/") -WindowStyle Normal
    Write-Output "$acc iniciado (porta $port)"
    Start-Sleep -Seconds 4
}
Start-Sleep -Seconds 8
foreach ($port in $ports) {
    $alive = try { (Invoke-WebRequest -Uri "http://127.0.0.1:$port/json/version" -TimeoutSec 2 -UseBasicParsing) -ne $null } catch { $false }
    Write-Output "porta $port UP=$alive"
}
