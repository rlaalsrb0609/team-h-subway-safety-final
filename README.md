# 팀 H 지하철 안전요원 배치
Windows에서 Python 3.11 이상과 VS Code를 사용한다. ZIP을 풀고 README.md와 server.py가 함께 보이는 폴더를 VS Code에서 연다.

## 압축을 풀고 폴더 확인하기
GitHub에서 Code → Download ZIP으로 받은 파일을 먼저 모두 압축 푼다. VS Code의 파일 → 폴더 열기에서 README.md, server.py, requirements.txt가 함께 보이는 폴더를 선택한다. 같은 이름의 폴더가 두 겹이면 안쪽 폴더를 연다.

새 PowerShell 터미널에서 설치 전에 다음 명령을 실행한다.
```powershell
'requirements.txt','server.py','dashboard.py','data/facilities.xlsx','data/sample/20261122.csv' | ForEach-Object { "$_  $(Test-Path -LiteralPath $_)" }
```
다섯 줄 모두 True이면 아래 설치를 시작한다. requirements.txt가 False이면 파일 → 폴더 열기로 위치를 다시 선택하고 새 터미널을 연다. 코드만 True이고 데이터가 False이면 저장소에 data 폴더가 올라갔는지 확인한다.

## 실행
VS Code에서 터미널 → 새 터미널을 눌러 PowerShell을 열고 아래 명령을 한 줄씩 실행한다. 설치가 성공한 뒤 서버를 시작한다.
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn server:app --port 8000
```
첫 터미널을 켜 둔 채 같은 폴더에서 두 번째 터미널을 열고 실행한다.
```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```
이메일 입력란이 뜨면 Enter를 누른다. 브라우저에서 http://localhost:8501 을 연다.

### Mac에서 실행
Mac은 VS Code에서 터미널 → 새 터미널(zsh)을 열고 아래 명령을 한 줄씩 실행한다. 폴더 확인은 `ls requirements.txt server.py dashboard.py data/facilities.xlsx data/sample/20261122.csv`로 다섯 파일이 모두 보이면 된다.
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn server:app --port 8000
```
첫 터미널을 켜 둔 채 두 번째 터미널에서 실행한다.
```bash
.venv/bin/python -m streamlit run dashboard.py
```
인증키를 쓸 때는 `cp .env.example .env`로 파일을 만든 뒤 편집한다.

## 시연
배치 예정일을 고르고 ‘역별 우선순위 조회’를 누른다. 키가 없으면 화면에 ‘샘플’과 실제 분석일 2026-11-22가 표시된다. 12~18시 탭에서 역 수 30을 입력하고 자동 체크한다. 총인원 2,000명을 입력해 추천 인원 합계를 확인한다. 여러 구간에서 선택하면 총인원을 선택한 모든 역·구간에 나누어 배분한다.

## 실제 API 사용
공공데이터포털에서 서울교통공사_역별승하차인원 활용 승인을 받은 사람은 server.py 옆에 .env 파일을 만들고 아래 값에 본인의 일반 인증키를 넣는다. .env는 개인 PC에 보관한다.
```dotenv
DATA_GO_KR_API_KEY=본인의_인증키
```
첫 터미널에서 Ctrl+C를 누른 뒤 위 uvicorn 명령으로 서버를 다시 시작한다. 화면에서 다시 조회하면 배치 예정일 7일 전의 API 자료를 요청한다. 화면의 자료 출처와 실제 분석일을 확인한다. 조회 결과가 0건이면 데이터가 있는 날짜로 다시 조회한다. "서울교통공사_역별승하차인원" 데이터는 조회일 기준 1주일 전까지의 데이터만 제공한다.

## 계산
우대권 승차·하차를 호선·역·6시간 구간별로 합산한다. 시설 파일 두 번째 시트의 환승역 설비 수는 역별로 합쳐 연결한다. 우선순위는 승하차 점수 × 80% + 시설 부족 점수 × 20%다. 선택한 행의 점수 비율로 인원을 분배하고 정수 배분 뒤 남는 인원은 소수점 나머지가 큰 순서로 한 명씩 배정한다.
## 제출 자료
- docs/requirements.md — 최종 구현 기준 요구사항 1쪽
- docs/counts.md — 6시간 단위 집계와 시설 매칭 건수 검증
- prompts.md — 팀의 AI 요청과 수정 기록
- server.py — 공공 API 수집, 정리·결합, FastAPI
- dashboard.py — 역 선택 및 인원 배분 화면

인증키를 설정할 때 PowerShell에서 `Copy-Item .env.example .env`를 실행한 뒤 .env를 편집한다. GitHub에는 빈 .env.example을 포함하고 .env는 제외한다.

## GitHub 업로드와 교차 실행
압축을 풀고 README.md와 같은 위치의 파일 7개와 data, docs 두 폴더를 함께 선택해 업로드한다. 상위 폴더를 한 겹 더 넣으면 실행 경로가 달라진다. 업로드 뒤 Code 화면에서 data/sample/20261122.csv, data/facilities.xlsx, docs/requirements.md, docs/counts.md, docs/cross-test.md를 각각 열어 확인한다.

다른 팀은 저장소에서 새로 받은 ZIP으로 위 시연을 진행한다. 팀은 실제로 받은 결과를 docs/cross-test.md에 기록하고, 수정 후 다시 실행한 결과도 남긴다. 각 팀원은 본인이 수행한 변경을 자신의 GitHub 계정으로 커밋한다.
