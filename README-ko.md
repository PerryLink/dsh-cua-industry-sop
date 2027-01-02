# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | **한국어** | [हिन्दी](README-hi.md) | [Español](README-es.md) | [Português](README-pt.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Русский](README-ru.md)

**DeepSeek Harness(DSH 0.3/0.4.x)**용 읽기 전용 산업 CUA(Computer-Use Agent) SOP 번들 및 스킬 패키지입니다. `bank-statement-export`, `invoice-reconciliation-export`, `legacy-erp-report-export` 3종 읽기 전용 내보내기 절차에 G0–G3 수동 승인 게이트, 체크포인트, 이중 SHA-256 마스킹 증거 검증을 제공합니다(현재 `draft` / `not-field-validated` 합성 드라이런 검증 상태).

## 설치

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **호환성**: DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0`(`0.4.0-rc.1` 및 `0.4.1-alpha.1` 기본 PTC 모드 포함), Node.js `^24.22.3 || >=26.13.1`, npm 런타임 의존성 없음.
- **등록 방식**: Cordis bundle을 통해 DSH Chat 세션에 `cua-industry-sop` 스킬을 등록합니다. 단독 설치는 `python3 install_skill.py`로 실행할 수 있습니다.

## 구성 요소 및 명령

독립 Web UI가 없는 스킬 전용 SOP 번들이며 다음 구성 요소와 오프라인 검증 명령을 제공합니다.

| 구성 요소 | 진입점 | 용도 |
| --- | --- | --- |
| DSH 스킬 제공자 | `lib/index.js` / `cordis.patch.yml` | Cordis bundle로 Chat 세션에 `cua-industry-sop` 스킬 등록. |
| 오프라인 드라이런 | `npm run dry-run`(`python3 sim/dry_run.py --all`) | 합성 환경에서 3종 14단계 읽기 전용 SOP 전체 시뮬레이션. |
| 스키마·증거 검증기 | `npm run validate`(`python3 validate.py --all`) | JSON Schema 2020-12로 SOP 및 이중 SHA-256 마스킹 증거 검증. |
| 통합 검증 스크립트 | `npm run verify` | `dry_run.py`, `validate.py`, `pytest`, Node 계약 테스트 순차 실행. |
| 단독 스킬 설치기 | `npm run install-skill`(`python3 install_skill.py`) | `skill/`을 로컬 DSH 스킬 디렉터리에 설치. |

## 주요 사용 흐름

1. **SOP 및 승인 게이트 확인**: `Standard` 세션에서 `cua-industry-sop` 스킬을 불러와 3종 SOP와 G0–G3 `approve_once` 승인 게이트를 확인합니다.
2. **오프라인 합성 검증**: `pnpm run verify`(또는 `pnpm run check`)로 드라이런, 스키마 검증, 테스트를 실행합니다.
3. **실기기 현장 검증**: 실무 적용 전 macOS/Windows 실기기와 읽기 전용 계정으로 [PILOT.md](PILOT.md)의 현장 검증 체크리스트를 완료해야 합니다.

## 설정

`cordis.patch.yml`로 마운트되며 별도의 플러그인 설정 키가 필요하지 않습니다. 자세한 내용은 [docs/configuration.md](docs/configuration.md)를 참조하세요.

## 보안 및 개인정보

- **상태 고지(`draft` / `not-field-validated`)**: 오프라인 합성 드라이런과 자동 테스트만 완료되었으며 실제 은행·ERP 시스템에 연결하지 않고 사람 승인을 대체하지 않습니다.
- **Fail-Closed 게이트 및 마스킹 증거**: G0–G3 모두 1회 승인을 강제하며 쓰기 대화상자 감지 시 즉시 중단·롤백합니다. 검증 기록은 [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)를 참조하세요.

## 문서 및 라이선스

- 중국어 마켓 안내: [docs/MARKET-zh.md](docs/MARKET-zh.md) · 영어 마켓 안내: [docs/MARKET-en.md](docs/MARKET-en.md)
- 파일럿 가이드: [PILOT.md](PILOT.md) · 검증 기록: [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- 스크린샷 계획: [docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- 라이선스: Apache-2.0 ([LICENSE](LICENSE) 참조)
