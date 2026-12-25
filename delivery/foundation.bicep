// Run once as the group owner. Deployments never need to grant roles or read a password.
@description('Exact GitHub OIDC subject for pushes to the trusted main branch.')
param githubSubject string

@description('Azure region shared by ACR and the Container Apps environment.')
param location string = resourceGroup().location

var tags = { project: 'svvi-animal-classifier' }

resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' = {
  name: 'acrsvvi${uniqueString(resourceGroup().id)}'
  location: location
  tags: tags
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: false
    anonymousPullEnabled: false
    roleAssignmentMode: 'LegacyRegistryPermissions'
    policies: {
      azureADAuthenticationAsArmPolicy: { status: 'enabled' }
    }
  }
}

resource environment 'Microsoft.App/managedEnvironments@2026-07-01' = {
  name: 'cae-faunalens'
  location: location
  tags: tags
  properties: {
    // Revision pinning requires the standard environment even with only Consumption compute.
    environmentMode: 'WorkloadProfiles'
    workloadProfiles: [
      { name: 'Consumption', workloadProfileType: 'Consumption' }
    ]
    // Omit appLogsConfiguration to avoid provisioning persistent application log storage.
  }
}

resource pull 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' = {
  name: 'id-faunalens-pull'
  location: location
  tags: tags
}

resource publisher 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' = {
  name: 'id-faunalens-actions'
  location: location
  tags: tags
}

resource federation 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2024-11-30' = {
  parent: publisher
  name: 'github-main'
  properties: {
    issuer: 'https://token.actions.githubusercontent.com'
    audiences: [ 'api://AzureADTokenExchange' ]
    subject: githubSubject
  }
}

// AcrPull for the running application. Only Actions can push.
resource reader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, pull.id, 'AcrPull')
  scope: registry
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
    principalId: pull.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource writer 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, publisher.id, 'AcrPush')
  scope: registry
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '8311e382-0749-4cb8-b61a-304f252e45ec')
    principalId: publisher.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Managed Identity Operator permits attaching only the pull identity.
resource attachPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(pull.id, publisher.id, 'Managed Identity Operator')
  scope: pull
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'f1a07417-d97a-45cb-824c-7a7467783830')
    principalId: publisher.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Container Apps Contributor applies to this dedicated app group only.
resource appContributor 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(resourceGroup().id, publisher.id, 'Container Apps Contributor')
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '358470bc-b998-42bd-ab17-a7e34c199c0f')
    principalId: publisher.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

output registryName string = registry.name
output publisherClientId string = publisher.properties.clientId
output environmentName string = environment.name
output groupName string = resourceGroup().name
