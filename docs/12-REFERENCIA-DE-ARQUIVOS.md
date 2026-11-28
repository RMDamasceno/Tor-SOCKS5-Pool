# 12. Referência de arquivos

## Raiz

| Caminho | Função |
|---|---|
| `README.md` | Visão geral, instalação rápida e índice documental |
| `CHANGELOG.md` | Histórico de correções e alterações documentadas |
| `.env.example` | Modelo da variável de senha ControlPort |
| `.gitignore` | Exclusão de segredos e arquivos gerados |
| `docker-compose.yml` | Oito Tor nodes, Dispatcher, rede, volumes e healthchecks |
| `setup.ps1` | Validação do Docker e geração inicial do `.env` |
| `start.ps1` | Build e inicialização do stack |
| `status.ps1` | Estado dos containers e API |
| `stop.ps1` | Parada do stack preservando volumes |
| `verify.ps1` | Verificação de prontidão e egress Tor |
| `test_tor_dispatcher_concurrency.py` | Teste SOCKS5 concorrente |
| `test_tor_dispatcher_https_cleanup.py` | Teste HTTPS concorrente e limpeza |
| `test_tor_dispatcher_https_cleanup_certifi.py` | Variante HTTPS com bundle CA certifi |
| `verify_tor_circuit_lifecycle.py` | Verificação de associação e encerramento de stream/circuito |

## `config/`

| Caminho | Função |
|---|---|
| `config/settings.yaml` | Parâmetros de listener, API, limite, timeout, intervalo e backends |

## `dispatcher/`

| Caminho | Função |
|---|---|
| `dispatcher/__init__.py` | Marca o pacote Python |
| `dispatcher/main.py` | Inicializa pool, SOCKS e API |
| `dispatcher/config.py` | Modelos de configuração e carregamento YAML |
| `dispatcher/pool.py` | Monitoramento dos Tor nodes, seleção least-connections e limpeza de circuitos |
| `dispatcher/protocol.py` | Parser SOCKS5 e respostas |
| `dispatcher/socks_server.py` | Handshake e encaminhamento TCP |
| `dispatcher/api_server.py` | API HTTP e métricas |
| `dispatcher/requirements.txt` | Dependências Python |
| `dispatcher/Dockerfile` | Imagem Python não-root do Dispatcher |

## `tor/`

| Caminho | Função |
|---|---|
| `tor/Dockerfile` | Imagem Debian com Tor |
| `tor/entrypoint.sh` | Gera o `torrc` e inicia o Tor |

## `tests/`

| Caminho | Função |
|---|---|
| `tests/test_protocol.py` | Testes unitários do parser |
| `tests/test_pool.py` | Testes do seletor e resolução de backend |
| `tests/test_socks_dispatcher.py` | Teste de integração local com Tor simulado |
| `tests/test_stem_api.py` | Compatibilidade dos imports Stem |
| `tests/test_api_server.py` | Readiness HTTP e semântica das métricas |

## `docs/`

| Caminho | Função |
|---|---|
| `docs/01-ARQUITETURA.md` | Componentes, fluxo e capacidade |
| `docs/02-CONFIGURACAO.md` | Parâmetros e alterações |
| `docs/03-PROTOCOLO-SOCKS5.md` | Protocolo e limites |
| `docs/04-CICLO-DE-VIDA-DOS-CIRCUITOS.md` | Isolamento e limpeza |
| `docs/05-API-E-METRICAS.md` | Endpoints e indicadores |
| `docs/06-GARANTIAS-E-LIMITACOES.md` | Contrato funcional e não garantias |
| `docs/07-OPERACAO.md` | Procedimentos operacionais |
| `docs/08-SEGURANCA.md` | Fronteiras de confiança e hardening |
| `docs/09-TESTES-E-VALIDACAO.md` | Cobertura e evidências |
| `docs/10-SOLUCAO-DE-PROBLEMAS.md` | Diagnóstico |
| `docs/11-DESENVOLVIMENTO.md` | Manutenção e evolução |
| `docs/12-REFERENCIA-DE-ARQUIVOS.md` | Inventário documental |

## Arquivos e diretórios gerados em runtime

Não devem ser versionados:

- `.env`;
- `.venv/`;
- `__pycache__/`;
- arquivos `.pyc`;
- logs locais;
- dados persistentes dos volumes Docker.

Os volumes Tor são administrados pelo Docker e não fazem parte do ZIP do código.
