@echo off
rem Retrieves a secret from the local CyberArk Credential Provider (CLIPasswordSDK.exe).
setlocal
set "SDK_DIR=C:\Program Files (x86)\CyberArk\ApplicationPasswordProvider\Utils"
set "APP_ID=MyApp"
set "SAFE=MySafe"
set "OBJECT=MyAccount"

rem A quoted path with spaces breaks the command line of for /f, so the SDK folder goes on PATH.
set "PATH=%SDK_DIR%;%PATH%"
set "SECRET="
rem Each parameter is quoted as a whole: unquoted, for /f drops the "=" signs.
for /f "delims=" %%i in ('CLIPasswordSDK.exe GetPassword /p "AppDescs.AppID=%APP_ID%" /p "Query=Safe=%SAFE%;Folder=Root;Object=%OBJECT%" /o Password') do set "SECRET=%%i"

if not defined SECRET (
    echo Failed to retrieve the secret. 1>&2
    exit /b 1
)
echo Secret retrieved.
rem Use %SECRET% where the script used a hard-coded password.
endlocal
