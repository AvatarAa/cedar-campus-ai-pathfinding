@echo off
setlocal
pushd "%~dp0.." || exit /b 1
call scripts\build.cmd
if errorlevel 1 (popd & exit /b 1)
set "JAVA=java"
if defined CEDAR_JAVA_HOME set "JAVA=%CEDAR_JAVA_HOME%\bin\java.exe"
if not defined CEDAR_JAVA_HOME if defined JAVA_HOME set "JAVA=%JAVA_HOME%\bin\java.exe"
if "%~1"=="" (
    "%JAVA%" -Xmx512m -cp build/classes cedar.Main demo
) else (
    "%JAVA%" -Xmx512m -cp build/classes cedar.Main %*
)
set "RESULT=%ERRORLEVEL%"
popd
exit /b %RESULT%
