param(
    [string]$ProjectId = "",
    [Parameter(Mandatory = $true)]
    [string]$CloudSqlInstance,
    [string]$DatabaseUrlSecret = "workflow-database-url",
    [string]$Region = "us-central1",
    [string]$ServiceName = "cloud-workflow-api",
    [switch]$SkipHostingDeploy
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    throw 'Google Cloud CLI is required. Install it, run gcloud auth login, then rerun this script.'
}
if (-not $ProjectId) {
    $firebaseConfig = Get-Content '.firebaserc' -Raw | ConvertFrom-Json
    $ProjectId = $firebaseConfig.projects.default
}
if (-not $ProjectId) {
    throw 'Set -ProjectId or configure projects.default in .firebaserc.'
}

function Invoke-Gcloud([string[]]$Arguments) {
    & gcloud @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "gcloud command failed: gcloud $($Arguments -join ' ')"
    }
}

function Test-GcloudResource([string[]]$Arguments) {
    & gcloud @Arguments *> $null
    return $LASTEXITCODE -eq 0
}

$serviceAccountName = 'cloud-workflow-runtime'
$serviceAccount = "$serviceAccountName@$ProjectId.iam.gserviceaccount.com"
$repository = 'cloud-workflow'
$apiKeySecret = 'workflow-api-key'
$image = "$Region-docker.pkg.dev/$ProjectId/$repository/$ServiceName`:latest"
$keyFile = Join-Path $PSScriptRoot 'cloud-api-key.txt'

$sqlInstanceName = ($CloudSqlInstance -split ':')[-1]
if (-not (Test-GcloudResource @('sql', 'instances', 'describe', $sqlInstanceName, '--project', $ProjectId))) {
    throw "Cloud SQL instance '$sqlInstanceName' was not found in project '$ProjectId'."
}
if (-not (Test-GcloudResource @('secrets', 'describe', $DatabaseUrlSecret, '--project', $ProjectId))) {
    throw "Secret '$DatabaseUrlSecret' is missing. Store a PostgreSQL URL in Secret Manager first; see docs/FIREBASE_DEPLOYMENT.md."
}

Invoke-Gcloud @('services', 'enable', 'run.googleapis.com', 'cloudbuild.googleapis.com', 'artifactregistry.googleapis.com', 'secretmanager.googleapis.com', 'sqladmin.googleapis.com', '--project', $ProjectId)

if (-not (Test-GcloudResource @('artifacts', 'repositories', 'describe', $repository, '--location', $Region, '--project', $ProjectId))) {
    Invoke-Gcloud @('artifacts', 'repositories', 'create', $repository, '--repository-format', 'docker', '--location', $Region, '--description', 'Cloud workflow application images', '--project', $ProjectId)
}

if (-not (Test-GcloudResource @('iam', 'service-accounts', 'describe', $serviceAccount, '--project', $ProjectId))) {
    Invoke-Gcloud @('iam', 'service-accounts', 'create', $serviceAccountName, '--display-name', 'Cloud Workflow runtime', '--project', $ProjectId)
}
Invoke-Gcloud @('projects', 'add-iam-policy-binding', $ProjectId, '--member', "serviceAccount:$serviceAccount", '--role', 'roles/cloudsql.client', '--quiet')

if (-not (Test-GcloudResource @('secrets', 'describe', $apiKeySecret, '--project', $ProjectId))) {
    Invoke-Gcloud @('secrets', 'create', $apiKeySecret, '--replication-policy', 'automatic', '--project', $ProjectId)
}
foreach ($secretName in @($DatabaseUrlSecret, $apiKeySecret)) {
    Invoke-Gcloud @('secrets', 'add-iam-policy-binding', $secretName, '--member', "serviceAccount:$serviceAccount", '--role', 'roles/secretmanager.secretAccessor', '--project', $ProjectId, '--quiet')
}
$randomBytes = New-Object byte[] 32
$randomGenerator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$randomGenerator.GetBytes($randomBytes)
$randomGenerator.Dispose()
$apiKey = [Convert]::ToBase64String($randomBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
[System.IO.File]::WriteAllText($keyFile, $apiKey, [System.Text.UTF8Encoding]::new($false))
Invoke-Gcloud @('secrets', 'versions', 'add', $apiKeySecret, "--data-file=$keyFile", '--project', $ProjectId)

Invoke-Gcloud @('builds', 'submit', '--tag', $image, '--project', $ProjectId, '--region', $Region, '.')
Invoke-Gcloud @(
    'run', 'deploy', $ServiceName,
    '--image', $image,
    '--platform', 'managed',
    '--region', $Region,
    '--project', $ProjectId,
    '--service-account', $serviceAccount,
    '--add-cloudsql-instances', $CloudSqlInstance,
    '--set-secrets', "DATABASE_URL=$DatabaseUrlSecret`:latest,WORKFLOW_API_KEY=$apiKeySecret`:latest",
    '--set-env-vars', 'DATA_DIR=/tmp/workflow-data,MAX_REPLICAS=6,MIN_REPLICAS=0',
    '--cpu', '1',
    '--memory', '512Mi',
    '--concurrency', '8',
    '--timeout', '60',
    '--min', '0',
    '--max', '6',
    '--allow-unauthenticated'
)

if (-not $SkipHostingDeploy) {
    if (-not (Get-Command firebase -ErrorAction SilentlyContinue)) {
        throw 'Backend deployed, but Firebase CLI is missing. Install it and run firebase deploy --only hosting.'
    }
    & firebase deploy --only hosting --project $ProjectId
    if ($LASTEXITCODE -ne 0) {
        throw 'Backend deployed, but Firebase Hosting deployment failed.'
    }
}

$serviceUrl = (& gcloud run services describe $ServiceName --platform managed --region $Region --project $ProjectId --format 'value(status.url)').Trim()
Write-Host "Cloud Run API: $serviceUrl"
Write-Host "Firebase site: https://$ProjectId.web.app"
Write-Host "API key saved to: $keyFile"
Write-Host 'In the dashboard, connect the Cloud Run URL and use the key from that local file.'
