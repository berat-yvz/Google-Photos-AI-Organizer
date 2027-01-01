param([Parameter(Mandatory)][string]$Executable)
$ErrorActionPreference = "Stop"
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=Organizer Local Test Only" -CertStoreLocation Cert:\CurrentUser\My -KeyExportPolicy NonExportable -NotAfter (Get-Date).AddDays(30)
try {
    Set-AuthenticodeSignature -FilePath $Executable -Certificate $cert -HashAlgorithm SHA256 | Out-Null
    $result = Get-AuthenticodeSignature -FilePath $Executable
    if ($result.SignerCertificate.Thumbprint -ne $cert.Thumbprint -or $result.Status -notin @("NotTrusted","UnknownError","Valid")) {
        throw "Test signature failed: $($result.Status)"
    }
    # CERT_E_UNTRUSTEDROOT is expected for this throwaway signer. Compare localized messages.
    $untrusted = [ComponentModel.Win32Exception]::new(0x800B0109).Message.Trim()
    if ($result.Status -eq "UnknownError" -and $result.StatusMessage.Trim() -ne $untrusted) {
        throw $result.StatusMessage
    }
    Write-Output "Test-only Authenticode signature: $($result.Status)"
} finally {
    Remove-Item -LiteralPath ("Cert:\CurrentUser\My\" + $cert.Thumbprint) -DeleteKey
}
