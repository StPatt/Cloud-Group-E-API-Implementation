Start-Job -ScriptBlock {
    Start-Sleep 4
    Start-Process "http://127.0.0.1:5000"
} | Out-Null

flask --app app run --debug