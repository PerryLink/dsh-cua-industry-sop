# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | **Español** | [Português](README-pt.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Русский](README-ru.md)

Paquete de SOP sectoriales de solo lectura y habilidad CUA (Computer-Use Agent) para **DeepSeek Harness (DSH 0.3/0.4.x)**: cubre `bank-statement-export`, `invoice-reconciliation-export` y `legacy-erp-report-export` con compuertas de aprobación humana G0–G3, puntos de control y verificación de evidencias redactadas con doble SHA-256 (estado actual `draft` / `not-field-validated`, validado solo en simulación sintética).

## Instalación

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **Compatibilidad**: DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0` (incluye `0.4.0-rc.1` y el modo PTC predeterminado de `0.4.1-alpha.1`), Node.js `^24.22.3 || >=26.13.1`, cero dependencias npm en tiempo de ejecución.
- **Carga**: Registra la habilidad `cua-industry-sop` en sesiones Chat de DSH mediante un Cordis bundle; también puede instalarse de forma independiente con `python3 install_skill.py`.

## Componentes y comandos

Paquete SOP solo de habilidad (sin Web UI independiente) con los siguientes componentes y comandos de verificación offline:

| Componente | Punto de entrada | Uso |
| --- | --- | --- |
| Proveedor de habilidad DSH | `lib/index.js` / `cordis.patch.yml` | Registra la habilidad `cua-industry-sop` en sesiones Chat mediante Cordis bundle. |
| Simulador dry-run offline | `npm run dry-run` (`python3 sim/dry_run.py --all`) | Simula las tres SOP de solo lectura de 14 pasos en entorno sintético. |
| Validador de esquema y evidencia | `npm run validate` (`python3 validate.py --all`) | Valida definiciones SOP y manifiestos con doble SHA-256 según JSON Schema 2020-12. |
| Suite de verificación completa | `npm run verify` | Ejecuta secuencialmente `dry_run.py`, `validate.py`, `pytest` y pruebas Node. |
| Instalador independiente | `npm run install-skill` (`python3 install_skill.py`) | Instala `skill/` en el directorio local de habilidades DSH. |

## Flujo habitual

1. **Revisar SOP y compuertas**: Carga `cua-industry-sop` en una sesión `Standard` para inspeccionar las tres SOP y las compuertas `approve_once` G0–G3.
2. **Verificación sintética offline**: Ejecuta `pnpm run verify` (o `pnpm run check`) para pasar dry-run, validación de esquema y pruebas.
3. **Piloto en sitio**: Antes de pasar a producción, completa la lista de validación presencial en [PILOT.md](PILOT.md) sobre un equipo macOS/Windows real con cuenta de solo lectura.

## Configuración

Se monta mediante `cordis.patch.yml` y no requiere claves de configuración adicionales. Consulta los detalles en [docs/configuration.md](docs/configuration.md).

## Seguridad y privacidad

- **Declaración de estado (`draft` / `not-field-validated`)**: Validado únicamente en simulación sintética y pruebas automatizadas; no se conecta a bancos ni ERP reales ni sustituye la aprobación humana.
- **Compuertas Fail-Closed y evidencia redactada**: Las compuertas G0–G3 exigen aprobación única y abortan ante cualquier diálogo de escritura. Ver registro en [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md).

## Documentación y licencia

- Ficha de mercado en chino: [docs/MARKET-zh.md](docs/MARKET-zh.md) · Ficha en inglés: [docs/MARKET-en.md](docs/MARKET-en.md)
- Guía piloto: [PILOT.md](PILOT.md) · Registro de verificación: [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- Plan de capturas de pantalla: [docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- Licencia: Apache-2.0 (ver [LICENSE](LICENSE))
