# Signal Oscillator (iPhone PWA)
폴더 없는 평면 구조. 아이폰 Safari에서 파일 다중 선택으로 업로드 가능.

1. 저장소 생성 → Add file → Upload files → 이 폴더의 파일 전부 선택 (update.yml 제외 가능)
2. Add file → Create new file → 파일명에 `.github/workflows/update.yml` 입력(슬래시가 폴더를 자동 생성) → update.yml 내용 붙여넣기 → Commit
3. Settings → Actions → General → Workflow permissions → Read and write
4. Actions → update-data → Run workflow (data.json 생성)
5. Settings → Pages → main / root
6. Safari에서 페이지 열기 → 공유 → 홈 화면에 추가
