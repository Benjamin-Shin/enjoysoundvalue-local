# EnjoySoundValue Local

음가담 영상 편집용 Windows 로컬 서버입니다. 음성 합성(Supertonic 3)과 영상 합치기(FFmpeg)를 사용자 PC의 `127.0.0.1:8790`에서 합니다. 고른 영상과 음악은 웹 서버로 올라가지 않습니다.

웹 앱 저장소는 포함하지 않습니다.

## 설치

[최신 릴리스](https://github.com/Benjamin-Shin/enjoysoundvalue-local/releases/latest)의 `EnjoySoundValueLocal-Setup.exe`를 실행합니다. Python과 관리자 권한은 필요 없습니다. 사용자 폴더에 설치되고, 시작 메뉴의 EnjoySoundValue Local이 `127.0.0.1:8790` 서버를 켭니다. 제거해도 받은 음성 모델과 연결 토큰은 남습니다.

Windows가 서명되지 않은 앱이라고 경고하면 추가 정보에서 실행을 누르면 됩니다. 코드 서명은 아직 없습니다.

음가담 영상 편집 페이지에서 **로컬 서버 사용**을 한 번 누르면 이 브라우저와 연결됩니다. 허용되는 페이지는 `https://sv.enjoydamul.kr`과 로컬 개발 주소뿐입니다.

음성 모델은 exe에 들어 있지 않습니다. 처음 음성을 만들 때 `%LOCALAPPDATA%\EnjoySoundValue\supertonic-3`로 받습니다(약 400MB). 고지는 `MODEL_LICENSE_NOTICE.txt`에 있습니다.

## 개발

Python 3.9 이상이 PATH에 있어야 합니다.

```powershell
.\install.ps1
.\run.ps1
```

`install.ps1`은 가상환경을 만들고, FFmpeg LGPL win64 빌드와 자막 글꼴을 받습니다. `.\build.ps1`은 PyInstaller로 실행 파일을 만든 뒤 Inno Setup으로 `dist\EnjoySoundValueLocal-Setup.exe`를 만듭니다. Inno Setup이 없으면 그 스크립트가 컴파일러를 `.tools\innosetup`에 받습니다.

## 라이선스

이 저장소의 서버 코드는 MIT입니다. FFmpeg 실행 파일은 LGPL이고 별도 프로세스로만 실행합니다. 자막 글꼴은 SIL Open Font License입니다. Supertonic 코드는 MIT이고, 모델 가중치는 OpenRAIL-M이며 이 저장소에 포함하지 않습니다.
