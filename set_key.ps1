# GenRank API 키를 이 컴퓨터의 .env 파일에만 저장한다. 입력한 글자는 화면에 보이지 않는다.
$s = Read-Host "GenRank API 키를 붙여 넣고 Enter" -AsSecureString
$k = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)).Trim()
if ($k -notmatch '^grk_\S+$') { Write-Host "키는 grk_ 로 시작해야 합니다. 저장하지 않았습니다."; exit 1 }
[IO.File]::WriteAllText((Join-Path $PSScriptRoot '.env'), "GENRANK_API_KEY=$k`n")
Write-Host "저장했습니다. 이제 Claude에게 '키 넣었어'라고 말해 주세요."
