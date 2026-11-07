<#
Runs every query in queries.dax against the open Power BI Desktop model and writes
reference\<query>.csv plus reference\manifest.json (row counts, columns, SHA-256).

Run with Windows PowerShell 5.1 (the ADOMD client is a .NET Framework library):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File _daxValidation\export_reference.ps1
Optional: -Port 12345 to target a specific Desktop instance.
#>
param(
    [int]$Port = 0,
    [string]$AdomdPath = 'C:\Program Files\DAX Studio\bin\Microsoft.AnalysisServices.AdomdClient.dll'
)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$refDir = Join-Path $here 'reference'
New-Item -ItemType Directory -Force -Path $refDir | Out-Null
Add-Type -Path $AdomdPath
$inv = [System.Globalization.CultureInfo]::InvariantCulture

if ($Port -eq 0) {
    # Find the port of the local Analysis Services engine started by Power BI Desktop
    $proc = Get-Process msmdsrv -ErrorAction Stop | Select-Object -First 1
    $Port = (Get-NetTCPConnection -OwningProcess $proc.Id -State Listen | Where-Object { $_.LocalAddress -in @('127.0.0.1', '::1', '0.0.0.0', '::') } | Select-Object -First 1).LocalPort
}
Write-Host "Connecting to localhost:$Port"
$conn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$Port")
$conn.Open()

function Format-Value($v) {
    if ($v -eq $null -or $v -is [System.DBNull]) { return '' }
    if ($v -is [double]) { return $v.ToString('R', $inv) }
    if ($v -is [decimal]) { return $v.ToString($inv) }
    if ($v -is [datetime]) { return $v.ToString('yyyy-MM-ddTHH:mm:ss', $inv) }
    if ($v -is [bool]) { return $v.ToString() }
    return [string]$v
}
function Escape-Csv([string]$s) {
    if ($s -match '[",\r\n]') { return '"' + $s.Replace('"', '""') + '"' }
    return $s
}

$text = Get-Content -Raw -Encoding UTF8 (Join-Path $here 'queries.dax')
$blocks = [regex]::Split($text, '(?m)^// QUERY: ') | Select-Object -Skip 1
$manifest = @()
foreach ($block in $blocks) {
    $nl = $block.IndexOf("`n")
    $name = $block.Substring(0, $nl).Trim()
    $query = $block.Substring($nl + 1)
    $cmd = $conn.CreateCommand()
    $cmd.CommandText = $query
    $cmd.CommandTimeout = 600
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $reader = $cmd.ExecuteReader()
    $cols = @(0..($reader.FieldCount - 1) | ForEach-Object { $reader.GetName($_) })
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.AppendLine((($cols | ForEach-Object { Escape-Csv $_ }) -join ','))
    $rows = 0
    while ($reader.Read()) {
        $vals = @(0..($reader.FieldCount - 1) | ForEach-Object { Escape-Csv (Format-Value $reader.GetValue($_)) })
        [void]$sb.AppendLine(($vals -join ','))
        $rows++
    }
    $reader.Close()
    $path = Join-Path $refDir "$name.csv"
    [System.IO.File]::WriteAllText($path, $sb.ToString(), (New-Object System.Text.UTF8Encoding($false)))
    $hash = (Get-FileHash -Algorithm SHA256 $path).Hash
    $manifest += [ordered]@{ query = $name; file = "$name.csv"; rows = $rows; columns = $cols.Count; sha256 = $hash; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 2) }
    Write-Host ("{0,-28} {1,6} rows {2,4} cols {3,6:N2}s" -f $name, $rows, $cols.Count, $sw.Elapsed.TotalSeconds)
}
$conn.Close()
$meta = [ordered]@{
    exportedAt = (Get-Date).ToString('yyyy-MM-ddTHH:mm:ss')
    port = $Port
    queriesSha256 = (Get-FileHash -Algorithm SHA256 (Join-Path $here 'queries.dax')).Hash
    files = $manifest
}
$meta | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 (Join-Path $refDir 'manifest.json')
Write-Host "Wrote $($manifest.Count) reference files"
