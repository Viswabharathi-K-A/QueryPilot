[CmdletBinding()]
param([string]$EnvFile)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$composeFile = Join-Path $PSScriptRoot '../compose.yaml'
$services = @('control', 'target', 'sandbox')
$composeArguments = @('compose', '-f', $composeFile)
if ($PSBoundParameters.ContainsKey('EnvFile')) {
    if (-not (Test-Path -LiteralPath $EnvFile -PathType Leaf)) { throw 'The specified environment file does not exist.' }
    $composeArguments += @('--env-file', (Resolve-Path -LiteralPath $EnvFile).Path)
} else {
    $defaultEnvFile = Join-Path $PSScriptRoot '../.env'
    if (Test-Path -LiteralPath $defaultEnvFile -PathType Leaf) {
        $composeArguments += @('--env-file', (Resolve-Path -LiteralPath $defaultEnvFile).Path)
    }
}

function Invoke-Docker {
    param([string[]]$Arguments, [string]$InputText)
    # Capture native output so connection errors cannot print connection details.
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        if ($PSBoundParameters.ContainsKey('InputText')) {
            $output = $InputText | & docker @Arguments 2>&1
        } else {
            $output = & docker @Arguments 2>&1
        }
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    if ($code -ne 0) {
        throw "Docker operation failed (exit $code). Output suppressed to protect credentials; check Docker availability, image access and database credentials."
    }
    return ($output -join "`n").Trim()
}

function Invoke-Database {
    param([string]$Service, [string]$Sql)
    # TCP forces host authentication; password stays inside the container environment.
    $command = 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -X -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
    Invoke-Docker -Arguments ($composeArguments + @('exec', '-T', $Service, 'sh', '-c', $command)) -InputText ("SET statement_timeout = '10s'; SET lock_timeout = '3s';`n" + $Sql)
}

try {
    $null = Get-Command docker -ErrorAction Stop
    $server = Invoke-Docker -Arguments @('info', '--format', '{{.OSType}}')
    if ($server -ne 'linux') { throw 'A reachable Docker engine using Linux containers is required.' }
    # Let Compose parse quoting/interpolation and apply process-over-file precedence.
    # Keep the resolved configuration in memory: it contains secrets.
    $configuration = Invoke-Docker -Arguments ($composeArguments + @('config', '--format', 'json'))
    try { $resolved = $configuration | ConvertFrom-Json } catch { throw 'Could not parse resolved Compose configuration. Contents suppressed.' }
    $configuration = $null
    $passwords = @($services | ForEach-Object { $resolved.services.$_.environment.POSTGRES_PASSWORD })
    if (@($passwords | Where-Object { [string]::IsNullOrWhiteSpace($_) }).Count -gt 0) {
        throw 'Set all three QUERYPILOT_*_PASSWORD variables in the environment file or process environment. Values are never printed.'
    }
    if (@($passwords | Select-Object -Unique).Count -ne 3) { throw 'Bootstrap passwords must be distinct.' }
    $resolved = $null
    $passwords = $null
    Write-Output 'Preflight passed. Starting the three databases (images may be downloaded).'
    $null = Invoke-Docker -Arguments ($composeArguments + @('up', '-d', '--wait', '--wait-timeout', '180') + $services)

    $runId = [guid]::NewGuid().ToString('N')
    $table = 'querypilot_verify_' + $runId
    $beforeIds = @{}
    $settings = @{}
    foreach ($service in $services) {
        $beforeIds[$service] = Invoke-Docker -Arguments ($composeArguments + @('ps', '-q', $service))
        if (-not $beforeIds[$service]) { throw "Missing container for $service." }
        $expectedDatabase = if ($service -eq 'control') { 'querypilot_control' } else { 'querypilot_workload' }
        $identity = Invoke-Database $service 'SELECT current_database() || ''|'' || current_user;'
        if ($identity -ne "$expectedDatabase|${service}_bootstrap") { throw "Unexpected database identity for $service." }
        $settings[$service] = Invoke-Database $service "SELECT current_setting('server_version_num') || '|' || current_setting('shared_preload_libraries') || '|' || current_setting('compute_query_id');"
        if (($settings[$service] -split '\|')[0] -notmatch '^17\d{4}$') { throw "Expected PostgreSQL 17 for $service." }
        if ($service -ne 'control' -and $settings[$service] -notmatch '\|pg_stat_statements\|on$') {
            throw "Workload settings incorrect for $service."
        }
        # Only generated hexadecimal identifiers and values enter this SQL.
        $null = Invoke-Database $service "CREATE TABLE public.$table (marker text PRIMARY KEY); INSERT INTO public.$table VALUES ('$runId');"
        Write-Output "$service authenticated; settings checked; verification marker written."
    }
    if ($settings['target'] -ne $settings['sandbox']) { throw 'Target and sandbox settings differ.' }

    Write-Output 'Recreating containers while preserving named volumes.'
    $null = Invoke-Docker -Arguments ($composeArguments + @('up', '-d', '--force-recreate', '--wait', '--wait-timeout', '180') + $services)
    foreach ($service in $services) {
        $afterId = Invoke-Docker -Arguments ($composeArguments + @('ps', '-q', $service))
        if (-not $afterId -or $afterId -eq $beforeIds[$service]) { throw "Container replacement unverified for $service." }
        $marker = Invoke-Database $service "SELECT marker FROM public.$table;"
        if ($marker -ne $runId) { throw "Persistence check failed for $service." }
        Write-Output "$service marker survived container replacement."
    }
    # Clean up only this run's tables after all three persistence checks pass.
    foreach ($service in $services) { $null = Invoke-Database $service "DROP TABLE public.$table;" }
    Write-Output 'PASS: authenticated connections, expected settings and replacement durability verified. Verification tables removed; services remain running.'
} catch {
    Write-Error -Message $_.Exception.Message -ErrorAction Continue
    if (Get-Variable table -ErrorAction SilentlyContinue) {
        Write-Output "Any remaining verification tables are named public.$table. Volumes were preserved; no automatic recovery attempted."
    }
    exit 1
}
