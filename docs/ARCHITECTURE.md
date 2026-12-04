# Will 구조

## 한눈에

```
FloatingIcon (항상 위, 프레임리스)
      │ 클릭 / Ctrl+Shift+A
      ▼
AnalysisPanel ── ChatArea ── FactoryBackdrop (로봇 공장 애니메이션, 작업 중에만)
      │            └── Bubble / TypingBubble (말풍선)
      │ 질문
      ▼
AppController.analyze()
      ├─ capture.capture_screen()          mss → Pillow → JPEG(≤1560px)
      └─ AnalysisWorker(QThread)
            └─ CrossChecker.run()
                  ├─ primary.generate()     1차 분석
                  ├─ reviewer.generate()    다른 엔진들이 원본 화면과 대조 (VERDICT/CONFIDENCE/NOTES/FINAL)
                  └─ primary.generate()     합성 → AnalysisResult
      ▼
ChatArea.add_result() → 말풍선 + 액션 칩
```

## 모듈

| 파일 | 역할 | Qt 의존 |
| --- | --- | --- |
| `config.py` | `.env`(키) / `config.json`(설정) 읽기·쓰기, 제공자 정의 | 없음 |
| `capture.py` | 화면 캡처, 리사이즈, JPEG 인코딩, 모니터 목록 | 없음 |
| `prompts.py` | 모드별 프롬프트(도움 수준 포함), 검증 응답 파서(라벨/JSON) | 없음 |
| `engines.py` | Gemini / OpenAI / Claude REST 호출과 오류 분류 | 없음 |
| `crosscheck.py` | 1차 분석 → 검토 → 합성 파이프라인, 형식적 동의 거르기 | 없음 |
| `actions.py` | 복사·검색·메모 액션과 확장 등록 | 없음(클립보드는 지연 import) |
| `markdown_lite.py` | 모델 답변 → QLabel/QTextDocument HTML | 없음 |
| `hotkey.py` | 윈도우 `RegisterHotKey` 스레드 (Qt 없으면 파싱만) | 선택 |
| `theme.py` | 검푸른(딥 네이비) 색 토큰, QSS, 그림자 | 있음 |
| `worker.py` | 분석 QThread, 시그널 | 있음 |
| `app.py` | 앱 조립, 트레이, 설정 반영, 분석 흐름 | 있음 |
| `__main__.py` | `python -m sketchbook` 진입점(pythonw 용) | 있음 |
| `single_instance.py` | QLocalServer 기반 단일 실행 잠금 | 있음 |
| `ui/bubbles.py` | 말풍선(RichText 본문, 썸네일, 칩) | 있음 |
| `ui/chat.py` | 스크롤 + 배경(z-order 로 말풍선 아래) | 있음 |
| `ui/factory.py` | 모드별 로봇 공장 장면(편성·소품·협업, 순수 QPainter) | 있음 |
| `ui/robot_art.py` | 로봇·드론·렌치·돋보기·카드·방패·조준·스캔 빔 그리기 | 있음 |
| `ui/floating_icon.py` | 플로팅 아이콘, 드래그, 우클릭 메뉴 | 있음 |
| `ui/panel.py` | 헤더·모드·채팅·입력·상태 | 있음 |
| `ui/settings_dialog.py` | 키 입력, 연결 테스트, 캡처/모양 설정 | 있음 |

UI 없는 코어(config~actions)는 네트워크 없이 테스트할 수 있게 분리되어 있습니다.

## 로봇 공장(배경 애니메이션)

`FactoryScene` 은 위젯과 무관하게 `paint(painter, rect)` 로만 그린다(`advance(dt)` 로 시간 진행).
`ChatArea` 의 `FactoryBackdrop` 이 말풍선 뒤에 깔리고, 작업 중일 때만 밝아진다.

| 공장 모드 | 편성·소품 |
| --- | --- |
| `game` | 컨베이어 5대 + 드론 2대(스캔 빔), 레이더·조준 마커·방패·홀로그램 큐브 |
| `study` | 컨베이어 5대 + 드론 2대, 렌치·돋보기·코드 카드·문서 카드, 설계 도면·작업대·체크 스파크 |
| `question` | 앞줄 협업 2대(파랑/보라) + 뒤줄 4대 + 드론 2대, 데이터 아치·합체 큐브 |
| `verifying` | 앞줄 협업 4대 + 뒤줄 4대 + 드론 2대, 빠른 데이터 합체 |

- 모드 이름은 `normalize_mode()` 가 맞춘다(`free → question`, `task → study`).
- 분석 단계 키는 `stage_mode()` 가 공장 모드로 바꾼다(`review`·`merge`·`self` → `verifying`, `analyze` → 패널 모드 유지).
- `AnalysisWorker` 는 `stage(str)`(문구)와 `stageKey(str)`(단계 키)를 함께 내보내고, `AppController` 가 `panel.set_factory_stage()` 로 연결한다.
- 뒤줄 로봇(`Walker.lane=1`, `span`)은 보조 컨베이어를 왕복해 가운데를 비워 둔다.

## 교차 검증 규칙

1. **엔진 우선순위**: `gemini → openai → anthropic` (무료 우선). 키가 있는 것만 사용.
2. **검토자**: 1차 엔진을 뺀 나머지. 각자 `VERDICT / CONFIDENCE / NOTES / FINAL` 형식으로 응답.
3. **합성**: 1차 엔진이 검증 의견을 반영해 최종 답을 하나로. `CONFIDENCE:` 값을 확신도로 사용.
4. **실패 처리**: 검토 실패 → 경고만 남기고 계속. 합성 실패 → 가장 신뢰도 높은 검토 답변. 전부 실패 → 1차 초안.
5. **키 1개**: `self_verify` 가 켜져 있으면 같은 모델에 2차 검토를 요청(자체 검증 배지).

## 확장 지점

- **새 엔진**: `BaseEngine` 을 상속해 `_generate()` 구현 → `ENGINE_CLASSES` 에 등록 → `config.PROVIDERS` 에 항목 추가.
- **새 액션**: `ActionRouter.register(ActionSpec(...), handler)` — 말풍선 칩이 자동으로 늘어납니다.
- **새 모드**: `prompts.MODES` 와 `SYSTEM_PROMPTS` 에 추가하면 패널 모드 버튼과 프롬프트가 함께 생성됩니다.
- **배경 연출**: `FactoryScene.paint()` 안에서 그리기만 하면 시간 진행은 `advance(dt)` 가 처리합니다.
- **새 공장 모드**: `factory._MODE_ALIASES` · `_walkers_for()` · `_drones_for()` · `_collab_for()` 에 편성을 추가하면 됩니다.

## 오류 모델

`EngineError(message, status, kind, detail)` 하나로 모읍니다.

| kind | meaning | UI |
| --- | --- | --- |
| `auth` | 401/403 | “키를 다시 확인해 주세요” |
| `quota` | 429 | “잠시 뒤 다시 / 다른 키” |
| `network` | 연결 실패 | “인터넷 연결 확인” |
| `server` | 5xx | 재시도 후 실패 알림 |
| `blocked` | 안전 필터 | 사유 표시 |
| `parse` | 응답 형식 오류 | 빈 응답 안내 |
| `config` | 키/모델 없음 | 설정 열기 칩 |

## 실행 진입점

| 방법 | 명령 | 콘솔 |
| --- | --- | --- |
| `run.bat` (기본) | `start "" ".venv\Scripts\pythonw.exe" -m sketchbook` | 없음(설치 중에만 표시) |
| `run.bat --console` | `.venv\Scripts\python.exe -m sketchbook` | 유지(디버그) |
| 바탕화면 아이콘 | `make_shortcut.bat` → `pythonw.exe -m sketchbook` | 없음 |
| 직접 | `python main.py` / `python -m sketchbook` | 있음 |

`single_instance.SingleInstance` 가 이미 떠 있는 앱을 QLocalSocket 으로 감지하면, 새 프로세스는
`show` 신호만 보내고 바로 종료한다. 기존 앱은 `newConnection` 을 받아 `controller.show_panel()` 을 부른다.

## 스레드

- 분석은 `AnalysisWorker(QThread)`. 진행 단계는 `stage(str)` 시그널로 타이핑 말풍선에 표시.
- 전역 단축키는 별도 `QThread` 에서 `GetMessageW` 루프. 종료 시 `PostThreadMessageW(WM_QUIT)`.
- 공장 애니메이션은 메인 스레드 QTimer(33ms) — 그리는 양이 적어 부담이 없습니다.
