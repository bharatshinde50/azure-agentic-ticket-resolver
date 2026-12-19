param workloadName string
param env string
param location string
param uniqueSuffix string
param appIdentityId string
param appIdentityClientId string
param aiFoundryEndpoint string
param aiFoundryProjectName string
param aiLanguageEndpoint string
param aiSearchEndpoint string
param cosmosEndpoint string
param serviceBusNamespace string
param appInsightsConnectionString string
param tags object

resource appServicePlan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: 'asp-${workloadName}-${env}-${uniqueSuffix}'
  location: location
  tags: tags
  kind: 'linux'
  sku: {
    name: env == 'prod' ? 'P1v3' : 'B1'
    tier: env == 'prod' ? 'PremiumV3' : 'Basic'
  }
  properties: {
    reserved: true
  }
}

resource webApp 'Microsoft.Web/sites@2023-12-01' = {
  name: 'app-${workloadName}-${env}-${uniqueSuffix}'
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${appIdentityId}': {}
    }
  }
  properties: {
    serverFarmId: appServicePlan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.11'
      appCommandLine: 'uvicorn src.api.main:app --host 0.0.0.0 --port 8000'
      alwaysOn: env == 'prod'
      appSettings: [
        { name: 'AZURE_CLIENT_ID', value: appIdentityClientId }
        { name: 'AZURE_OPENAI_ENDPOINT', value: aiFoundryEndpoint }
        { name: 'AI_FOUNDRY_PROJECT_NAME', value: aiFoundryProjectName }
        { name: 'AZURE_LANGUAGE_ENDPOINT', value: aiLanguageEndpoint }
        { name: 'AZURE_SEARCH_ENDPOINT', value: aiSearchEndpoint }
        { name: 'AZURE_SEARCH_INDEX', value: 'it-runbooks-index' }
        { name: 'COSMOS_DB_ENDPOINT', value: cosmosEndpoint }
        { name: 'AZURE_SERVICEBUS_FQDN', value: serviceBusNamespace }
        { name: 'AZURE_SERVICEBUS_QUEUE', value: 'incoming-tickets' }
        { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsightsConnectionString }
      ]
    }
  }
}

output webAppUrl string = 'https://${webApp.properties.defaultHostName}'
