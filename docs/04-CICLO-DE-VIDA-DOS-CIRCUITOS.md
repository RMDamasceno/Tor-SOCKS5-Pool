# 04. Ciclo de vida dos circuitos Tor

## 1. Objetivo do mecanismo

Cada conexão TCP SOCKS recebida pelo Dispatcher recebe um par de credenciais aleatórias. O Dispatcher repassa essas credenciais ao SOCKSPort do Tor selecionado.

O `torrc` configura:

```text
SocksPort 0.0.0.0:9050 IsolateSOCKSAuth IsolateClientAddr
```

`IsolateSOCKSAuth` instrui o Tor a não compartilhar circuitos entre streams associados a credenciais SOCKS diferentes. `IsolateClientAddr` também considera o endereço do cliente.

Como todas as conexões chegam ao Tor a partir do mesmo container Dispatcher, o endereço de origem visto pelo Tor é normalmente o endereço do Dispatcher na bridge Docker. A separação por credenciais SOCKS é o mecanismo individual relevante nesta arquitetura.

## 2. Unidade de isolamento

A unidade de credenciais é a conexão TCP SOCKS aceita pelo Dispatcher, não cada requisição HTTP.

Exemplo:

- Aplicação abre um socket SOCKS.
- Dispatcher gera username/password aleatórios.
- Tor recebe uma autenticação única para esse socket.
- O CONNECT cria um stream Tor.
- Todo o tráfego daquele túnel permanece na mesma sessão.
- Ao encerrar o socket, o Dispatcher fecha o upstream e inicia o procedimento de limpeza.

Se a aplicação mantiver um túnel aberto e enviar várias operações HTTP por ele, essas operações não recebem novas credenciais nem uma nova seleção de backend.

## 3. Eventos monitorados

O Dispatcher registra listeners Stem para:

- `EventType.STREAM`
- `EventType.CIRC`

O callback Stem é executado fora do event loop principal. Por isso, `_on_tor_event()` agenda a atualização de estado com `loop.call_soon_threadsafe()`.

Estruturas internas por backend:

| Estrutura | Finalidade |
|---|---|
| `stream_to_circuit` | Mapeia ID do stream para ID do circuito |
| `circuit_streams` | Lista os streams acompanhados em cada circuito |
| `username_circuits` | Relaciona a identidade SOCKS a circuitos associados |
| `seen_usernames` | Registra identidades já observadas em eventos |

Quando um evento STREAM contém um circuito diferente de zero, o Dispatcher atualiza os mapas de associação.

Quando recebe `STREAM CLOSED` ou `STREAM FAILED`, remove o stream do conjunto acompanhado. Se o circuito não tiver mais streams acompanhados, agenda `_close_if_unused()`.

Quando recebe `CIRC CLOSED` ou `CIRC FAILED`, remove o circuito dos mapas internos.

## 4. Sequência de encerramento

```mermaid
sequenceDiagram
    participant C as Cliente
    participant D as Dispatcher
    participant T as Tor ControlPort
    participant S as Tor SOCKSPort

    C->>D: Fecha socket cliente
    D->>S: Fecha socket upstream
    D->>D: close_for_username(username)
    T-->>D: STREAM CLOSED / FAILED
    D->>D: Remove associação stream-circuito
    D->>D: Aguarda 50 ms
    D->>D: Confere se há streams acompanhados
    D->>T: CLOSECIRCUIT id IfUnused
    T-->>D: Resposta do ControlPort
    Note over T: Tor decide se o circuito está sem uso
```

O caminho tem duas formas de disparo:

1. `close_for_username()` aguarda até aproximadamente 1 segundo pela observação da identidade SOCKS. Se encontrar circuitos associados sem streams acompanhados, solicita o fechamento.
2. O evento de stream fechado agenda `_close_if_unused()` após uma espera de 50 ms, dando tempo para eventos adjacentes atualizarem os mapas.

O intervalo de 50 ms é uma pequena janela de consolidação dos eventos. Não representa um SLA de encerramento.

## 5. Significado de `CLOSECIRCUIT ... IfUnused`

O comando solicita ao Tor que encerre o circuito identificado se ele estiver sem uso.

`IfUnused` é intencional. Ele evita solicitar o encerramento forçado de um circuito que ainda tenha streams ou uso interno.

Consequências:

- O Dispatcher solicita a limpeza.
- O Tor mantém autoridade sobre o estado real do circuito.
- Um circuito ainda em uso não é encerrado por força.
- O comando não escolhe um novo exit relay.
- O comando não garante um novo endereço IP na conexão seguinte.
- O comando não equivale a `SIGNAL NEWNYM`.

O código não executa `SIGNAL NEWNYM`.

## 6. O que significa circuito preexistente

O teste de ciclo de vida registra `circuit_was_preexisting`.

Esse campo compara o ID do circuito observado com a lista de circuitos existente antes do teste. `true` significa que o circuito já estava presente no processo Tor quando o teste iniciou a observação.

Isso não demonstra, por si só, que outra sessão de usuário compartilhou o circuito. O Tor mantém circuitos pré-construídos e os associa a streams posteriormente, respeitando as regras de isolamento aplicáveis.

## 7. O que o teste confirma

O script `verify_tor_circuit_lifecycle.py`:

1. Abre conexões aos oito ControlPorts.
2. Registra os IDs de streams e circuitos existentes.
3. Abre um CONNECT pelo Dispatcher.
4. Procura um stream novo com circuito associado.
5. Fecha o socket cliente.
6. Aguarda o stream desaparecer.
7. Aguarda o circuito desaparecer.
8. Consulta os contadores do Dispatcher até retornarem a zero ou atingir o timeout.

Um resultado `PASS` confirma o ciclo observado naquela execução e naquele ambiente. Não prova que todas as combinações de tráfego, falhas, eventos concorrentes e versões futuras do Tor terão o mesmo tempo de limpeza.

## 8. Limites e falhas possíveis

O encerramento não é uma operação síncrona de aplicação para aplicação. Há eventos assíncronos, callback Stem, agendamento no event loop e uma decisão final do Tor.

A solicitação de fechamento não é garantida quando:

- o ControlPort está desconectado;
- a associação entre stream e circuito não foi observada;
- o evento de stream não inclui os dados esperados;
- o circuito continua em uso;
- o Tor rejeita ou não conclui a operação;
- o processo Dispatcher encerra antes de executar o callback.

`close_for_username()` aguarda no máximo cerca de um segundo pela observação da identidade e retorna sem erro explícito se não a encontrar. O código não expõe um contador específico de falhas de limpeza nem faz retry persistente do comando.

O Tor mantém seu mecanismo normal de gerenciamento e encerramento de circuitos mesmo quando o Dispatcher não consegue solicitar a limpeza.

## 9. O que não deve ser inferido

Não infira que:

- cada requisição HTTP recebe um circuito novo;
- cada conexão tem um exit IP exclusivo;
- cada container usa um guard relay exclusivo;
- o circuito será encerrado no mesmo instante em que o cliente fechar o socket;
- `IfUnused` equivale a uma ordem forçada;
- o número de containers equivale ao número de IPs públicos.
