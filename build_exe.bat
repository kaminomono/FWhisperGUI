@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title FWhisperGUI 打包工具

REM 使用方式
REM - 雙擊本檔: 自動挑選版本最新的 whisper_gui*.py, 也可從選單改選其他檔案
REM - 或把 .py 檔拖曳到本 .bat 上, 直接開始打包
REM 版本命名規則: whisper_gui_YYYYMMDD.py, 同一天的新版加 _v2 _v3 ...
REM   例如 whisper_gui_20261103.py (當天第1版) 小於 whisper_gui_20261103_v2.py
REM   排序依 日期 -> 當天版次 -> 修改時間, 版次以數字比較 (v10 大於 v9)
REM   不符合此命名的檔案排在最後, 彼此依修改時間排序
REM 本檔儲存為 Big5 ANSI (code page 950), 請勿執行 chcp 65001, 也不要另存成 UTF-8
REM 若需編輯: 記事本 另存新檔 編碼選 ANSI

set "SRC=%~1"
if defined SRC goto checksrc

:menu
set "AUTO="
for /f "usebackq delims=" %%F in (`powershell -NoProfile -Command "Get-ChildItem -Filter whisper_gui*.py -File | ForEach-Object { $m=[regex]::Match($_.BaseName,'(\d{8})(?:[_-]?v(\d+))?$'); $d=0; $v=1; if($m.Success){ $d=[int64]$m.Groups[1].Value; if($m.Groups[2].Success){ $v=[int]$m.Groups[2].Value } }; [pscustomobject]@{N=$_.Name;D=$d;V=$v;T=$_.LastWriteTime} } | Sort-Object D,V,T -Descending | ForEach-Object { $_.N }"`) do if not defined AUTO set "AUTO=%%F"
cls
echo ==================================================
echo   FWhisperGUI 打包成 exe
echo ==================================================
echo.
if defined AUTO echo   [1] 打包最新版本: !AUTO!
echo   [2] 開啟對話框選擇 .py 檔
echo   [3] 列出本資料夾所有 .py 檔 (新版在前)
echo   [Q] 離開
echo.
choice /c 123Q /n /m "請選擇: "
if errorlevel 4 exit /b 0
if errorlevel 3 goto list
if errorlevel 2 goto browse
if not defined AUTO goto menunone
set "SRC=%~dp0!AUTO!"
goto checksrc

:menunone
echo.
echo 本資料夾找不到 whisper_gui*.py, 請改選 2 或 3
pause
goto menu

:browse
set "PICKDIR=%~dp0"
set "SRC="
for /f "usebackq delims=" %%F in (`powershell -NoProfile -STA -Command "Add-Type -AssemblyName System.Windows.Forms; $f=New-Object System.Windows.Forms.Form; $f.TopMost=$true; $d=New-Object System.Windows.Forms.OpenFileDialog; $d.InitialDirectory=$env:PICKDIR; $d.Filter='Python (*.py)|*.py'; $d.Title='Select .py'; if($d.ShowDialog($f) -eq 'OK'){$d.FileName}"`) do set "SRC=%%F"
if defined SRC goto checksrc
echo.
echo 未選擇檔案
pause
goto menu

:list
set "N=0"
for /f "usebackq delims=" %%F in (`powershell -NoProfile -Command "Get-ChildItem -Filter *.py -File | ForEach-Object { $m=[regex]::Match($_.BaseName,'(\d{8})(?:[_-]?v(\d+))?$'); $d=0; $v=1; if($m.Success){ $d=[int64]$m.Groups[1].Value; if($m.Groups[2].Success){ $v=[int]$m.Groups[2].Value } }; [pscustomobject]@{N=$_.Name;D=$d;V=$v;T=$_.LastWriteTime} } | Sort-Object D,V,T -Descending | ForEach-Object { $_.N }"`) do (
    set /a N+=1
    set "ITEM!N!=%%F"
)
if "%N%"=="0" goto listnone
echo.
for /l %%K in (1,1,%N%) do echo   [%%K] !ITEM%%K!
echo.
set "IDX="
set /p "IDX=輸入編號後按 Enter, 直接按 Enter 返回選單: "
if not defined IDX goto menu
echo !IDX!| findstr /r "^[0-9][0-9]*$" >nul
if errorlevel 1 goto menu
if !IDX! GTR %N% goto menu
if !IDX! LSS 1 goto menu
for %%I in (!IDX!) do set "SRC=!ITEM%%I!"
goto checksrc

:listnone
echo.
echo 本資料夾沒有 .py 檔案
pause
goto menu

:checksrc
if not exist "%SRC%" goto errnofile
for %%A in ("%SRC%") do (
    set "SRC=%%~fA"
    set "SRCNAME=%%~nA"
    set "SRCEXT=%%~xA"
    set "OUTDIR=%%~dpA"
)
if /i not "%SRCEXT%"==".py" goto errext

set "EXENAME=%SRCNAME%"
if /i "%SRCNAME:~0,11%"=="whisper_gui" set "EXENAME=FWhisperGUI"
set "ICONFLAG="
if exist "%OUTDIR%%SRCNAME%.ico" set ICONFLAG=--icon "%OUTDIR%%SRCNAME%.ico"
if exist "%OUTDIR%whisper_gui.ico" if /i "%EXENAME%"=="FWhisperGUI" set ICONFLAG=--icon "%OUTDIR%whisper_gui.ico"

REM 尋找 Python: 優先用 py 啟動器 (預設會選已安裝的最新 3.x), 其次 PATH 上的 python
REM 需要 3.9 以上且含 tkinter
set "PY="
for %%C in (py python) do if not defined PY %%C --version >nul 2>&1 && set "PY=%%C"
if not defined PY goto errpython
%PY% -c "import tkinter, sys; sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>&1
if errorlevel 1 goto errtk
for /f "delims=" %%V in ('%PY% -c "import sys;print(sys.version.split()[0])"') do set "PYVER=%%V"
echo.
echo 使用 Python !PYVER!  (%PY%)
echo 來源檔案: %SRC%

REM 打包用虛擬環境: 若 Python 版本與上次不同, 自動重建
set "VPY=.buildvenv\Scripts\python.exe"
set "NEEDVENV="
if not exist "%VPY%" set "NEEDVENV=1"
if exist ".buildvenv\pyver.txt" (
    set /p OLDVER=<".buildvenv\pyver.txt"
    if not "!OLDVER!"=="!PYVER!" set "NEEDVENV=1"
)
if exist "%VPY%" "%VPY%" --version >nul 2>&1 || set "NEEDVENV=1"
if defined NEEDVENV call :makevenv
if errorlevel 1 goto errvenv

echo.
echo 安裝 / 更新 PyInstaller 與 tkinterdnd2 拖曳檔案支援套件 ...
"%VPY%" -m pip install --upgrade pyinstaller tkinterdnd2
if errorlevel 1 goto retrypip
goto build

:retrypip
echo.
echo 安裝失敗, 以 --no-cache-dir 重試 ...
"%VPY%" -m pip install --no-cache-dir --upgrade pyinstaller tkinterdnd2
if errorlevel 1 goto errpip

:build
echo.
echo 打包 %SRCNAME%.py 為 %EXENAME%.exe ...
if exist ".buildtmp" rmdir /s /q ".buildtmp" >nul 2>&1
"%VPY%" -m PyInstaller --onefile --windowed --name "%EXENAME%" %ICONFLAG% --clean --noconfirm --distpath ".buildtmp" --workpath ".buildtmp\work" --specpath ".buildtmp" "%SRC%"
if errorlevel 1 goto errbuild
if not exist ".buildtmp\%EXENAME%.exe" goto errbuild
move /y ".buildtmp\%EXENAME%.exe" "%OUTDIR%%EXENAME%.exe" >nul
if errorlevel 1 goto errmove
rmdir /s /q ".buildtmp" >nul 2>&1

echo.
echo ==================================================
echo   打包完成: %OUTDIR%%EXENAME%.exe
echo   來源版本: %SRCNAME%.py
echo ==================================================
echo 注意: 使用者電腦仍需有 Python 3.9 以上, 程式會自動偵測
echo       找不到時, 會詢問是否用 winget 自動安裝 Python 3.12
goto end

:makevenv
if exist ".buildvenv" rmdir /s /q ".buildvenv" >nul 2>&1
echo 建立打包用虛擬環境 .buildvenv ...
%PY% -m venv .buildvenv
if errorlevel 1 exit /b 1
"%VPY%" -m pip install --upgrade pip setuptools wheel >nul 2>&1
>".buildvenv\pyver.txt" echo !PYVER!
ver >nul
exit /b 0

:errnofile
echo.
echo 找不到檔案: %SRC%
goto fail

:errext
echo.
echo 這不是 .py 檔案: %SRCNAME%%SRCEXT%
goto fail

:errpython
echo.
echo 找不到 Python, 請先安裝 Python 3.10 以上版本
echo https://www.python.org/downloads/
echo 安裝時請勾選 Add python.exe to PATH
goto fail

:errtk
echo.
echo 找到的 Python 版本過舊, 或沒有包含 tkinter
echo 請重新安裝 Python 3.10 以上, 並確認勾選 tcl/tk and IDLE
goto fail

:errvenv
echo.
echo 無法建立虛擬環境 .buildvenv
goto fail

:errpip
echo.
echo PyInstaller 安裝失敗, 請檢查網路連線後重試
goto fail

:errbuild
echo.
echo PyInstaller 打包失敗, 請查看上方錯誤訊息
goto fail

:errmove
echo.
echo 無法移動 exe 到 %OUTDIR%%EXENAME%.exe
echo 可能原因: 舊的 exe 正在執行中, 或資料夾沒有寫入權限
goto fail

:fail
echo.
echo 打包失敗
pause
exit /b 1

:end
echo.
pause
