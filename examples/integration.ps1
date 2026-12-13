$ErrorActionPreference = 'Stop'
$apiBase = if ($env:VELTRA_API_URL) { $env:VELTRA_API_URL.TrimEnd('/') } else { 'http://127.0.0.1:8000' }
if (([uri]$apiBase).Host -notin @('127.0.0.1', 'localhost', '[::1]')) { throw 'Loopback sandbox required' }
$script:authHeaders = @{}
function Request-Api($Path, $Body = $null, $Key = $null) {
    $requestHeaders = @{} + $script:authHeaders
    if ($Key) { $requestHeaders['Idempotency-Key'] = $Key }
    $params = @{ Uri = "$apiBase$Path"; Headers = $requestHeaders; TimeoutSec = 10; MaximumRedirection = 0 }
    if ($null -ne $Body) { $params.Method = 'POST'; $params.ContentType = 'application/json'; $params.Body = ($Body | ConvertTo-Json -Depth 10) }
    Invoke-RestMethod @params
}
function Assert-Value($Condition, $Message) { if (-not $Condition) { throw $Message } }
Assert-Value ((Request-Api '/health').live_processing -eq $false) 'Live mode must be disabled'
$session = Request-Api '/v1/auth/register' @{ merchant_name = 'Synthetic PowerShell client'; email = "powershell-$([guid]::NewGuid())@example.test"; password = ([guid]::NewGuid().ToString() + [guid]::NewGuid().ToString()) }
$script:authHeaders = @{ Authorization = "Bearer $($session.access_token)" }
Assert-Value ((Request-Api '/v1/me').merchant_id -eq $session.merchant_id) 'Merchant mismatch'
$payment = Request-Api '/v1/payment_intents' @{ amount = 12500; currency = 'PHP' } ([guid]::NewGuid().ToString())
Assert-Value ((Request-Api "/v1/payment_intents/$($payment.id)/confirm" @{ payment_token = 'tok_success' }).status -eq 'succeeded') 'Capture failed'
Assert-Value (@(Request-Api '/v1/payment_intents' | Where-Object { $_.id -eq $payment.id -and $_.status -eq 'succeeded' }).Count -eq 1) 'Payment status missing'
Assert-Value ((Request-Api "/v1/payment_intents/$($payment.id)/refunds" @{ amount = 2500 } ([guid]::NewGuid().ToString())).amount -eq 2500) 'Refund failed'
$link = Request-Api '/v1/payment_links' @{ amount = 5000; description = 'Synthetic checkout' }
Assert-Value ((Request-Api "/v1/checkout/$($link.id)/pay" @{ payment_token = 'tok_success' } ([guid]::NewGuid().ToString())).status -eq 'succeeded') 'Checkout failed'
$endpoint = Request-Api '/v1/webhook_endpoints' @{ url = 'http://127.0.0.1:43129/synthetic-hook' }
Assert-Value ($endpoint.secret.StartsWith('whsec_')) 'Signing secret missing'
Assert-Value (@(Request-Api '/v1/webhook_endpoints' | Where-Object { $_.id -eq $endpoint.id -and -not $_.secret }).Count -eq 1) 'Webhook endpoint missing'
$summary = Request-Api '/v1/dashboard/summary'
Assert-Value ($summary.gross_volume -eq 17500 -and $summary.refunded_amount -eq 2500) 'Incorrect totals'
Assert-Value ((Request-Api '/v1/auth/logout' @{}).status -eq 'revoked') 'Logout failed'
@{ client = 'powershell'; status = 'passed'; gross_volume = 17500; refunds = 2500 } | ConvertTo-Json -Compress
