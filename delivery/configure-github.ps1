#Requires -Version 7.3
<#
.SYNOPSIS
Configure the six non-secret Actions variables for the existing FaunaLens foundation.
.DESCRIPTION
Requires Azure CLI and GitHub CLI logins. Refuse a different repository, branch or
subscription. Enable deployment last so a partial first setup remains CI-only.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string] $Group = 'rg-svvi-faunalens',
    [string] $Repository = 'vladyslav-pyrch/svvi-animal-classifier'
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$repo = gh api "repos/$Repository" | ConvertFrom-Json
if ($repo.default_branch -ne 'main' -or $repo.full_name -ne $Repository -or !$repo.permissions.admin) {
    throw 'Expected an administrator of the named repository with main as its default branch.'
}
$account = az account show --only-show-errors --output json | ConvertFrom-Json
$resources = az group show --name $Group --only-show-errors --output json | ConvertFrom-Json
if ($resources.tags.project -ne 'svvi-animal-classifier') { throw 'Unexpected resource group.' }
$outputs = az deployment group show --name faunalens-foundation --resource-group $Group --query properties.outputs --only-show-errors --output json | ConvertFrom-Json
$subject = az identity federated-credential show --name github-main --identity-name id-faunalens-actions --resource-group $Group --query subject --output tsv --only-show-errors
$expected = "repo:$($repo.owner.login)@$($repo.owner.id)/$($repo.name)@$($repo.id):ref:refs/heads/main"
if ($subject -cne $expected) { throw 'The Azure identity does not trust this repository and branch.' }

$settings = [ordered]@{
    AZURE_TENANT_ID = $account.tenantId
    AZURE_SUBSCRIPTION_ID = $account.id
    AZURE_RESOURCE_GROUP = $Group
    AZURE_LOCATION = $resources.location
    AZURE_REGISTRY = $outputs.registryName.value
    AZURE_CLIENT_ID = $outputs.publisherClientId.value
}
foreach ($entry in $settings.GetEnumerator()) {
    if (!$entry.Value) { throw "Missing $($entry.Key)" }
    if ($PSCmdlet.ShouldProcess($Repository, "Set $($entry.Key)")) {
        gh variable set $entry.Key --repo $Repository --body $entry.Value
        $saved = gh variable get $entry.Key --repo $Repository
        if ($saved -cne $entry.Value) { throw "Failed to verify $($entry.Key)" }
        Write-Output "Verified $($entry.Key)"
    }
}
