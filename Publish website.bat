@echo off
cd /d "%~dp0"
git add -A
git commit -m "Update website"
git push
echo.
echo Done. The live site updates in a minute or two.
pause
