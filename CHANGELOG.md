# Changelog

Este arquivo registra alterações identificáveis no conteúdo do repositório. O projeto ainda não contém tags de release ou um número de versão formal.

## Unreleased

### Documentação

- Reorganizada a documentação em guias de arquitetura, configuração, protocolo, circuitos, API, garantias, operação, segurança, testes, troubleshooting e desenvolvimento.
- Registrados limites técnicos e lacunas de cobertura.
- Documentados os resultados de integração compartilhados pelo mantenedor em 28/11/2026.
- Corrigida a descrição das métricas Prometheus para refletir os contadores reais do código.
- Adicionados testes de API para readiness e semântica das métricas.
- Corrigido o caminho de execução e o aviso de escape de string no script de ciclo de vida.

## Histórico técnico registrado no README anterior

### Correção 1.0.2

- Resolve o hostname Docker do backend para IPv4 antes de chamar `Controller.from_port` do Stem.
- Repete a resolução quando o Dispatcher reconecta ao backend.
- Adiciona testes para resolução bem-sucedida e falha de DNS.

### Correção 1.0.1

- Corrige a importação de `EventType` para `stem.control`.
- Adiciona compatibilidade na leitura do tipo de evento.
- Permite sondagens SOCKS de loopback.
- Adiciona smoke check dos imports Stem durante o build.
