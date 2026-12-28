@echo off
setlocal
pushd "%~dp0" || (echo Extract the full course ZIP first. & pause & exit /b 1)
set "lab_python="
py -3 -X utf8 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "lab_python=py -3"
if not defined lab_python (
    python -X utf8 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "lab_python=python"
)
if not defined lab_python (
    echo Python 3.11 or newer is required. Check your Python installation.
    popd
    pause
    exit /b 1
)
%lab_python% -B -X utf8 "start.py"
set "lab_result=%errorlevel%"
popd
echo Press any key to close this window.
pause >nul
exit /b %lab_result%
