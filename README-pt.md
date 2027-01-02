# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | [Español](README-es.md) | **Português** | [Français](README-fr.md) | [Deutsch](README-de.md) | [Русский](README-ru.md)

Pacote de SOPs setoriais somente leitura e skill CUA (Computer-Use Agent) para **DeepSeek Harness (DSH 0.3/0.4.x)**: cobre `bank-statement-export`, `invoice-reconciliation-export` e `legacy-erp-report-export` com portões de aprovação humana G0–G3, checkpoints e validação de evidências mascaradas com duplo SHA-256 (estado atual `draft` / `not-field-validated`, validado apenas em simulação sintética).

## Instalação

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **Compatibilidade**: DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0` (cobre `0.4.0-rc.1` e o modo PTC padrão de `0.4.1-alpha.1`), Node.js `^24.22.3 || >=26.13.1`, zero dependências npm de runtime.
- **Carregamento**: Registra a skill `cua-industry-sop` em sessões Chat do DSH via Cordis bundle; para instalação avulsa execute `python3 install_skill.py`.

## Componentes e comandos

Pacote SOP somente de skill (sem Web UI própria) com os seguintes componentes e comandos de validação offline:

| Componente | Entrada | Finalidade |
| --- | --- | --- |
| Provedor de skill DSH | `lib/index.js` / `cordis.patch.yml` | Registra a skill `cua-industry-sop` em sessões Chat via Cordis bundle. |
| Simulador dry-run offline | `npm run dry-run` (`python3 sim/dry_run.py --all`) | Simula as três SOPs somente leitura de 14 etapas em ambiente sintético. |
| Validador de esquema e evidência | `npm run validate` (`python3 validate.py --all`) | Valida SOPs e manifestos de duplo SHA-256 contra JSON Schema 2020-12. |
| Suíte completa de verificação | `npm run verify` | Executa em sequência `dry_run.py`, `validate.py`, `pytest` e testes Node. |
| Instalador avulso de skill | `npm run install-skill` (`python3 install_skill.py`) | Instala `skill/` no diretório local de skills do DSH. |

## Fluxo típico

1. **Inspecionar SOPs e portões**: Carregue `cua-industry-sop` em uma sessão `Standard` para consultar as três SOPs e os portões `approve_once` G0–G3.
2. **Validação sintética offline**: Execute `pnpm run verify` (ou `pnpm run check`) para rodar dry-run, validação de esquema e testes.
3. **Piloto presencial**: Antes do uso produtivo, conclua a lista de validação local em [PILOT.md](PILOT.md) em uma máquina macOS/Windows suportada com conta somente leitura.

## Configuração

Montado via `cordis.patch.yml` sem necessidade de chaves adicionais de configuração. Veja detalhes em [docs/configuration.md](docs/configuration.md).

## Segurança e privacidade

- **Aviso de status (`draft` / `not-field-validated`)**: Validado apenas em simulação offline e testes automatizados; nunca se conecta a bancos ou ERPs reais nem substitui aprovação humana.
- **Portões Fail-Closed e evidências mascaradas**: Todos os portões G0–G3 exigem aprovação única e abortam diante de qualquer janela de escrita. Detalhes em [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md).

## Documentação e licença

- Ficha de mercado em chinês: [docs/MARKET-zh.md](docs/MARKET-zh.md) · Ficha em inglês: [docs/MARKET-en.md](docs/MARKET-en.md)
- Guia piloto: [PILOT.md](PILOT.md) · Registro de verificação: [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- Roteiro de capturas de tela: [docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- Licença: Apache-2.0 (consulte [LICENSE](LICENSE))
