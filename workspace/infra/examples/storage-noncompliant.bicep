resource badStorage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'Bad_Storage_Demo'
  location: 'westeurope'
  sku: {
    name: 'Standard_LRS'
  }
  kind: 'StorageV2'
  tags: {
    owner: 'analytics-team'
  }
  properties: {
    publicNetworkAccess: 'Enabled'
    minimumTlsVersion: 'TLS1_0'
  }
}
