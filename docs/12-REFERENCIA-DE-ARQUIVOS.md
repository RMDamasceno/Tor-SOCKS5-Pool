# 12. Referência de arquivos

## Raiz

| Caminho | Função |
|---|---|
| README.md | Visão geral, instalação multiplataforma e índice documental |
| CHANGELOG.md | Histórico de alterações |
| .env.example | Modelo da variável de senha ControlPort |
| .gitignore | Exclusão de segredos e arquivos gerados |
| .dockerignore | Exclusão de segredos e arquivos locais do contexto de build |
| .gitattributes | Normalização de finais de linha dos arquivos de código e scripts |
| docker-compose.yml | Oito Tor nodes, Dispatcher, rede, volumes e healthchecks |
| check-deps.ps1 | Validação de dependências no Windows |
| setup.ps1 | Validação do Docker e geração inicial do .env no Windows |
| start.ps1 | Build, inicialização e espera de readiness no Windows |
| status.ps1 | Estado dos containers e API no Windows |
| logs.ps1 | Consulta e acompanhamento de logs no Windows |
| test.ps1 | Execução dos testes unitários no Windows |
| stop.ps1 | Parada preservando volumes, com opção explícita de remoção |
| verify.ps1 | Verificação de readiness e egress Tor no Windows |
| test_tor_dispatcher_concurrency.py | Teste SOCKS5 concorrente |
| test_tor_dispatcher_https_cleanup.py | Teste HTTPS concorrente e limpeza |
| test_tor_dispatcher_https_cleanup_certifi.py | Variante HTTPS com bundle CA certifi |
| verify_tor_circuit_lifecycle.py | Verificação de associação e encerramento de stream/circuito |

## scripts/unix/

| Caminho | Função |
|---|---|
| scripts/unix/common.sh | Caminhos do projeto e funções compartilhadas |
| scripts/unix/check-deps.sh | Validação de SO, Docker, Engine, Compose, curl e Python |
| scripts/unix/setup.sh | Geração de .env e validação Compose |
| scripts/unix/start.sh | Build, inicialização e espera de readiness |
| scripts/unix/stop.sh | Parada com preservação padrão dos volumes |
| scripts/unix/status.sh | Estado dos containers e API |
| scripts/unix/verify.sh | Verificação de egress Tor por HTTPS |
| scripts/unix/logs.sh | Consulta e acompanhamento de logs |
| scripts/unix/test.sh | Execução dos testes unitários no container |

Os scripts Unix são compatíveis com Linux e macOS e usam Bash.

## config/

| Caminho | Função |
|---|---|
| config/settings.yaml | Parâmetros de listener, API, limite, timeout, intervalo e backends |

## dispatcher/

| Caminho | Função |
|---|---|
| dispatcher/__init__.py | Marca o pacote Python |
| dispatcher/main.py | Inicializa pool, SOCKS e API |
| dispatcher/config.py | Modelos de configuração e carregamento YAML |
| dispatcher/pool.py | Monitoramento dos Tor nodes, seleção least-connections e limpeza de circuitos |
| dispatcher/protocol.py | Parser SOCKS5 e respostas |
| dispatcher/socks_server.py | Handshake e encaminhamento TCP |
| dispatcher/api_server.py | API HTTP e métricas |
| dispatcher/requirements.txt | Dependências Python |
| dispatcher/Dockerfile | Imagem Python não-root do Dispatcher |

## tor/

| Caminho | Função |
|---|---|
| tor/Dockerfile | Imagem Debian com Tor |
| tor/entrypoint.sh | Gera o torrc e inicia o Tor |

## tests/

| Caminho | Função |
|---|---|
| tests/test_protocol.py | Testes unitários do parser |
| tests/test_pool.py | Testes do seletor e resolução DNS |
| tests/test_socks_dispatcher.py | Teste de integração local com Tor simulado |
| tests/test_stem_api.py | Compatibilidade dos imports Stem |
| tests/test_api_server.py | Readiness HTTP e semântica das métricas |

## docs/

| Caminho | Função |
|---|---|
| docs/01-ARQUITETURA.md | Componentes, fluxo e capacidade |
| docs/02-CONFIGURACAO.md | Parâmetros e alterações |
| docs/03-PROTOCOLO-SOCKS5.md | Protocolo e limites |
| docs/04-CICLO-DE-VIDA-DOS-CIRCUITOS.md | Isolamento e limpeza |
| docs/05-API-E-METRICAS.md | Endpoints e indicadores |
| docs/06-GARANTIAS-E-LIMITACOES.md | Contrato funcional e não garantias |
| docs/07-OPERACAO.md | Procedimentos operacionais multiplataforma |
| docs/08-SEGURANCA.md | Fronteiras de confiança e hardening |
| docs/09-TESTES-E-VALIDACAO.md | Cobertura e evidências |
| docs/10-SOLUCAO-DE-PROBLEMAS.md | Diagnóstico |
| docs/11-DESENVOLVIMENTO.md | Manutenção e evolução |
| docs/12-REFERENCIA-DE-ARQUIVOS.md | Inventário documental |
| docs/13-PLATAFORMAS-LINUX-MACOS.md | Dependências e operação Linux/macOS |

## Arquivos e diretórios gerados em runtime

Não devem ser versionados:

- .env;
- .venv/;
- __pycache__/;
- arquivos .pyc;
- logs locais;
- dados persistentes dos volumes Docker.

Os volumes Tor são administrados pelo Docker e não fazem parte do repositório.
