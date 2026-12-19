targetScope = 'resourceGroup'

@description('Short workload name used for resource naming (e.g., ticketai)')
@minLength(3)
@maxLength(10)
param workloadName string = 'ticketai'

@description('Environment name (dev, staging, prod)')
@allowed(['dev', 'staging', 'prod'])
param env string = 'dev'

@description('Azure region for all resources')
param location string = resourceGroup().location

@description('Principal ID of the deploying user/service principal for local dev RBAC access')
param deployerPrincipalId string = ''

var uniqueSuffix = uniqueString(resourceGroup().id, workloadName, env)
var tags = {
  Workload: 'Agentic-IT-Support-Resolver'
  Environment: env
  ManagedBy: 'Bicep'
}

// 1. Security, Identity & Observability Module
module security 'modules/security.bicep' = {
  name: 'deploy-security-${uniqueSuffix}'
  params: {
    workloadName: workloadName
    env: env
    location: location
    uniqueSuffix: uniqueSuffix
    tags: tags
  }
}

// 2. Data, Messaging & State Store Module (Storage, Cosmos DB, Service Bus)
module data 'modules/data.bicep' = {
  name: 'deploy-data-${uniqueSuffix}'
  params: {
    workloadName: workloadName
    env: env
    location: location
    uniqueSuffix: uniqueSuffix
    appIdentityPrincipalId: security.outputs.appIdentityPrincipalId
    deployerPrincipalId: deployerPrincipalId
    tags: tags
  }
}

// 3. Azure AI Foundry, Model Deployments & AI Language (PII) Module
module aiFoundry 'modules/ai-foundry.bicep' = {
  name: 'deploy-aifoundry-${uniqueSuffix}'
  params: {
    workloadName: workloadName
    env: env
    location: location
    uniqueSuffix: uniqueSuffix
    appIdentityPrincipalId: security.outputs.appIdentityPrincipalId
    deployerPrincipalId: deployerPrincipalId
    tags: tags
  }
}

// 4. Azure AI Search (Hybrid RAG + Semantic Ranker) Module
module search 'modules/search.bicep' = {
  name: 'deploy-search-${uniqueSuffix}'
  params: {
    workloadName: workloadName
    env: env
    location: location
    uniqueSuffix: uniqueSuffix
    appIdentityPrincipalId: security.outputs.appIdentityPrincipalId
    aiFoundryPrincipalId: aiFoundry.outputs.aiFoundryPrincipalId
    deployerPrincipalId: deployerPrincipalId
    tags: tags
  }
}

// Outputs for .env / GitHub Actions / App Service Configuration
output AZURE_CLIENT_ID string = security.outputs.appIdentityClientId
output AI_FOUNDRY_ENDPOINT string = aiFoundry.outputs.aiFoundryEndpoint
output AI_FOUNDRY_PROJECT_NAME string = aiFoundry.outputs.aiProjectName
output AI_LANGUAGE_ENDPOINT string = aiFoundry.outputs.aiLanguageEndpoint
output AI_SEARCH_ENDPOINT string = search.outputs.searchEndpoint
output COSMOS_DB_ENDPOINT string = data.outputs.cosmosEndpoint
output SERVICE_BUS_NAMESPACE string = data.outputs.serviceBusNamespace
output STORAGE_ACCOUNT_NAME string = data.outputs.storageAccountName
output APP_INSIGHTS_CONNECTION_STRING string = security.outputs.appInsightsConnectionString
