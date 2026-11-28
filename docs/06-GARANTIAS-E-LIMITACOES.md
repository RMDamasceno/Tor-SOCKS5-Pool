# 06. Garantias e limitações

Este documento separa comportamento implementado, comportamento dependente do Tor, evidência de teste e propriedades que o projeto não promete.

## 1. Garantias dentro do escopo do código

| Propriedade | Estado | Base técnica | Limite |
|---|---|---|---|
| Um endpoint SOCKS5 local | Implementado | Listener `asyncio` em `0.0.0.0:9050` no container e publish em `127.0.0.1:9050` | Depende do Compose e do host |
| Seleção por menor número de sessões | Implementado | `TorPool.acquire()` ordena por `active` | Não considera latência ou qualidade do circuito |
| Desempate round-robin | Implementado | Cursor circular do pool | Não é distribuição ponderada |
| Limite de 5 por backend | Implementado | Reserva e incremento sob `asyncio.Lock` | Vale por processo Dispatcher |
| Capacidade teórica de 40 | Derivada da configuração | 8 backends × 5 reservas | Exige 8 backends prontos e um Dispatcher |
| Credenciais aleatórias por sessão | Implementado | `secrets.choice`, 24 caracteres por campo | Colisão aleatória é teoricamente possível |
| Isolamento SOCKS configurado no Tor | Implementado | `IsolateSOCKSAuth` e autenticação RFC 1929 | A política efetiva de circuitos pertence ao Tor |
| Sem fallback direto no fluxo SOCKS | Implementado | Falta de backend resulta em resposta SOCKS de erro | Não é uma regra de firewall contra egress de processos comprometidos |
| API local de estado | Implementado | `api_server.py` | Sem autenticação e sem TLS |
| Solicitação de limpeza de circuito | Implementado | Eventos STREAM e `CLOSECIRCUIT ... IfUnused` | O Tor decide se o circuito está sem uso |

## 2. Limite de sessões

Com oito backends e cinco reservas por backend, o limite agregado do processo é 40.

O limite é uma regra de admissão do pool. Ele não é um limite de banda, CPU, número de streams internos do Tor ou número de requisições HTTP.

O contador é incrementado antes da conexão upstream. Se o handshake upstream falhar, o `finally` libera a reserva.

Quando todas as reservas estão ocupadas, o pool não aguarda em fila. O Dispatcher responde SOCKS `0x04`.

## 3. Isolamento de circuitos

O projeto entrega:

- credenciais distintas por conexão SOCKS TCP;
- autenticação upstream username/password;
- configuração `IsolateSOCKSAuth`;
- acompanhamento dos eventos STREAM e CIRC;
- associação de stream a circuito quando os eventos fornecem os dados necessários.

O Tor usa essas informações para separar grupos de isolamento.

O projeto não controla o algoritmo de seleção de relays do Tor. Não existe configuração de `ExitNodes`, lista de países ou escolha manual de relay no repositório.

## 4. IP de saída

Não há garantia de IP de saída exclusivo por:

- container;
- conexão SOCKS;
- credencial;
- circuito;
- requisição HTTP.

Motivos técnicos:

1. Cada instância Tor participa da mesma rede Tor.
2. Instâncias independentes podem selecionar o mesmo relay de saída.
3. Circuitos diferentes podem terminar no mesmo exit relay.
4. O endereço de saída pertence ao relay de saída, não ao container cliente.
5. A seleção de caminho é feita pelo Tor, segundo a topologia, políticas e estado da rede.
6. O projeto não fixa nem reserva endereços de saída.

Oito processos Tor não equivalem a oito IPs públicos.

## 5. Fechamento de circuitos

O Dispatcher solicita:

```text
CLOSECIRCUIT <circuit-id> IfUnused
```

Não existe garantia de encerramento instantâneo.

Motivos:

- Eventos Tor são assíncronos.
- O callback Stem é agendado no event loop.
- O código aguarda 50 ms antes de solicitar o fechamento.
- `close_for_username()` aguarda até aproximadamente 1 segundo pela observação da identidade.
- O ControlPort precisa estar disponível.
- O Tor não deve encerrar um circuito que ainda esteja em uso.
- O código não mantém uma fila persistente de tentativas nem um retry durável.

O Tor continua gerenciando os circuitos segundo seu ciclo de vida normal. A solicitação do Dispatcher é uma ação adicional de limpeza.

## 6. Failover

O balanceador escolhe um backend para cada nova sessão. Depois que o CONNECT é estabelecido, não há migração transparente.

Se o backend falhar durante uma sessão:

- o túnel atual falha;
- o contador é liberado no caminho de encerramento;
- conexões futuras deixam de selecionar o backend enquanto ele estiver marcado como não saudável;
- o monitor tenta recuperar a conexão de controle no próximo ciclo.

O Dispatcher não repete automaticamente o CONNECT em outro backend. Repetir uma operação de rede sem conhecer o estado remoto gera risco de comportamento duplicado ou inconsistente.

## 7. DNS

O Dispatcher encaminha o hostname quando o cliente envia ATYP de domínio. Isso permite que o Tor faça a resolução no fluxo SOCKS.

Não há garantia de ausência de vazamento DNS para toda aplicação. Se a aplicação resolver o nome localmente antes de abrir o túnel, o Dispatcher não consegue desfazer essa consulta.

## 8. Criptografia

O Dispatcher não descriptografa TLS. Isso preserva o conteúdo TLS durante o encaminhamento, mas não significa que todo tráfego de aplicação esteja protegido.

- HTTPS protege o conteúdo entre cliente e servidor quando a validação TLS é correta.
- HTTP sem TLS trafega sem criptografia de aplicação.
- O relay de saída consegue observar o destino e os dados não protegidos por TLS.
- A solução não substitui validação de certificados, proteção de credenciais ou segurança da aplicação.

## 9. Anonimato e privacidade

O uso do Tor não constitui garantia absoluta de anonimato.

A aplicação ainda revela identidade por:

- autenticação em contas pessoais;
- cookies e tokens;
- fingerprinting;
- identificadores embutidos em URLs ou payloads;
- resolução DNS local;
- conexões fora do proxy;
- padrões de tráfego e correlação temporal.

O Dispatcher só controla as conexões que o cliente efetivamente envia ao SOCKS5 local.

## 10. Desempenho e disponibilidade

Não há SLA de latência, throughput ou disponibilidade.

O desempenho depende de:

- estado da rede Tor;
- relays selecionados;
- distância e capacidade dos relays;
- destino;
- tamanho e duração das conexões;
- recursos de CPU, memória e rede do host;
- Docker Desktop;
- quantidade de sessões ativas.

Oito containers aumentam a quantidade de processos clientes e a capacidade de admissão do Dispatcher. Eles não multiplicam linearmente a banda da rede Tor.

## 11. Segurança de exposição

O Compose atual publica SOCKS e API em loopback. O listener interno dos containers usa `0.0.0.0`.

Se o mapeamento de portas for alterado para expor o serviço na LAN ou Internet, qualquer cliente alcançável terá acesso ao SOCKS sem autenticação e à API sem autenticação.

A configuração atual não é adequada para publicação pública sem controles adicionais.

## 12. Propriedades não implementadas

| Recurso | Estado atual |
|---|---|
| SOCKS5 CONNECT | Implementado |
| SOCKS5 BIND | Não implementado |
| SOCKS5 UDP ASSOCIATE | Não implementado |
| Proxy HTTP | Não implementado |
| Balanceamento por requisição HTTP | Não implementado |
| Rotação garantida de IP por requisição | Não implementada e não garantida |
| Escolha de país ou exit relay | Não implementada |
| Autenticação de cliente SOCKS | Não implementada |
| Autenticação da API | Não implementada |
| TLS na API | Não implementado |
| Fila de espera | Não implementada |
| Retry automático em outro backend | Não implementado |
| Migração de sessão ativa | Não implementada |
| Circuito exclusivo com exit IP exclusivo | Não garantido |
| Métricas de banda e latência | Não implementadas |
| Persistência dos contadores do Dispatcher | Não implementada |
| Alta disponibilidade do Dispatcher | Não implementada |
| Escala automática | Não implementada |
| Reload de configuração | Não implementado |
| Drain completo no shutdown | Não implementado |

## 13. Interpretação dos testes

Um teste `PASS` confirma as condições específicas verificadas naquele teste. Não prova:

- funcionamento em todas as versões de Docker, Tor ou Windows;
- comportamento sob 40 sessões simultâneas;
- disponibilidade contínua;
- ausência de vazamento DNS em qualquer aplicação;
- diversidade de exit IP;
- anonimato;
- encerramento de todos os circuitos em todas as condições.

Consulte [Testes e validação](09-TESTES-E-VALIDACAO.md) para o escopo de cada teste.
