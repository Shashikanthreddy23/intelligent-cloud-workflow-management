$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

Write-Host 'This script assumes you have Firebase CLI and Google Cloud SDK installed.'
Write-Host 'Step 1: update .firebaserc with your Firebase project ID.'
Write-Host 'Step 2: login to Firebase and Google Cloud.'
Write-Host 'Step 3: deploy hosting and Cloud Run.'

Write-Host ''
Write-Host 'Example commands:'
Write-Host 'firebase login'
Write-Host 'firebase deploy --only hosting'
Write-Host 'gcloud auth login'
Write-Host 'gcloud config set project YOUR_PROJECT_ID'
Write-Host 'gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/cloud-workflow-api ./'
Write-Host 'gcloud run deploy cloud-workflow-api --image gcr.io/YOUR_PROJECT_ID/cloud-workflow-api --platform managed --region us-central1 --allow-unauthenticated'
