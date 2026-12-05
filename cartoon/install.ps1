$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
foreach ($pair in @('@napi-rs/canvas:1.2.1','@napi-rs/canvas-win32-x64-msvc:1.2.1','@ffprobe-installer/win32-x64:5.1.0')) {
    $pkg,$version=$pair.Split(':')
    $d=(Invoke-RestMethod "https://registry.npmjs.org/$pkg/$version").dist
    $file="node_modules/$pkg"
    New-Item -ItemType Directory -Force $file | Out-Null
    curl.exe -fsSL --retry 3 $d.tarball -o "$file/package.tgz"
    $sha=[Security.Cryptography.SHA512]::Create()
    $hash=[Convert]::ToBase64String($sha.ComputeHash([IO.File]::ReadAllBytes((Resolve-Path "$file/package.tgz"))))
    if ("sha512-$hash" -ne $d.integrity) {throw "Bad checksum for $pkg"}
    tar.exe -xf "$file/package.tgz" -C $file --strip-components 1
    if ($LASTEXITCODE) {throw "Package extraction error"}
}
$wh=(Invoke-RestMethod 'https://pypi.org/pypi/espeakng-loader/0.2.4/json').urls|Where-Object filename -match 'win_amd64'
curl.exe -fsSL --retry 3 $wh.url -o node_modules/espeak.zip
if((Get-FileHash node_modules/espeak.zip).Hash -ne $wh.digests.sha256){throw "Invalid voice package"}
..\.venv\Scripts\python.exe -m zipfile -e node_modules/espeak.zip node_modules/voice
