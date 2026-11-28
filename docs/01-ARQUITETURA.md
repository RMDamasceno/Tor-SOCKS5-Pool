# 01. Arquitetura

## 1. Objetivo

A solução agrega vários processos clientes Tor atrás de um único endpoint SOCKS5. O Dispatcher seleciona um backend por menor número de sessões ativas e mantém o tráfego TCP associado ao backend escolhido até o encerramento da sessão.

O projeto não executa relays Tor. Cada container Tor usa `ClientOnly 1` e cria circuitos de saída pela rede Tor.

## 2. Componentes

### 2.1 Aplicação cliente

É qualquer aplicação que suporte SOCKS5 TCP e esteja configurada para conectar em `127.0.0.1:9050`.

Exemplos: FreeLLMAPI, `curl.exe`, scripts Python e clientes HTTP com suporte SOCKS.

O cliente fala SOCKS5 sem autenticação com o Dispatcher. A autenticação entre Dispatcher e Tor é independente e usa credenciais geradas pelo Dispatcher.

### 2.2 Dispatcher

Implementado em Python 3.12, `asyncio` e Stem.

Responsabilidades:

- Aceitar conexões TCP SOCKS5.
- Negociar o método sem autenticação com o cliente local.
- Ler e validar uma solicitação SOCKS5.
- Reservar um backend elegível no pool.
- Gerar um par de credenciais aleatórias para a sessão.
- Autenticar no SOCKSPort do Tor com RFC 1929.
- Encaminhar o pedido CONNECT.
- Devolver a resposta SOCKS do backend.
- Encaminhar dados nos dois sentidos sem descriptografar o conteúdo.
- Liberar a reserva do backend quando a sessão terminar.
- Solicitar o fechamento do circuito associado quando os eventos Tor permitirem essa associação.

O Dispatcher mantém contadores em memória. Eles são reiniciados quando o processo reinicia.

### 2.3 Clientes Tor

O Compose define oito serviços: `tor01` a `tor08`.

Cada serviço:

- Executa um processo Tor em container próprio.
- Usa `ClientOnly 1`.
- Expõe SOCKS na porta interna 9050.
- Expõe ControlPort na porta interna 9051.
- Usa `IsolateSOCKSAuth` e `IsolateClientAddr`.
- Mantém um `DataDirectory` próprio em volume nomeado.
- Grava logs `notice` em stdout.
- Não publica as portas 9050 e 9051 diretamente no host.

Os volumes separados preservam estados de cliente e informações de guard de cada instância. Isso não obriga instâncias diferentes a escolherem relays ou endereços de saída diferentes.

### 2.4 API de monitoramento

A API HTTP roda no mesmo container do Dispatcher, na porta interna 8080. O Compose publica a porta no host como `127.0.0.1:9080`.

Ela não participa do encaminhamento de dados SOCKS. Seu papel é expor estado, prontidão e métricas.

## 3. Topologia de rede

```mermaid
flowchart TB
    subgraph HOST["Windows host"]
      APP["Aplicação local"]
      SOCKS["127.0.0.1:9050"]
      API["127.0.0.1:9080"]
    end

    subgraph DOCKER["Docker bridge: tor-net"]
      DISP["Dispatcher<br/>Python asyncio"]
      T1["tor01<br/>SOCKS 9050 / Control 9051"]
      T2["tor02<br/>SOCKS 9050 / Control 9051"]
      T3["tor03"]
      T4["tor04"]
      T5["tor05"]
      T6["tor06"]
      T7["tor07"]
      T8["tor08"]
    end

    APP --> SOCKS --> DISP
    APP -. estado .-> API
    API --> DISP
    DISP --> T1
    DISP --> T2
    DISP --> T3
    DISP --> T4
    DISP --> T5
    DISP --> T6
    DISP --> T7
    DISP --> T8
    T1 --> TOR["Rede Tor"]
    T2 --> TOR
    T3 --> TOR
    T4 --> TOR
    T5 --> TOR
    T6 --> TOR
    T7 --> TOR
    T8 --> TOR
```

As portas internas dos serviços Tor ficam acessíveis pela rede Docker. Elas não têm mapeamento direto para portas do Windows.

O Dispatcher escuta em `0.0.0.0` dentro do container para receber conexões encaminhadas pelo Docker. O mapeamento do Compose limita a publicação no host a `127.0.0.1`.

## 4. Fluxo de uma conexão

```mermaid
sequenceDiagram
    participant C as Cliente local
    participant D as Dispatcher
    participant P as Pool
    participant T as Tor selecionado
    participant N as Destino na Internet

    C->>D: TCP para 127.0.0.1:9050
    C->>D: SOCKS5 greeting, método no-auth
    D-->>C: Método no-auth aceito
    C->>D: SOCKS5 CONNECT, host e porta
    D->>P: acquire()
    P-->>D: Backend com menor active
    D->>T: TCP para SOCKSPort
    D->>T: SOCKS5 greeting, método username/password
    T-->>D: Método RFC 1929 aceito
    D->>T: Username/password aleatórios
    T-->>D: Autenticação aceita
    D->>T: Solicitação CONNECT original
    T->>N: Circuito Tor e conexão ao destino
    T-->>D: Resposta SOCKS
    D-->>C: Resposta SOCKS
    C<<->>T: Túnel TCP bidirecional através de D
    C->>D: Fecha socket
    D->>T: Fecha conexão upstream
    D->>T: CLOSECIRCUIT id IfUnused, quando associado
    D->>P: release()
```

## 5. Seleção do backend

O método está implementado em `TorPool.acquire()`.

1. O pool adquire um `asyncio.Lock`.
2. Filtra os backends cuja propriedade `healthy` é verdadeira e cujo contador está abaixo do limite.
3. Ordena pelo número de conexões ativas.
4. Em empate, usa um cursor circular para distribuir a próxima escolha.
5. Incrementa o contador antes de devolver o backend.
6. Libera o lock.

A propriedade `TorBackend.healthy` exige simultaneamente `state.healthy` e `state.bootstrapped`.

O algoritmo não considera latência, largura de banda, país do exit relay, reputação do exit relay, perda de pacotes ou carga de CPU.

## 6. Capacidade

Valores padrão:

- Backends configurados: 8.
- Sessões simultâneas por backend: 5.
- Capacidade teórica agregada: `8 × 5 = 40` sessões.

A capacidade disponível no instante é:

`capacidade = número de backends prontos × max_connections_per_backend`

Exemplos:

| Backends prontos | Limite por backend | Capacidade disponível |
|---:|---:|---:|
| 8 | 5 | 40 |
| 7 | 5 | 35 |
| 4 | 5 | 20 |
| 1 | 5 | 5 |
| 0 | 5 | 0 |

O pool não mantém fila. Quando não encontra backend elegível, o Dispatcher responde com o código SOCKS `0x04` e registra uma falha de alocação.

O limite é aplicado por processo Dispatcher. Executar várias réplicas do Dispatcher sem um coordenador compartilhado multiplica os contadores independentes e deixa de impor um teto global de cinco sessões por Tor.

## 7. Monitoramento de saúde

Cada `TorBackend` executa uma tarefa periódica:

1. Verifica se a conexão Stem com o ControlPort está viva.
2. Reconecta e autentica se necessário.
3. Consulta `status/bootstrap-phase`.
4. Abre uma conexão TCP ao SOCKSPort e fecha essa conexão de teste.
5. Atualiza `healthy`, `bootstrapped` e `last_error`.

O intervalo padrão é de 10 segundos.

O teste TCP confirma que existe um listener. Ele não confirma, isoladamente, que o Tor consegue alcançar qualquer destino externo. A prontidão do pool exige também bootstrap concluído.

O endpoint `/readyz` considera o pool pronto quando pelo menos um backend satisfaz as condições. Ele não exige os oito backends.

## 8. Healthchecks do Docker Compose

| Serviço | Verificação | Intervalo | Timeout | Tentativas | Start period |
|---|---|---:|---:|---:|---:|
| Cada Tor node | `nc -z 127.0.0.1 9050` e `nc -z 127.0.0.1 9051` | 15 s | 5 s | 20 | 45 s |
| Dispatcher | Requisição HTTP a `/readyz` | 20 s | 6 s | 10 | 60 s |

O Dispatcher declara `depends_on` com `condition: service_healthy` para os oito Tor nodes. Isso espera que os listeners TCP de cada Tor node estejam abertos. O healthcheck Tor não consulta `status/bootstrap-phase`.

O healthcheck do Dispatcher consulta `/readyz`, que exige ao menos um backend com ControlPort conectado, SOCKSPort acessível e bootstrap concluído.

Todos os serviços usam `restart: unless-stopped` e `init: true`. O Compose também aplica `no-new-privileges:true` e remove capabilities com `cap_drop: ALL`.

## 9. Falhas e recuperação

- Backend não pronto: não entra na lista de candidatos.
- Backend indisponível após a reserva: a sessão falha e o contador é liberado no `finally`.
- Backend cai durante uma sessão: não há migração automática da sessão para outro Tor.
- Nenhum backend elegível: a conexão é recusada, sem fallback direto.
- ControlPort cai: o monitor tenta reconectar no próximo ciclo.
- Dispatcher reinicia: conexões em andamento são interrompidas e os contadores em memória recomeçam em zero.

## 10. Inicialização e encerramento

O Compose aguarda que cada serviço Tor passe no healthcheck de portas TCP antes de iniciar o Dispatcher. Esse healthcheck não equivale ao bootstrap completo do Tor.

O Dispatcher inicia os monitores e abre os listeners SOCKS e API. A prontidão real aparece depois que ao menos um backend conclui bootstrap e passa nos testes de conectividade.

No encerramento, o processo fecha os listeners e as conexões de controle monitoradas. Não há um mecanismo completo de drain que aguarde todas as sessões ativas terminarem antes do processo sair. O encerramento do container interrompe as sessões restantes.
