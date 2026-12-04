$flaskJob = Start-Job -ScriptBlock {
    flask --app app run --debug
}

Start-Sleep 4

Start-Process "http://127.0.0.1:5000"

try {
    Receive-Job -Job $flaskJob -Wait
}
finally {
    Stop-Job -Job $flaskJob
    Remove-Job -Job $flaskJob
}