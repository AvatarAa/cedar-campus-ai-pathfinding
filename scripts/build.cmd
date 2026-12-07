@echo off
setlocal
pushd "%~dp0.." || exit /b 1
set "JAVAC=javac"
if defined CEDAR_JAVA_HOME set "JAVAC=%CEDAR_JAVA_HOME%\bin\javac.exe"
if not defined CEDAR_JAVA_HOME if defined JAVA_HOME set "JAVAC=%JAVA_HOME%\bin\javac.exe"
if not exist "build\classes" mkdir "build\classes"
if errorlevel 1 (popd & exit /b 1)
> "build\sources.list" (for %%F in (src\main\java\cedar\*.java) do echo src/main/java/cedar/%%~nxF)
"%JAVAC%" --release 17 -Xlint:all -d build/classes @build/sources.list
set "RESULT=%ERRORLEVEL%"
if %RESULT%==0 echo Compiled Cedar Campus for Java 17.
popd
exit /b %RESULT%
