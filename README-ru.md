# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | [Español](README-es.md) | [Português](README-pt.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | **Русский**

Пакет отраслевых регламентов (SOP) только для чтения и навыка CUA (Computer-Use Agent) для **DeepSeek Harness (DSH 0.3/0.4.x)**: охватывает `bank-statement-export`, `invoice-reconciliation-export` и `legacy-erp-report-export` с ручными шлюзами одобрения G0–G3, контрольными точками и проверкой обезличенных доказательств по двойному SHA-256 (текущий статус: `draft` / `not-field-validated`, проверено только на синтетическом прогоне).

## Установка

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **Совместимость**: DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0` (включая `0.4.0-rc.1` и режим PTC по умолчанию в `0.4.1-alpha.1`), Node.js `^24.22.3 || >=26.13.1`, без runtime-зависимостей npm.
- **Подключение**: Регистрирует навык `cua-industry-sop` в сессиях Chat через Cordis bundle; автономная установка навыка выполняется командой `python3 install_skill.py`.

## Компоненты и команды

Пакет SOP без отдельного Web UI, включающий следующие компоненты и офлайн-команды проверки:

| Компонент | Точка входа | Назначение |
| --- | --- | --- |
| Провайдер навыка DSH | `lib/index.js` / `cordis.patch.yml` | Регистрирует навык `cua-industry-sop` в Chat через Cordis bundle. |
| Офлайн-симулятор dry-run | `npm run dry-run` (`python3 sim/dry_run.py --all`) | Синтетически прогоняет все три 14-шаговых SOP только для чтения. |
| Валидатор схем и доказательств | `npm run validate` (`python3 validate.py --all`) | Проверяет SOP и манифесты с двойным SHA-256 по JSON Schema 2020-12. |
| Полная проверка | `npm run verify` | Последовательно запускает `dry_run.py`, `validate.py`, `pytest` и Node-тесты. |
| Установщик навыка | `npm run install-skill` (`python3 install_skill.py`) | Устанавливает `skill/` в локальный каталог навыков DSH. |

## Типовой сценарий

1. **Просмотр SOP и шлюзов**: Загрузите `cua-industry-sop` в сессии `Standard`, чтобы изучить три регламента и шлюзы однократного подтверждения (`approve_once`) G0–G3.
2. **Офлайн-проверка**: Выполните `pnpm run verify` (или `pnpm run check`) для прогона симулятора, валидации схем и тестов.
3. **Полевая валидация**: Перед внедрением выполните чек-лист [PILOT.md](PILOT.md) на реальной машине macOS/Windows под учётной записью только для чтения.

## Конфигурация

Подключается через `cordis.patch.yml` и не требует дополнительных ключей конфигурации. Подробности см. в [docs/configuration.md](docs/configuration.md).

## Безопасность и приватность

- **Статус (`draft` / `not-field-validated`)**: Пройдены только офлайн-симуляция и автотесты; пакет не подключается к реальным банкам или ERP и не заменяет подтверждение человека.
- **Шлюзы Fail-Closed и обезличивание**: Все шлюзы G0–G3 требуют разового одобрения и прерывают процесс при любом диалоге записи. Подробности см. в [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md).

## Документация и лицензия

- Описание для маркета (китайский): [docs/MARKET-zh.md](docs/MARKET-zh.md) · (английский): [docs/MARKET-en.md](docs/MARKET-en.md)
- Руководство пилота: [PILOT.md](PILOT.md) · Журнал проверки: [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- План скриншотов: [docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- Лицензия: Apache-2.0 (см. [LICENSE](LICENSE))
